import { closeSync, fstatSync, openSync, readFileSync, readSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  agentStepFile,
  compareFlowMarks,
  flowMarks,
  lastRequestTimeMs,
  markFlow,
  maxRequestTimeMs,
  readJson,
  tryWithLock,
  writeJson,
} from "./session-state.mjs";

const count = (value) => (Number.isInteger(value) && value > 0 ? value : 0);
const SUBAGENT_MARKER = "Created the following subagent:";
const DISCOVERY_FILE = "antigravity-discovery.json";
const PENDING_DEPOSIT_FILE = "antigravity-pending-deposit.json";
const PENDING_END_FILE = "antigravity-pending-end.json";

export const FLOW_TOOLS = new Set([
  "thoth_deposit_original",
  "thoth_request_resume",
  "thoth_flow_status",
  "thoth_add_kept_spans",
  "thoth_remove_kept_spans",
  "thoth_finish_kept_spans",
  "thoth_add_template_parts",
  "thoth_remove_template_parts",
  "thoth_finish_template_parts",
  "thoth_add_previous_version",
  "thoth_declare_no_previous_version",
  "thoth_propose_style_instruction",
]);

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

const isThothServer = (name) => typeof name === "string" && (name === "thoth" || name === "thoth_thoth");

const GENERIC_THOTH_PREFIX = /^mcp__(?:plugin_thoth_)?thoth(?:_thoth)?__/u;

function decodeArg(value) {
  if (typeof value !== "string") return value;
  try {
    return JSON.parse(value);
  } catch {
    return value;
  }
}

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

function stripHeaderLines(content) {
  return content.replace(/^(?:Created At|Completed At):[^\n]*\n/gmu, "").trim();
}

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

export function isSuccessfulAnswer(answer) {
  return (
    answer !== null &&
    typeof answer === "object" &&
    !Array.isArray(answer) &&
    answer.isError !== true &&
    !(typeof answer.code === "string" && typeof answer.message === "string")
  );
}

export function interpretThothAnswer(tool, flowId, answer) {
  if (!isSuccessfulAnswer(answer)) return { kind: "refused" };
  if (tool === "thoth_next_step") {
    if (typeof answer.kind !== "string") return { kind: "refused" };
    const ended = answer.kind === "delivered" || answer.kind === "abandoned";
    const stepId = typeof answer.stepId === "string" ? answer.stepId : null;
    const tools = answer.kind === "agent_step" && Array.isArray(answer.tools) ? answer.tools : null;
    return {
      kind: "next_step",
      flowId: ended ? null : flowId,
      stepId: ended ? null : stepId,
      tools: ended ? null : tools,
      ended,
    };
  }
  if (tool === "thoth_deposit_original") {
    return typeof answer.flowId === "string" ? { kind: "flow", flowId: answer.flowId } : { kind: "noop" };
  }
  if (tool === "thoth_flow_status") {
    return answer.state === "deposited" && typeof flowId === "string" ? { kind: "flow", flowId } : { kind: "noop" };
  }
  if (FLOW_TOOLS.has(tool)) {
    return typeof flowId === "string" ? { kind: "flow", flowId } : { kind: "noop" };
  }
  return { kind: "noop" };
}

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

export function floorSecondIso(nowMs = Date.now()) {
  return new Date(Math.floor(nowMs / 1000) * 1000).toISOString();
}

const emptyDiscoveryState = () => ({
  offsets: {},
  pendingCalls: [],
  callCursor: 0,
  reconciledSteps: [],
  maxStepIdx: -1,
  maxPlannerStepIdx: -1,
  stepTimeline: [],
  subagents: [],
  deferredLaunches: [],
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
    maxPlannerStepIdx: Number.isInteger(raw.maxPlannerStepIdx) ? raw.maxPlannerStepIdx : -1,
    stepTimeline: Array.isArray(raw.stepTimeline) ? [...raw.stepTimeline] : [],
    subagents: Array.isArray(raw.subagents) ? [...raw.subagents] : [],
    deferredLaunches: Array.isArray(raw.deferredLaunches) ? [...raw.deferredLaunches] : [],
  };
}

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

