// Hooks Stop, SubagentStop and SessionEnd: common telemetry core delegating transcript discovery and parsing to a
// host-specific adapter (Claude Code or Antigravity). Sends to Thoth one report per request since the last report:
// its model, its date, its tokens, its web searches, its tool calls, its answer time and its errors, with its flow;
// never any text of the conversation. A request of the session goes to the flow the session was on at its date, and
// Thoth finds its step; a request of a subagent keeps the flow and the step the subagent started under. A request
// without a flow never leaves, nor stays pending; its transcript is read past it all the same. At the session end,
// the last sending says that the session ended.
// A session that was never on a flow reads nothing, writes nothing and sends nothing.
import { createHash } from "node:crypto";
import path from "node:path";

import { formatEmptyOutput, normalizeHookInput } from "./host.mjs";
import {
  agentStepFile,
  compareFlowMarks,
  flowMarks,
  readHookInput,
  readJson,
  sessionDir,
  wasOnFlow,
  withLock,
  writeJson,
} from "./session-state.mjs";
import { sendRequests } from "./telemetry.mjs";
import { antigravityTranscriptAdapter, hasPendingTranscriptCheck } from "./transcript-antigravity.mjs";
import { claudeTranscriptAdapter } from "./transcript-claude.mjs";

const ADAPTERS = {
  claude: claudeTranscriptAdapter,
  antigravity: antigravityTranscriptAdapter,
};

/** Extracts the integer step_index from a parent Antigravity request key (`step-<n>`), or null. */
function parentStepIndexOf(requestKey) {
  const match = /^step-(\d+)$/u.exec(String(requestKey ?? ""));
  return match ? Number(match[1]) : null;
}

/**
 * Where a request goes: a subagent's request to the flow and the step it started under; the session's own to the flow
 * of the last mark dated at or before it (broken by stepIdx when both carry one), without a step, which Thoth finds.
 */
function placeOf(folder, agentId, flows) {
  const started = typeof agentId === "string" ? readJson(agentStepFile(folder, agentId), null) : null;
  if (typeof started?.flowId === "string")
    return () => ({
      flowId: started.flowId,
      ...(typeof started.stepId === "string" ? { stepId: started.stepId } : {}),
    });
  const ordered = flows.some((mark) => mark.stepIdx !== null) ? [...flows].sort(compareFlowMarks) : flows;
  return (request) => {
    const at = Date.parse(request.at);
    const requestStepIdx = agentId === null ? parentStepIndexOf(request.requestKey) : null;
    const mark = ordered
      .filter((each) =>
        requestStepIdx !== null && each.stepIdx !== null ? each.stepIdx <= requestStepIdx : each.at <= at,
      )
      .at(-1);
    return typeof mark?.flowId === "string" ? { flowId: mark.flowId } : {};
  };
}

const input = normalizeHookInput(await readHookInput());
const folder = sessionDir(input.sessionId);
const active = wasOnFlow(folder) || (input.host === "antigravity" && hasPendingTranscriptCheck(folder));
if (input.transcriptPath !== null && input.sessionId !== null && active) {
  const adapter = ADAPTERS[input.host] ?? claudeTranscriptAdapter;
  const transcripts = adapter.discoverTranscripts(input, folder);
  if (wasOnFlow(folder)) {
    const flows = flowMarks(folder);
    const requests = [];
    for (const { file, agentId } of transcripts) {
      const key = createHash("sha256").update(file).digest("hex").slice(0, 16);
      const cursor = path.join(folder, `cursor-${key}.json`);
      const read = withLock(`${path.basename(folder)}-${key}`, () => {
        const since = adapter.readRequestsSince(file, readJson(cursor, { offset: 0 }).offset ?? 0, agentId);
        writeJson(cursor, { offset: since.offset });
        return since;
      });
      const place = placeOf(folder, agentId, flows);
      for (const request of read.requests) {
        const placed = { ...place(request), ...request };
        if (typeof placed.flowId === "string") requests.push(placed);
      }
    }
    const sessionEnded = adapter.sessionEndedFor(input, folder, requests);
    await sendRequests(input.sessionId, requests, sessionEnded);
  }
}
const output = formatEmptyOutput(input);
if (output !== "") process.stdout.write(output);
