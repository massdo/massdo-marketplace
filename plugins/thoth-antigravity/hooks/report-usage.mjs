import { createHash } from "node:crypto";
import path from "node:path";

import { formatEmptyOutput, normalizeHookInput } from "./host.mjs";
import {
  agentStepFile,
  compareFlowMarks,
  flowMarks,
  lastRequestTimeMs,
  maxRequestTimeMs,
  readHookInput,
  readJson,
  rememberLastRequestTime,
  sessionDir,
  tryWithLock,
  wasOnFlow,
  writeJson,
} from "./session-state.mjs";
import { buildSendings, drainPending, enqueueSendings } from "./telemetry.mjs";
import {
  antigravityTranscriptAdapter,
  hasPendingTranscriptCheck,
  reconcilePendingWithoutFlow,
} from "./transcript-antigravity.mjs";
import { claudeTranscriptAdapter } from "./transcript-claude.mjs";

const ADAPTERS = {
  claude: claudeTranscriptAdapter,
  antigravity: antigravityTranscriptAdapter,
};

function parentStepIndexOf(requestKey) {
  const match = /^step-(\d+)$/u.exec(String(requestKey ?? ""));
  return match ? Number(match[1]) : null;
}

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
let active = wasOnFlow(folder);
if (
  !active &&
  input.host === "antigravity" &&
  input.transcriptPath !== null &&
  input.sessionId !== null &&
  hasPendingTranscriptCheck(folder)
) {
  const status = reconcilePendingWithoutFlow(input, folder);
  active = status === "entered_flow" || status === "need_discovery";
}
if (input.transcriptPath !== null && input.sessionId !== null && active) {
  const adapter = ADAPTERS[input.host] ?? claudeTranscriptAdapter;
  const collected = tryWithLock(`session-${path.basename(folder)}`, () => {
    const transcripts = adapter.discoverTranscripts(input, folder);
    if (transcripts === null || !wasOnFlow(folder)) return false;
    const flows = flowMarks(folder);
    const requests = [];
    const cursorUpdates = [];
    for (const { file, agentId, maxOffset, stopAtStepIdx } of transcripts) {
      const key = createHash("sha256").update(file).digest("hex").slice(0, 16);
      const cursor = path.join(folder, `cursor-${key}.json`);
      const storedCursor = readJson(cursor, { offset: 0 });
      const previousOffset = storedCursor.offset ?? 0;
      const previousAt = Number.isFinite(storedCursor.lastAt) ? storedCursor.lastAt : null;
      const since = adapter.readRequestsSince(file, previousOffset, agentId, {
        maxOffset,
        stopAtStepIdx,
        previousAt,
      });
      const nextLastAt = Number.isFinite(since.lastAt) ? since.lastAt : previousAt;
      if (since.offset !== previousOffset || nextLastAt !== previousAt) {
        cursorUpdates.push({
          cursor,
          value: { offset: since.offset, ...(nextLastAt !== null ? { lastAt: nextLastAt } : {}) },
        });
      }
      const place = placeOf(folder, agentId, flows);
      for (const request of since.requests) {
        const placed = { ...place(request), ...request };
        if (typeof placed.flowId === "string") requests.push(placed);
      }
    }
    const previousMaxMs = lastRequestTimeMs(folder);
    const collectedMaxMs = Math.max(previousMaxMs, maxRequestTimeMs(requests));
    const sessionEnded = adapter.sessionEndedFor(input, folder, requests, collectedMaxMs);
    const sendings = buildSendings(input.sessionId, requests, sessionEnded);
    if (sendings.length > 0 && !enqueueSendings(sendings)) return false;
    for (const { cursor, value } of cursorUpdates) writeJson(cursor, value);
    if (Number.isFinite(collectedMaxMs) && collectedMaxMs > previousMaxMs) {
      rememberLastRequestTime(folder, collectedMaxMs);
    }
    if (sessionEnded !== null && adapter.acknowledgePendingSessionEnd) {
      adapter.acknowledgePendingSessionEnd(folder);
    }
    return true;
  });
  if (collected.acquired && collected.value === true) {
    await drainPending();
  }
}
const output = formatEmptyOutput(input);
if (output !== "") process.stdout.write(output);