export function markStepReconciled(folder, stepIdx, stepMeta = null) {
  if (!Number.isInteger(stepIdx)) return;
  tryWithLock(`${path.basename(folder)}-discovery`, () => {
    const state = readDiscoveryState(folder);
    if (!state.reconciledSteps.includes(stepIdx)) state.reconciledSteps.push(stepIdx);
    if (stepMeta !== null && typeof stepMeta === "object") {
      if (stepIdx > state.maxStepIdx) state.maxStepIdx = stepIdx;
      const alreadyInTimeline = state.stepTimeline.some((item) => item.stepIdx === stepIdx);
      if (!alreadyInTimeline) {
        const atMs = Date.parse(stepMeta.at ?? "");
        state.stepTimeline.push({
          stepIdx,
          at: Number.isNaN(atMs) ? 0 : atMs,
          flowId: typeof stepMeta.flowId === "string" ? stepMeta.flowId : null,
          stepId: typeof stepMeta.stepId === "string" ? stepMeta.stepId : null,
        });
      }
    }
    writeJson(path.join(folder, DISCOVERY_FILE), state);
  });
}

function readPendingDeposit(folder) {
  const raw = readJson(path.join(folder, PENDING_DEPOSIT_FILE), null);
  if (!raw || typeof raw !== "object") return { pending: false, calls: [], legacy: false };
  const calls = Array.isArray(raw.calls)
    ? raw.calls.filter(
        (each) => each && typeof each === "object" && Number.isInteger(each.stepIdx) && typeof each.tool === "string",
      )
    : [];
  const legacy = raw.pending === true && !Array.isArray(raw.calls);
  return { pending: raw.pending === true && (legacy || calls.length > 0), calls, legacy };
}

export function markPendingTranscriptCheck(folder, call = null) {
  tryWithLock(`${path.basename(folder)}-discovery`, () => {
    const current = readPendingDeposit(folder);
    if (call && typeof call === "object" && Number.isInteger(call.stepIdx) && typeof call.tool === "string") {
      const calls = [...current.calls];
      if (!calls.some((each) => each.stepIdx === call.stepIdx)) {
        calls.push({
          stepIdx: call.stepIdx,
          tool: call.tool,
          flowId: typeof call.flowId === "string" ? call.flowId : null,
          at: typeof call.at === "string" ? call.at : floorSecondIso(),
        });
      }
      writeJson(path.join(folder, PENDING_DEPOSIT_FILE), { pending: true, calls });
    } else if (current.calls.length > 0) {
      writeJson(path.join(folder, PENDING_DEPOSIT_FILE), { pending: true, calls: current.calls });
    } else {
      writeJson(path.join(folder, PENDING_DEPOSIT_FILE), { pending: true });
    }
  });
}

export function hasPendingTranscriptCheck(folder) {
  return readPendingDeposit(folder).pending;
}

export function reconcilePendingWithoutFlow(input, folder) {
  const pendingDeposit = readPendingDeposit(folder);
  if (!pendingDeposit.pending) return "none";
  if (pendingDeposit.legacy) return "need_discovery";
  const { entries } = readEntriesSince(input.transcriptPath, 0);
  let maxPlannerStepIdx = -1;
  const genericByStepIdx = new Map();
  for (const entry of entries) {
    if (entry?.type === "PLANNER_RESPONSE" && Number.isInteger(entry.step_index)) {
      maxPlannerStepIdx = Math.max(maxPlannerStepIdx, entry.step_index);
    } else if (entry?.type === "GENERIC" && Number.isInteger(entry.step_index)) {
      genericByStepIdx.set(entry.step_index, entry);
    }
  }
  const isIdleOrEnd = input.eventName === "SessionEnd" || (input.eventName === "Stop" && input.fullyIdle);
  const remainingCalls = [];
  for (const call of pendingDeposit.calls) {
    const generic = genericByStepIdx.get(call.stepIdx);
    if (generic !== undefined) {
      const answer = parseGenericAnswer(generic);
      const interpreted = interpretThothAnswer(call.tool, call.flowId, answer);
      if (interpreted.kind === "flow" || (interpreted.kind === "next_step" && interpreted.flowId !== null)) {
        return "entered_flow";
      }
      continue;
    }
    if (isIdleOrEnd && maxPlannerStepIdx > call.stepIdx) continue;
    remainingCalls.push(call);
  }
  if (remainingCalls.length !== pendingDeposit.calls.length) {
    writeJson(path.join(folder, PENDING_DEPOSIT_FILE), {
      pending: remainingCalls.length > 0,
      calls: remainingCalls,
    });
  }
  return "still_outside_flow";
}

