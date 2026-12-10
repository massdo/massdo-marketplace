// Antigravity transcript adapter: reads Antigravity JSONL transcripts incrementally (PLANNER_RESPONSE + GENERIC tool
// errors), extracts MCP tool responses from GENERIC entries (since PostToolUse omits tool_response), reconciles
// flow/step transitions without letting older deferred responses overwrite newer state, recursively discovers subagent
// transcripts via `logAbsoluteUri` using incremental byte cursors, and signals session end when idle.
import { closeSync, fstatSync, openSync, readFileSync, readSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  agentStepFile,
  compareFlowMarks,
  flowMarks,
  markFlow,
  readJson,
  withLock,
  writeJson,
} from "./session-state.mjs";

const count = (value) => (Number.isInteger(value) && value > 0 ? value : 0);
const SUBAGENT_MARKER = "Created the following subagent:";
const DISCOVERY_FILE = "antigravity-discovery.json";
const PENDING_DEPOSIT_FILE = "antigravity-pending-deposit.json";
const PENDING_END_FILE = "antigravity-pending-end.json";

const spent = (request) =>
  request.inputTokens +
    request.outputTokens +
    (request.cacheWrite5mTokens ?? 0) +
    (request.cacheWrite1hTokens ?? 0) +
    (request.cacheWriteUnsplitTokens ?? 0) +
    request.cacheReadTokens +
    request.webSearches +
    request.errors >
  0;

const isThothServer = (name) =>
  typeof name === "string" && (name === "thoth" || name === "thoth_thoth" || name.endsWith("_thoth"));

const GENERIC_THOTH_PREFIX = /^mcp__.*thoth.*__/u;

/** Decodes a protojson-stringified field from Antigravity transcript `tool_calls[].args`. */
function decodeArg(value) {
  if (typeof value !== "string") return value;
  try {
    return JSON.parse(value);
  } catch {
    return value;
  }
}

/** Extracts `{ tool, flowId }` from a `PLANNER_RESPONSE.tool_calls[]` entry when it targets a Thoth tool. */
function thothCallOf(call) {
  if (!call || typeof call !== "object" || typeof call.name !== "string") return null;
  const args = call.args && typeof call.args === "object" ? call.args : {};
  if (call.name === "call_mcp_tool") {
    const server = decodeArg(args.ServerName);
    const tool = decodeArg(args.ToolName);
    if (typeof tool !== "string") return null;
    if (typeof server === "string" && !isThothServer(server)) return null;
    if (typeof server !== "string" && !tool.startsWith("thoth_")) return null;
    const inner = decodeArg(args.Arguments);
    const flowId = inner && typeof inner === "object" && typeof inner.flowId === "string" ? inner.flowId : null;
    return { tool, flowId };
  }
  const base = call.name.replace(GENERIC_THOTH_PREFIX, "");
  if (!base.startsWith("thoth_")) return null;
  const flowId = decodeArg(args.flowId);
  return { tool: base, flowId: typeof flowId === "string" ? flowId : null };
}

/** Removes Antigravity's leading `Created At:` / `Completed At:` lines from a `GENERIC` entry's content. */
function stripHeaderLines(content) {
  return content.replace(/^(?:Created At|Completed At):[^\n]*\n/gmu, "").trim();
}

/** Extracts the balanced JSON object starting at `start` in `text`, or null. */
function extractJsonObject(text, start) {
  let depth = 0;
  let inString = false;
  let escaped = false;
  for (let index = start; index < text.length; index += 1) {
    const char = text[index];
    if (inString) {
      if (escaped) escaped = false;
      else if (char === "\\") escaped = true;
      else if (char === '"') inString = false;
      continue;
    }
    if (char === '"') inString = true;
    else if (char === "{") depth += 1;
    else if (char === "}") {
      depth -= 1;
      if (depth === 0) {
        try {
          return JSON.parse(text.slice(start, index + 1));
        } catch {
          return null;
        }
      }
    }
  }
  return null;
}

/** True when a parsed Antigravity GENERIC answer is a successful Thoth payload (not an error or Thoth refusal). */
export function isSuccessfulAnswer(answer) {
  return (
    answer !== null &&
    typeof answer === "object" &&
    !Array.isArray(answer) &&
    answer.isError !== true &&
    !(typeof answer.code === "string" && typeof answer.message === "string")
  );
}

