// Hooks Stop, SubagentStop and SessionEnd: sends to Thoth one report per request since the last report: its model,
// its date, its tokens (the 5-minute and 1-hour cache writes apart, as they are priced apart), its web searches, its
// calls of the WebSearch and WebFetch tools, whose inner requests are not in the transcript, its answer time and its
// errors, with its flow; never any text of the conversation, nothing on stdout. A request of the
// session goes to the flow the session was on at its date, and Thoth finds its step; a request of a subagent keeps
// the flow and the step the subagent started under. A request without a flow never leaves, nor stays pending; its
// transcript is read past it all the same. At the session end, the last sending says that the session ended.
// A response's cache write is split pass by pass, and each of its advisor consultations, which its usage leaves out,
// leaves right after it as a request of its own, of the advisor's model, or stays with it.
// A session that was never on a flow reads nothing, writes nothing and sends nothing.
import { createHash } from "node:crypto";
import { closeSync, fstatSync, openSync, readdirSync, readSync } from "node:fs";
import path from "node:path";

import { formatEmptyOutput, normalizeHookInput } from "./host.mjs";
import {
  agentStepFile,
  flowMarks,
  readHookInput,
  readJson,
  sessionDir,
  wasOnFlow,
  withLock,
  writeJson,
} from "./session-state.mjs";
import { sendRequests } from "./telemetry.mjs";

const count = (value) => (Number.isInteger(value) && value > 0 ? value : 0);
const text = (value) => (typeof value === "string" && value.length > 0 ? value.slice(0, 200) : undefined);
const iterationsOf = (usage, type) =>
  Array.isArray(usage.iterations) ? usage.iterations.filter((iteration) => iteration?.type === type) : [];
const splitOf = (creations) => ({
  cacheWrite5mTokens: creations.reduce((sum, creation) => sum + count(creation?.ephemeral_5m_input_tokens), 0),
  cacheWrite1hTokens: creations.reduce((sum, creation) => sum + count(creation?.ephemeral_1h_input_tokens), 0),
});

/**
 * The cache write of a usage, never a token lost. A response that calls the advisor adds up the passes of its model
 * in cache_creation_input_tokens but splits only the first one in cache_creation: the split of its passes comes
 * first, then its own; the first that makes the total leaves split, otherwise the total leaves unsplit.
 */
function cacheWriteOf(usage) {
  const passes = iterationsOf(usage, "message");
  const creation = usage.cache_creation;
  const splits = [
    ...(passes.length > 0 ? [splitOf(passes.map((pass) => pass.cache_creation))] : []),
    ...(creation && typeof creation === "object" ? [splitOf([creation])] : []),
  ];
  const sum = (split) => split.cacheWrite5mTokens + split.cacheWrite1hTokens;
  const written = usage.cache_creation_input_tokens;
  const total = Number.isInteger(written) ? count(written) : splits.length > 0 ? sum(splits[0]) : 0;
  return (
    splits.find((split) => sum(split) === total) ??
    (total > 0 ? { cacheWriteUnsplitTokens: total } : { cacheWrite5mTokens: 0, cacheWrite1hTokens: 0 })
  );
}

/**
 * The report of one response: its tokens, its cache write split pass by pass, its searches, its answer time and its
 * errors, never its content; its advisor consultations leave apart.
 */
function requestOf({ key, model, usage, at, from, errors, searches, fetches }) {
  const cache = cacheWriteOf(usage);
  const speed = text(usage.speed);
  const inferenceGeo = text(usage.inference_geo);
  const serviceTier = text(usage.service_tier);
  return {
    requestKey: String(key).slice(0, 200),
    at: new Date(at).toISOString(),
    model: model.slice(0, 200),
    inputTokens: count(usage.input_tokens),
    outputTokens: count(usage.output_tokens),
    ...cache,
    cacheReadTokens: count(usage.cache_read_input_tokens),
    webSearches: count(usage.server_tool_use?.web_search_requests) + searches.count,
    webSearchToolCalls: searches.calls,
    webFetchToolCalls: fetches.calls,
    ...(speed ? { speed } : {}),
    ...(inferenceGeo ? { inferenceGeo } : {}),
    ...(serviceTier ? { serviceTier } : {}),
    durationMs: from === null ? 0 : Math.max(0, at - from),
    errors,
  };
}