const isBeforeOrAt = (mark, stepIdx, at) =>
  stepIdx !== null && mark.stepIdx !== null ? mark.stepIdx <= stepIdx : at !== null ? mark.at <= at : true;

const isAfterOrAt = (entry, boundary) =>
  entry.stepIdx !== null && boundary.stepIdx !== null
    ? entry.stepIdx >= boundary.stepIdx
    : entry.at !== null && boundary.at !== null
      ? entry.at >= boundary.at
      : true;

function contextAt(folder, stepIdx, at, flows, stepTimeline) {
  const orderedFlows = [...flows].sort(compareFlowMarks);
  const matchingFlows = orderedFlows.filter((each) => isBeforeOrAt(each, stepIdx, at));
  const mark = matchingFlows.at(-1);
  if (typeof mark?.flowId !== "string") return null;
  const flowId = mark.flowId;
  let runStartIndex = matchingFlows.length - 1;
  while (runStartIndex > 0 && matchingFlows[runStartIndex - 1].flowId === flowId) {
    runStartIndex -= 1;
  }
  const runStart = matchingFlows[runStartIndex];

  const orderedSteps = [...stepTimeline].sort((a, b) =>
    a.stepIdx !== null && b.stepIdx !== null ? a.stepIdx - b.stepIdx : a.at - b.at,
  );
  const inRunSteps = orderedSteps.filter((each) => isBeforeOrAt(each, stepIdx, at) && isAfterOrAt(each, runStart));
  const stepEntry = inRunSteps.at(-1);
  if (stepEntry !== undefined) {
    return { flowId, stepId: stepEntry.flowId === flowId ? stepEntry.stepId : null };
  }

  const currentStep = readJson(path.join(folder, "step.json"), null);
  if (currentStep?.flowId !== flowId || typeof currentStep.stepId !== "string") {
    return { flowId, stepId: null };
  }
  const currentStepIdx = Number.isInteger(currentStep.stepIdx) ? currentStep.stepIdx : null;
  if (currentStepIdx !== null) {
    if (stepIdx !== null && currentStepIdx > stepIdx) return { flowId, stepId: null };
    if (runStart.stepIdx !== null && currentStepIdx < runStart.stepIdx) return { flowId, stepId: null };
  } else if (matchingFlows.slice(0, runStartIndex).some((each) => each.flowId === flowId)) {
    return { flowId, stepId: null };
  }
  return { flowId, stepId: currentStep.stepId };
}

