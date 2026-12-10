// Claude Code transcript adapter: reads Claude Code JSONL transcripts (assistant/user messages, split cache writes,
// advisor consultations, WebSearch/WebFetch tool calls, errors) and discovers subagents under <transcript>/subagents/.
import { closeSync, fstatSync, openSync, readdirSync, readSync } from "node:fs";
import path from "node:path";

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

/** The requests written in a Claude Code transcript after a byte offset, up to its last complete line. */
export function readRequestsSince(transcript, from) {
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
      const time = Date.parse(entry?.timestamp);
      const message = entry?.message;
      const blocks = Array.isArray(message?.content) ? message.content : [];
      if (entry?.type === "assistant" && entry.isApiErrorMessage) {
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

/** The Claude Code transcripts to read for this hook event: subagent only on SubagentStop, all on SessionEnd. */
export function discoverTranscripts(input) {
  const session = { file: input.transcriptPath, agentId: null };
  if (input.eventName === "SubagentStop") {
    return [{ file: input.agentTranscriptPath ?? input.transcriptPath, agentId: input.agentId }];
  }
  if (input.eventName === "SessionEnd") {
    return [session, ...subagentTranscripts(input.transcriptPath)];
  }
  return [session];
}

/** Session end payload for Claude Code: only on SessionEnd. */
export function sessionEndedFor(input) {
  return input.eventName === "SessionEnd" ? { at: new Date().toISOString() } : null;
}

export const claudeTranscriptAdapter = { discoverTranscripts, readRequestsSince, sessionEndedFor };