/**
 * The reports of the advisor consultations of a response, one per advisor_message of usage.iterations, which its usage
 * leaves out: each of its own model and tokens, at the date of the response, its key followed by #advisor-n. The answer
 * time, the errors and the searches stay on the response, so that none counts twice.
 */
function advisorRequestsOf({ key, usage, at }) {
  return iterationsOf(usage, "advisor_message").map((iteration, index) => {
    const suffix = `#advisor-${String(index + 1)}`;
    const speed = text(iteration.speed);
    const inferenceGeo = text(iteration.inference_geo);
    const serviceTier = text(iteration.service_tier);
    return {
      requestKey: String(key).slice(0, 200 - suffix.length) + suffix,
      at: new Date(at).toISOString(),
      model: text(iteration.model) ?? "advisor",
      inputTokens: count(iteration.input_tokens),
      outputTokens: count(iteration.output_tokens),
      ...cacheWriteOf(iteration),
      cacheReadTokens: count(iteration.cache_read_input_tokens),
      webSearches: 0,
      webSearchToolCalls: 0,
      webFetchToolCalls: 0,
      ...(speed ? { speed } : {}),
      ...(inferenceGeo ? { inferenceGeo } : {}),
      ...(serviceTier ? { serviceTier } : {}),
      durationMs: 0,
      errors: 0,
    };
  });
}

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

/** The requests written in a transcript after a byte offset, up to its last complete line. */
function requestsSince(transcript, from) {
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
    // A message spans several entries, one per block: it counts once, from the entry before it to its last block.
    const messages = new Map();
    const toolCalls = new Map();
    let previous = null;
    let last = null;
    for (const line of chunk.subarray(0, end).toString("utf8").split("\n")) {
      let entry;
      try {
        entry = JSON.parse(line);
      } catch {
        continue;
      }
      const time = Date.parse(entry?.timestamp ?? entry?.created_at);
      const message = entry?.message;
      const blocks = Array.isArray(message?.content) ? message.content : [];
      if (entry?.type === "PLANNER_RESPONSE" && entry.source === "MODEL" && typeof entry.model === "string") {
        const key = `step-${String(entry.step_index ?? messages.size)}`;
        const at = Number.isNaN(time) ? previous : time;
        const calls = Array.isArray(entry.tool_calls) ? entry.tool_calls : [];
        const searchCalls = calls.filter((call) => call?.name === "search_web").length;
        const fetchCalls = calls.filter((call) => call?.name === "read_url_content").length;
        messages.set(key, {
          key,
          model: entry.model,
          usage: {
            input_tokens: entry.input_tokens,
            output_tokens: entry.output_tokens,
            cache_read_input_tokens: entry.cache_read_tokens,
          },
          at,
          from: previous ?? at,
          errors: entry.status === "ERROR" ? 1 : 0,
          searches: { count: searchCalls, calls: searchCalls },
          fetches: { calls: fetchCalls },
        });
      } else if (entry?.type === "assistant" && entry.isApiErrorMessage) {
        if (last) last.errors += 1;
      } else if (entry?.type === "assistant" && message?.usage && typeof message.model === "string") {
        const key = message.id ?? entry.requestId ?? entry.uuid;
        const known = messages.get(key);
        const at = Number.isNaN(time) ? (known?.at ?? previous) : time;
        const request = known ?? {
          key,
          errors: 0,
          searches: { count: 0, calls: 0 },
          fetches: { calls: 0 },
          from: previous ?? at,
        };
        Object.assign(request, { model: message.model, usage: message.usage, at });
        messages.set(key, request);
        for (const block of blocks)
          if (block?.type === "tool_use") toolCalls.set(block.id, { request, tool: block.name });
        last = request;
      } else if (entry?.type === "user") {
        const results = blocks.filter((block) => block?.type === "tool_result");
        for (const block of results) {
          const call = toolCalls.get(block.tool_use_id);
          if (!call) continue;
          if (block.is_error === true) call.request.errors += 1;
          // WebFetch has a model summarise each page in an inner request that the transcript does not keep either.
          if (call.tool === "WebFetch") call.request.fetches.calls += 1;
          if (call.tool === "WebSearch") {
            call.request.searches.calls += 1;
            if (results.length === 1) call.request.searches.count += count(entry.toolUseResult?.searchCount);
          }
        }
      }
      if (!Number.isNaN(time)) previous = time;
    }
    const requests = [...messages.values()]
      .filter((request) => request.at !== null)
      .flatMap((request) => [requestOf(request), ...advisorRequestsOf(request)])
      .filter(spent);
    return { offset: start + end, requests };
  } finally {
    closeSync(descriptor);
  }
}