function processParentChunk(entries, folder, state, pendingCallsByStepIdx) {
  const reconciled = new Set(state.reconciledSteps);
  const seenGenericSteps = new Set();
  const newLaunches = [];
  let sawAnyGeneric = false;

  for (const entry of entries) {
    if (entry?.type === "PLANNER_RESPONSE") {
      if (Number.isInteger(entry.step_index)) {
        state.maxPlannerStepIdx = Math.max(state.maxPlannerStepIdx, entry.step_index);
      }
      state.pendingCalls = Array.isArray(entry.tool_calls) ? entry.tool_calls : [];
      state.callCursor = 0;
      continue;
    }
    if (entry?.type !== "GENERIC") {
      state.pendingCalls = [];
      state.callCursor = 0;
      continue;
    }

    sawAnyGeneric = true;
    const stepIdx = Number.isInteger(entry.step_index) ? entry.step_index : null;
    if (stepIdx !== null) seenGenericSteps.add(stepIdx);

    const launch = parseSubagentLaunch(entry);
    if (launch !== null) newLaunches.push(launch);

    const matchedCall = state.callCursor < state.pendingCalls.length ? state.pendingCalls[state.callCursor] : null;
    state.callCursor += 1;
    const fromPlanner = thothCallOf(matchedCall);
    const pendingEntry = stepIdx !== null ? (pendingCallsByStepIdx.get(stepIdx) ?? null) : null;
    const thothCall = pendingEntry
      ? {
          tool: pendingEntry.tool,
          flowId:
            pendingEntry.flowId ?? (fromPlanner && fromPlanner.tool === pendingEntry.tool ? fromPlanner.flowId : null),
        }
      : fromPlanner;
    if (thothCall === null || (thothCall.tool !== "thoth_next_step" && !FLOW_TOOLS.has(thothCall.tool))) continue;

    const answer = parseGenericAnswer(entry);
    const interpreted = interpretThothAnswer(thothCall.tool, thothCall.flowId, answer);

    if (interpreted.kind === "refused") {
      if (stepIdx !== null && !reconciled.has(stepIdx)) {
        if (thothCall.tool === "thoth_next_step") {
          const stepFile = path.join(folder, "step.json");
          const existing = readJson(stepFile, null);
          const existingIdx = Number.isInteger(existing?.stepIdx) ? existing.stepIdx : -1;
          if (existing !== null && stepIdx >= existingIdx) {
            writeJson(stepFile, { ...existing, tools: null });
          }
        }
        reconciled.add(stepIdx);
      }
      continue;
    }

    const rawAt = typeof entry.created_at === "string" ? entry.created_at : null;
    const atMs = Date.parse(rawAt ?? "");

    if (interpreted.kind === "next_step") {
      if (!Number.isNaN(atMs) || stepIdx !== null) {
        const alreadyInTimeline = stepIdx !== null && state.stepTimeline.some((item) => item.stepIdx === stepIdx);
        if (!alreadyInTimeline) {
          state.stepTimeline.push({
            stepIdx,
            at: Number.isNaN(atMs) ? 0 : atMs,
            flowId: interpreted.flowId,
            stepId: interpreted.stepId,
          });
        }
      }
      if (stepIdx !== null && !reconciled.has(stepIdx)) {
        if (stepIdx >= state.maxStepIdx) {
          writeStepIfNewer(folder, stepIdx, {
            flowId: interpreted.flowId,
            stepId: interpreted.stepId,
            tools: interpreted.tools,
          });
          state.maxStepIdx = stepIdx;
        }
        markFlow(folder, interpreted.flowId, rawAt ?? floorSecondIso(), stepIdx);
        reconciled.add(stepIdx);
      }
    } else if (interpreted.kind === "flow") {
      if (stepIdx !== null && !reconciled.has(stepIdx)) {
        markFlow(folder, interpreted.flowId, rawAt ?? floorSecondIso(), stepIdx);
        reconciled.add(stepIdx);
      }
    } else if (stepIdx !== null) {
      reconciled.add(stepIdx);
    }
  }

  state.reconciledSteps = [...reconciled];
  return { newLaunches, seenGenericSteps, sawAnyGeneric };
}