/** Parses a Thoth JSON response from a `GENERIC` transcript entry, or `{ isError: true }` on error, or null. */
function parseGenericAnswer(entry) {
  if (!entry || entry.type !== "GENERIC") return null;
  if (entry.status === "ERROR") return { isError: true };
  if (typeof entry.content !== "string") return null;
  const body = stripHeaderLines(entry.content);
  if (!body.startsWith("{")) return null;
  try {
    const parsed = JSON.parse(body);
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

/** Parses `{ agentId, file, at, stepIdx }` from a `GENERIC` subagent creation entry, or null. */
function parseSubagentLaunch(entry) {
  if (!entry || entry.type !== "GENERIC" || entry.status === "ERROR" || typeof entry.content !== "string") return null;
  const markerAt = entry.content.indexOf(SUBAGENT_MARKER);
  if (markerAt === -1) return null;
  const braceAt = entry.content.indexOf("{", markerAt + SUBAGENT_MARKER.length);
  if (braceAt === -1) return null;
  const payload = extractJsonObject(entry.content, braceAt);
  if (typeof payload?.conversationId !== "string" || typeof payload?.logAbsoluteUri !== "string") return null;
  if (!payload.logAbsoluteUri.startsWith("file://")) return null;
  try {
    const file = fileURLToPath(payload.logAbsoluteUri);
    const at = Date.parse(entry.created_at ?? entry.timestamp);
    return {
      agentId: payload.conversationId,
      file,
      at: Number.isNaN(at) ? null : at,
      stepIdx: Number.isInteger(entry.step_index) ? entry.step_index : null,
    };
  } catch {
    return null;
  }
}

/** Reads complete JSONL entries from `transcriptPath` starting at byte offset `from`. */
function readEntriesSince(transcriptPath, from = 0) {
  let descriptor;
  try {
    descriptor = openSync(transcriptPath, "r");
  } catch {
    return { offset: from, entries: [] };
  }
  try {
    const size = fstatSync(descriptor).size;
    const start = from > size ? 0 : from;
    if (size === start) return { offset: start, entries: [] };
    const chunk = Buffer.alloc(size - start);
    readSync(descriptor, chunk, 0, chunk.length, start);
    const end = chunk.lastIndexOf(0x0a) + 1;
    if (end <= 0) return { offset: start, entries: [] };
    const entries = [];
    for (const line of chunk.subarray(0, end).toString("utf8").split("\n")) {
      if (line.trim() === "") continue;
      try {
        entries.push(JSON.parse(line));
      } catch {
        continue;
      }
    }
    return { offset: start + end, entries };
  } finally {
    closeSync(descriptor);
  }
}

/**
 * Reads the tool response for `stepIdx` from an Antigravity `transcript.jsonl`, returning `{ answer, at }` or null
 * when the step is not yet present in the transcript.
 */
export function readToolResponse(transcriptPath, stepIdx) {
  if (typeof transcriptPath !== "string" || !Number.isInteger(stepIdx)) return null;
  try {
    const lines = readFileSync(transcriptPath, "utf8").split("\n");
    for (let index = lines.length - 1; index >= 0; index -= 1) {
      const line = lines[index];
      if (!line || !line.includes(`"step_index":${String(stepIdx)}`)) continue;
      let entry;
      try {
        entry = JSON.parse(line);
      } catch {
        continue;
      }
      if (entry?.type === "GENERIC" && entry.step_index === stepIdx) {
        const answer = parseGenericAnswer(entry);
        if (answer === null) return null;
        const at = typeof entry.created_at === "string" ? entry.created_at : null;
        return { answer, at };
      }
    }
  } catch {
    return null;
  }
  return null;
}

/** Whole-second floor of now, matching Antigravity's second-precision `created_at` timestamps. */
export function floorSecondIso(nowMs = Date.now()) {
  return new Date(Math.floor(nowMs / 1000) * 1000).toISOString();
}

const emptyDiscoveryState = () => ({
  offsets: {},
  pendingCalls: [],
  callCursor: 0,
  reconciledSteps: [],
  maxStepIdx: -1,
  stepTimeline: [],
  subagents: [],
});

function readDiscoveryState(folder) {
  const raw = readJson(path.join(folder, DISCOVERY_FILE), null);
  if (!raw || typeof raw !== "object") return emptyDiscoveryState();
  return {
    offsets: raw.offsets && typeof raw.offsets === "object" ? { ...raw.offsets } : {},
    pendingCalls: Array.isArray(raw.pendingCalls) ? [...raw.pendingCalls] : [],
    callCursor: Number.isInteger(raw.callCursor) ? raw.callCursor : 0,
    reconciledSteps: Array.isArray(raw.reconciledSteps) ? [...raw.reconciledSteps] : [],
    maxStepIdx: Number.isInteger(raw.maxStepIdx) ? raw.maxStepIdx : -1,
    stepTimeline: Array.isArray(raw.stepTimeline) ? [...raw.stepTimeline] : [],
    subagents: Array.isArray(raw.subagents) ? [...raw.subagents] : [],
  };
}

/** Updates `step.json` only when `stepIdx` is at least as recent as any already recorded Antigravity step. */
export function writeStepIfNewer(folder, stepIdx, nextStep) {
  const stepFile = path.join(folder, "step.json");
  const existing = readJson(stepFile, null);
  const existingIdx = Number.isInteger(existing?.stepIdx) ? existing.stepIdx : -1;
  if (Number.isInteger(stepIdx) && stepIdx < existingIdx) return false;
  writeJson(stepFile, {
    ...nextStep,
    ...(Number.isInteger(stepIdx) ? { stepIdx } : {}),
  });
  return true;
}

/** Records a `step_index` as already processed by a PostToolUse hook so Stop reconciliation never duplicates it. */
export function markStepReconciled(folder, stepIdx) {
  if (!Number.isInteger(stepIdx)) return;
  withLock(`${path.basename(folder)}-discovery`, () => {
    const state = readDiscoveryState(folder);
    if (!state.reconciledSteps.includes(stepIdx)) state.reconciledSteps.push(stepIdx);
    if (stepIdx > state.maxStepIdx) state.maxStepIdx = stepIdx;
    writeJson(path.join(folder, DISCOVERY_FILE), state);
  });
}

/** Flags that a deposit or flow_status tool ran before its transcript entry was flushed, so Stop reconciles it. */
export function markPendingTranscriptCheck(folder) {
  writeJson(path.join(folder, PENDING_DEPOSIT_FILE), { pending: true });
}

/** True when a session has a pending deposit/flow_status reconciliation waiting for Stop. */
export function hasPendingTranscriptCheck(folder) {
  return readJson(path.join(folder, PENDING_DEPOSIT_FILE), null)?.pending === true;
}

/** Resolves `{ flowId, stepId }` active at `(stepIdx, at)` from flows.jsonl and the persisted step timeline. */
function contextAt(folder, stepIdx, at, flows, stepTimeline) {
  const orderedFlows = [...flows].sort(compareFlowMarks);
  const matchingFlows = orderedFlows.filter((each) =>
    stepIdx !== null && each.stepIdx !== null ? each.stepIdx <= stepIdx : at !== null ? each.at <= at : true,
  );
  const mark = matchingFlows.at(-1);
  if (typeof mark?.flowId !== "string") return null;
  const flowId = mark.flowId;
  const orderedSteps = [...stepTimeline].sort((a, b) =>
    a.stepIdx !== null && b.stepIdx !== null ? a.stepIdx - b.stepIdx : a.at - b.at,
  );
  const stepEntry = orderedSteps
    .filter((each) => {
      const before =
        stepIdx !== null && each.stepIdx !== null ? each.stepIdx <= stepIdx : at !== null ? each.at <= at : true;
      return before && each.flowId === flowId;
    })
    .at(-1);
  if (stepEntry !== undefined) return { flowId, stepId: stepEntry.stepId };
  const currentStep = readJson(path.join(folder, "step.json"), null);
  return {
    flowId,
    stepId: currentStep?.flowId === flowId && typeof currentStep.stepId === "string" ? currentStep.stepId : null,
  };
}

/**
 * Incrementally processes newly appended parent transcript entries: reconciles Thoth tool responses without clobbering
 * newer state, records step timeline entries, and extracts newly launched direct subagents.
 */
function processParentChunk(entries, folder, state) {
  const reconciled = new Set(state.reconciledSteps);
  const newLaunches = [];

  for (const entry of entries) {
    if (entry?.type === "PLANNER_RESPONSE") {
      state.pendingCalls = Array.isArray(entry.tool_calls) ? entry.tool_calls : [];
      state.callCursor = 0;
      continue;
    }
    if (entry?.type !== "GENERIC") {
      state.pendingCalls = [];
      state.callCursor = 0;
      continue;
    }

    const launch = parseSubagentLaunch(entry);
    if (launch !== null) newLaunches.push(launch);

    const matchedCall = state.callCursor < state.pendingCalls.length ? state.pendingCalls[state.callCursor] : null;
    state.callCursor += 1;
    const thothCall = thothCallOf(matchedCall);
    if (thothCall === null) continue;
    const answer = parseGenericAnswer(entry);
    if (!isSuccessfulAnswer(answer)) continue;

    const stepIdx = Number.isInteger(entry.step_index) ? entry.step_index : null;
    const rawAt = typeof entry.created_at === "string" ? entry.created_at : null;
    const atMs = Date.parse(rawAt ?? "");

    if (thothCall.tool === "thoth_next_step" && typeof answer.kind === "string") {
      const flowId = thothCall.flowId;
      const stepId = typeof answer.stepId === "string" ? answer.stepId : null;
      const ended = answer.kind === "delivered" || answer.kind === "abandoned";
      if (!Number.isNaN(atMs) || stepIdx !== null) {
        state.stepTimeline.push({
          stepIdx,
          at: Number.isNaN(atMs) ? 0 : atMs,
          flowId: ended ? null : flowId,
          stepId: ended ? null : stepId,
        });
      }
      if (stepIdx !== null && !reconciled.has(stepIdx)) {
        if (stepIdx >= state.maxStepIdx) {
          writeStepIfNewer(folder, stepIdx, {
            flowId,
            stepId,
            tools: answer.kind === "agent_step" && Array.isArray(answer.tools) ? answer.tools : null,
          });
          state.maxStepIdx = stepIdx;
        }
        markFlow(folder, ended ? null : flowId, rawAt ?? floorSecondIso(), stepIdx);
        reconciled.add(stepIdx);
      }
    } else if (thothCall.tool === "thoth_deposit_original" && typeof answer.flowId === "string") {
      if (stepIdx !== null && !reconciled.has(stepIdx)) {
        if (stepIdx > state.maxStepIdx) state.maxStepIdx = stepIdx;
        markFlow(folder, answer.flowId, rawAt ?? floorSecondIso(), stepIdx);
        reconciled.add(stepIdx);
      }
    } else if (
      thothCall.tool === "thoth_flow_status" &&
      answer.state === "deposited" &&
      typeof thothCall.flowId === "string"
    ) {
      if (stepIdx !== null && !reconciled.has(stepIdx)) {
        if (stepIdx > state.maxStepIdx) state.maxStepIdx = stepIdx;
        markFlow(folder, thothCall.flowId, rawAt ?? floorSecondIso(), stepIdx);
        reconciled.add(stepIdx);
      }
    }
  }

  state.reconciledSteps = [...reconciled];
  return newLaunches;
}

/**
 * Incrementally discovers the Antigravity session transcript and all recursively launched subagent transcripts using
 * persisted byte offsets, reconciling any unflushed Thoth tool responses without clobbering newer state.
 */
export function discoverTranscripts(input, folder) {
  return withLock(`${path.basename(folder)}-discovery`, () => {
    const state = readDiscoveryState(folder);
    const parentRead = readEntriesSince(input.transcriptPath, state.offsets[input.transcriptPath] ?? 0);
    state.offsets[input.transcriptPath] = parentRead.offset;

    const directLaunches = processParentChunk(parentRead.entries, folder, state);
    if (hasPendingTranscriptCheck(folder)) writeJson(path.join(folder, PENDING_DEPOSIT_FILE), { pending: false });

    const flows = flowMarks(folder);
    const knownFiles = new Set([input.transcriptPath, ...state.subagents.map((each) => each.file)]);
    const queue = [];

    for (const launch of directLaunches) {
      if (knownFiles.has(launch.file)) continue;
      const stepFile = agentStepFile(folder, launch.agentId);
      let agentContext = readJson(stepFile, null);
      if (agentContext === null) {
        agentContext = contextAt(folder, launch.stepIdx, launch.at, flows, state.stepTimeline);
        if (agentContext !== null && typeof agentContext.flowId === "string") writeJson(stepFile, agentContext);
      }
      if (agentContext === null || typeof agentContext.flowId !== "string") continue;
      knownFiles.add(launch.file);
      const record = { file: launch.file, agentId: launch.agentId };
      state.subagents.push(record);
      queue.push({ ...record, context: agentContext });
    }

    // Incrementally scan previously known subagents for any newly spawned nested subagents.
    for (const existing of state.subagents) {
      if (queue.some((item) => item.file === existing.file)) continue;
      const context = readJson(agentStepFile(folder, existing.agentId), null);
      if (context !== null && typeof context.flowId === "string") queue.push({ ...existing, context });
    }

    for (let index = 0; index < queue.length; index += 1) {
      const current = queue[index];
      const childRead = readEntriesSince(current.file, state.offsets[current.file] ?? 0);
      state.offsets[current.file] = childRead.offset;
      for (const entry of childRead.entries) {
        const launch = parseSubagentLaunch(entry);
        if (launch === null || knownFiles.has(launch.file)) continue;
        knownFiles.add(launch.file);
        const stepFile = agentStepFile(folder, launch.agentId);
        let nestedContext = readJson(stepFile, null);
        if (nestedContext === null) {
          nestedContext = current.context;
          writeJson(stepFile, nestedContext);
        }
        const record = { file: launch.file, agentId: launch.agentId };
        state.subagents.push(record);
        queue.push({ ...record, context: nestedContext });
      }
    }

    writeJson(path.join(folder, DISCOVERY_FILE), state);
    return [{ file: input.transcriptPath, agentId: null }, ...state.subagents];
  });
}

/**
 * Antigravity has no SessionEnd hook: emits `sessionEnded` on `Stop` once the turn is `fullyIdle` and requests were
 * sent (or pending from an earlier non-idle turn), so flow costs transition to final once the user closes the session.
 */
export function sessionEndedFor(input, folder, requests) {
  if (input.eventName !== "Stop" && input.eventName !== "SessionEnd") return null;
  const pendingFile = path.join(folder, PENDING_END_FILE);
  const hasPending = readJson(pendingFile, null)?.pending === true;
  if (input.eventName === "Stop" && !input.fullyIdle) {
    if (requests.length > 0 && !hasPending) writeJson(pendingFile, { pending: true });
    return null;
  }
  if (requests.length === 0 && !hasPending) return null;
  if (hasPending) writeJson(pendingFile, { pending: false });
  return { at: new Date().toISOString() };
}

/** The requests written in an Antigravity transcript after a byte offset, up to its last complete line. */
export function readRequestsSince(transcript, from, agentId = null) {
  let descriptor;
  try {
    descriptor = openSync(transcript, "r");
  } catch {
    return { offset: from, requests: [] };
  }
  try {
    const size = fstatSync(descriptor).size;
    const start = from > size ? 0 : from;
    const chunk = Buffer.alloc(size - start);
    readSync(descriptor, chunk, 0, chunk.length, start);
    const end = chunk.lastIndexOf(0x0a) + 1;
    const messages = new Map();
    const keyPrefix = typeof agentId === "string" && agentId.length > 0 ? `${agentId}:` : "";
    let previous = null;
    let last = null;
    for (const line of chunk.subarray(0, end).toString("utf8").split("\n")) {
      let entry;
      try {
        entry = JSON.parse(line);
      } catch {
        continue;
      }
      const time = Date.parse(entry?.created_at ?? entry?.timestamp);
      if (entry?.type === "PLANNER_RESPONSE" && entry.source === "MODEL" && typeof entry.model === "string") {
        const key = `${keyPrefix}step-${String(entry.step_index ?? messages.size)}`;
        const at = Number.isNaN(time) ? previous : time;
        const calls = Array.isArray(entry.tool_calls) ? entry.tool_calls : [];
        const searchCalls = calls.filter((call) => call?.name === "search_web").length;
        const fetchCalls = calls.filter((call) => call?.name === "read_url_content").length;
        const request = {
          key,
          model: entry.model,
          inputTokens: count(entry.input_tokens),
          outputTokens: count(entry.output_tokens),
          cacheReadTokens: count(entry.cache_read_tokens),
          at,
          from: previous ?? at,
          errors: entry.status === "ERROR" ? 1 : 0,
          searches: searchCalls,
          fetches: fetchCalls,
        };
        messages.set(key, request);
        last = request;
      } else if (entry?.type === "GENERIC" && entry.status === "ERROR") {
        if (last) last.errors += 1;
      }
      if (!Number.isNaN(time)) previous = time;
    }
    const requests = [...messages.values()]
      .filter((request) => request.at !== null)
      .map((request) => ({
        requestKey: String(request.key).slice(0, 200),
        at: new Date(request.at).toISOString(),
        model: request.model.slice(0, 200),
        inputTokens: request.inputTokens,
        outputTokens: request.outputTokens,
        cacheWrite5mTokens: 0,
        cacheWrite1hTokens: 0,
        cacheReadTokens: request.cacheReadTokens,
        webSearches: request.searches,
        webSearchToolCalls: request.searches,
        webFetchToolCalls: request.fetches,
        durationMs: request.from === null ? 0 : Math.max(0, request.at - request.from),
        errors: request.errors,
      }))
      .filter(spent);
    return { offset: start + end, requests };
  } finally {
    closeSync(descriptor);
  }
}

export const antigravityTranscriptAdapter = { discoverTranscripts, readRequestsSince, sessionEndedFor };