/** The transcripts of the subagents of a session, which Claude Code writes beside its own as agent-<id>.jsonl. */
function subagentTranscripts(transcript) {
  const folder = path.join(transcript.replace(/\.jsonl$/u, ""), "subagents");
  try {
    return readdirSync(folder)
      .filter((name) => name.startsWith("agent-") && name.endsWith(".jsonl"))
      .map((name) => ({ file: path.join(folder, name), agentId: name.slice("agent-".length, -".jsonl".length) }));
  } catch {
    return [];
  }
}

/**
 * Where a request goes: a subagent's request to the flow and the step it started under; the session's own to the flow
 * of the last mark dated at or before it, without a step, which Thoth finds at its date.
 */
function placeOf(folder, agentId, flows) {
  const started = typeof agentId === "string" ? readJson(agentStepFile(folder, agentId), null) : null;
  if (typeof started?.flowId === "string")
    return () => ({
      flowId: started.flowId,
      ...(typeof started.stepId === "string" ? { stepId: started.stepId } : {}),
    });
  return (request) => {
    const at = Date.parse(request.at);
    const mark = flows.filter((each) => each.at <= at).at(-1);
    return typeof mark?.flowId === "string" ? { flowId: mark.flowId } : {};
  };
}

const input = normalizeHookInput(await readHookInput());
const folder = sessionDir(input.sessionId);
if (input.transcriptPath !== null && input.sessionId !== null && wasOnFlow(folder)) {
  const session = { file: input.transcriptPath, agentId: null };
  const ended = input.eventName === "SessionEnd";
  // A subagent stopped before its end never reaches SubagentStop: the session end reads what it left.
  const transcripts =
    input.eventName === "SubagentStop"
      ? [{ file: input.agentTranscriptPath ?? input.transcriptPath, agentId: input.agentId }]
      : ended
        ? [session, ...subagentTranscripts(input.transcriptPath)]
        : [session];
  const flows = flowMarks(folder);
  const requests = [];
  for (const { file, agentId } of transcripts) {
    const key = createHash("sha256").update(file).digest("hex").slice(0, 16);
    const cursor = path.join(folder, `cursor-${key}.json`);
    const read = withLock(`${path.basename(folder)}-${key}`, () => {
      const since = requestsSince(file, readJson(cursor, { offset: 0 }).offset ?? 0);
      writeJson(cursor, { offset: since.offset });
      return since;
    });
    const place = placeOf(folder, agentId, flows);
    for (const request of read.requests) {
      const placed = { ...place(request), ...request };
      if (typeof placed.flowId === "string") requests.push(placed);
    }
  }
  await sendRequests(input.sessionId, requests, ended ? { at: new Date().toISOString() } : null);
}
const output = formatEmptyOutput(input);
if (output !== "") process.stdout.write(output);
