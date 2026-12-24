import { formatEmptyOutput, normalizeHookInput, thothToolBaseName } from "./host.mjs";
import { answerOf, markFlow, readHookInput, sessionDir, succeeded, wasOnFlow } from "./session-state.mjs";
import {
  FLOW_TOOLS,
  floorSecondIso,
  interpretThothAnswer,
  markPendingTranscriptCheck,
  markStepReconciled,
  readToolResponse,
} from "./transcript-antigravity.mjs";

const input = normalizeHookInput(await readHookInput());

if (input.host === "antigravity") {
  const base = thothToolBaseName(input);
  if (base !== null && FLOW_TOOLS.has(base) && input.toolError === null && input.sessionId !== null) {
    const folder = sessionDir(input.sessionId);
    const flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
    const response = readToolResponse(input.transcriptPath, input.stepIdx);
    if (response !== null) {
      const interpreted = interpretThothAnswer(base, flowId, response.answer);
      if (interpreted.kind === "flow") {
        markFlow(folder, interpreted.flowId, response.at ?? floorSecondIso(), input.stepIdx);
      }
      if (wasOnFlow(folder)) markStepReconciled(folder, input.stepIdx);
    } else if (typeof input.transcriptPath === "string" && Number.isInteger(input.stepIdx)) {
      markPendingTranscriptCheck(folder, {
        stepIdx: input.stepIdx,
        tool: base,
        flowId,
        at: floorSecondIso(),
      });
    } else if (base === "thoth_deposit_original" || base === "thoth_flow_status") {
      markPendingTranscriptCheck(folder);
    } else if (flowId !== null) {
      markFlow(folder, flowId, floorSecondIso(), input.stepIdx);
    }
  }
  const output = formatEmptyOutput(input);
  if (output !== "") process.stdout.write(output);
} else {
  const tool = input.toolName;
  const answer = answerOf(input.toolResponse);
  let flowId;
  if (tool.endsWith("__thoth_deposit_original")) {
    flowId = typeof answer?.flowId === "string" ? answer.flowId : null;
  } else if (tool.endsWith("__thoth_flow_status")) {
    flowId =
      answer?.state === "deposited" && typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
  } else {
    flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
  }
  if (input.agentId === null && flowId !== null && succeeded(input.toolResponse)) {
    markFlow(sessionDir(input.sessionId), flowId);
  }
}