export function discoverTranscripts(input, folder) {
  const locked = tryWithLock(`${path.basename(folder)}-discovery`, () => {
    const state = readDiscoveryState(folder);
    const parentRead = readEntriesSince(input.transcriptPath, state.offsets[input.transcriptPath] ?? 0);
    state.offsets[input.transcriptPath] = parentRead.offset;

    const pendingDeposit = readPendingDeposit(folder);
    const pendingCallsByStepIdx = new Map(pendingDeposit.calls.map((each) => [each.stepIdx, each]));
    const { newLaunches, seenGenericSteps, sawAnyGeneric } = processParentChunk(
      parentRead.entries,
      folder,
      state,
      pendingCallsByStepIdx,
    );

    const reconciledSet = new Set(state.reconciledSteps);
    const isIdleOrEnd = input.eventName === "SessionEnd" || (input.eventName === "Stop" && input.fullyIdle);
    let remainingCalls = [];
    if (pendingDeposit.pending) {
      if (pendingDeposit.legacy) {
        if (sawAnyGeneric) {
          writeJson(path.join(folder, PENDING_DEPOSIT_FILE), { pending: false, calls: [] });
        }
      } else {
        remainingCalls = pendingDeposit.calls.filter((call) => {
          if (seenGenericSteps.has(call.stepIdx) || reconciledSet.has(call.stepIdx)) return false;
          if (isIdleOrEnd && state.maxPlannerStepIdx > call.stepIdx) return false;
          return true;
        });
        writeJson(path.join(folder, PENDING_DEPOSIT_FILE), {
          pending: remainingCalls.length > 0,
          calls: remainingCalls,
        });
      }
    }

    const minPendingStepIdx =
      remainingCalls.length > 0 ? remainingCalls.reduce((min, call) => Math.min(min, call.stepIdx), Infinity) : null;

    const candidateLaunches = [...state.deferredLaunches, ...newLaunches];
    const readyLaunches = [];
    const nextDeferred = [];
    for (const launch of candidateLaunches) {
      if (minPendingStepIdx !== null && (launch.stepIdx === null || launch.stepIdx >= minPendingStepIdx)) {
        if (!nextDeferred.some((each) => each.file === launch.file && each.agentId === launch.agentId)) {
          nextDeferred.push(launch);
        }
      } else {
        readyLaunches.push(launch);
      }
    }
    state.deferredLaunches = nextDeferred;

    const flows = flowMarks(folder);
    const knownFiles = new Set([input.transcriptPath, ...state.subagents.map((each) => each.file)]);
    const queue = [];

    for (const launch of readyLaunches) {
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
    return [
      {
        file: input.transcriptPath,
        agentId: null,
        maxOffset: state.offsets[input.transcriptPath] ?? 0,
        stopAtStepIdx: minPendingStepIdx,
      },
      ...state.subagents.map((each) => ({
        ...each,
        maxOffset: state.offsets[each.file] ?? 0,
        stopAtStepIdx: null,
      })),
    ];
  });
  return locked.acquired ? locked.value : null;
}

export function sessionEndedFor(input, folder, requests = [], persistedMaxMs = -Infinity) {
  if (input.eventName !== "Stop" && input.eventName !== "SessionEnd") return null;
  const pendingFile = path.join(folder, PENDING_END_FILE);
  const existing = readJson(pendingFile, null);
  const hasPending = existing?.pending === true;
  if (input.eventName === "Stop" && !input.fullyIdle) {
    if (requests.length > 0 && !hasPending) writeJson(pendingFile, { pending: true });
    return null;
  }
  if (requests.length === 0 && !hasPending) return null;
  const maxReqMs = Math.max(
    maxRequestTimeMs(requests),
    lastRequestTimeMs(folder),
    Number.isFinite(persistedMaxMs) ? persistedMaxMs : -Infinity,
  );
  const existingFinalMs = typeof existing?.finalAt === "string" ? Date.parse(existing.finalAt) : Number.NaN;
  const finalAt =
    Number.isFinite(existingFinalMs) && existingFinalMs >= maxReqMs
      ? existing.finalAt
      : new Date(Math.max(Date.now(), maxReqMs)).toISOString();
  if (!hasPending || existing?.finalAt !== finalAt) {
    writeJson(pendingFile, { pending: true, finalAt });
  }
  return { at: finalAt };
}

export function acknowledgePendingSessionEnd(folder) {
  writeJson(path.join(folder, PENDING_END_FILE), { pending: false });
}

export function readRequestsSince(transcript, from, agentId = null, options = {}) {
  const maxOffset = Number.isInteger(options?.maxOffset) ? options.maxOffset : null;
  const stopAtStepIdx = Number.isInteger(options?.stopAtStepIdx) ? options.stopAtStepIdx : null;
  const initialPrevious = Number.isFinite(options?.previousAt) ? options.previousAt : null;
  let descriptor;
  try {
    descriptor = openSync(transcript, "r");
  } catch {
    return { offset: from, requests: [], lastAt: initialPrevious };
  }
  try {
    const fileSize = fstatSync(descriptor).size;
    const limit = maxOffset !== null ? Math.min(fileSize, maxOffset) : fileSize;
    const start = from > fileSize ? 0 : from;
    if (limit <= start) return { offset: start, requests: [], lastAt: initialPrevious };
    const chunk = Buffer.alloc(limit - start);
    readSync(descriptor, chunk, 0, chunk.length, start);
    const end = chunk.lastIndexOf(0x0a) + 1;
    if (end <= 0) return { offset: start, requests: [], lastAt: initialPrevious };
    const messages = new Map();
    const keyPrefix = typeof agentId === "string" && agentId.length > 0 ? `${agentId}:` : "";
    let previous = initialPrevious;
    let last = null;
    let consumed = 0;
    let pos = 0;
    while (pos < end) {
      const nl = chunk.indexOf(0x0a, pos);
      const lineEnd = nl === -1 || nl >= end ? end : nl + 1;
      const line = chunk.subarray(pos, lineEnd).toString("utf8");
      let entry = null;
      try {
        entry = JSON.parse(line);
      } catch {
        entry = null;
      }
      if (stopAtStepIdx !== null && Number.isInteger(entry?.step_index) && entry.step_index >= stopAtStepIdx) {
        break;
      }
      consumed = lineEnd;
      pos = lineEnd;
      if (!entry || typeof entry !== "object") continue;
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
    return { offset: start + consumed, requests, lastAt: previous };
  } finally {
    closeSync(descriptor);
  }
}

export const antigravityTranscriptAdapter = {
  discoverTranscripts,
  readRequestsSince,
  sessionEndedFor,
  acknowledgePendingSessionEnd,
};
