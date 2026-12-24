import path from "node:path";

import { formatEmptyOutput, normalizeHookInput, thothToolBaseName } from "./host.mjs";
import {
  answerOf,
  currentFlow,
  markFlow,
  readHookInput,
  readJson,
  sessionDir,
  wasOnFlow,
  writeJson,
} from "./session-state.mjs";
import {
  floorSecondIso,
  interpretThothAnswer,
  markPendingTranscriptCheck,
  markStepReconciled,
  readToolResponse,
  writeStepIfNewer,
} from "./transcript-antigravity.mjs";

const input = normalizeHookInput(await readHookInput());
const folder = sessionDir(input.sessionId);
const file = path.join(folder, "step.json");

if (input.agentId !== null) {
  const output = formatEmptyOutput(input);
  if (output !== "") process.stdout.write(output);
} else if (input.host === "antigravity") {
  if (thothToolBaseName(input) === "thoth_next_step" && input.toolError === null) {
    const flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
    const response = readToolResponse(input.transcriptPath, input.stepIdx);
    if (response !== null) {
      const interpreted = interpretThothAnswer("thoth_next_step", flowId, response.answer);
      if (interpreted.kind === "next_step") {
        writeStepIfNewer(folder, input.stepIdx, {
          flowId: interpreted.flowId,
          stepId: interpreted.stepId,
          tools: interpreted.tools,
        });
        markFlow(folder, interpreted.flowId, response.at ?? floorSecondIso(), input.stepIdx);
      } else {
        const previous = readJson(file, null);
        const existingIdx = Number.isInteger(previous?.stepIdx) ? previous.stepIdx : -1;
        if (previous !== null && (!Number.isInteger(input.stepIdx) || input.stepIdx >= existingIdx)) {
          writeJson(file, { ...previous, tools: null });
        }
      }
      if (wasOnFlow(folder)) {
        markStepReconciled(
          folder,
          input.stepIdx,
          interpreted.kind === "next_step"
            ? { flowId: interpreted.flowId, stepId: interpreted.stepId, at: response.at ?? floorSecondIso() }
            : null,
        );
      }
    } else if (typeof input.transcriptPath === "string" && Number.isInteger(input.stepIdx)) {
      markPendingTranscriptCheck(folder, {
        stepIdx: input.stepIdx,
        tool: "thoth_next_step",
        flowId,
        at: floorSecondIso(),
      });
    } else if (flowId !== null) {
      writeStepIfNewer(folder, input.stepIdx, { flowId, stepId: null, tools: null });
      if (currentFlow(folder) !== flowId) markFlow(folder, flowId, floorSecondIso(), input.stepIdx);
    }
  }
  const output = formatEmptyOutput(input);
  if (output !== "") process.stdout.write(output);
} else {
  const answer = answerOf(input.toolResponse);
  if (typeof answer?.kind === "string") {
    const flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
    const ended = answer.kind === "delivered" || answer.kind === "abandoned";
    writeJson(file, {
      flowId: ended ? null : flowId,
      stepId: ended ? null : typeof answer.stepId === "string" ? answer.stepId : null,
      tools: !ended && answer.kind === "agent_step" && Array.isArray(answer.tools) ? answer.tools : null,
    });
    markFlow(folder, ended ? null : flowId);
  } else {
    const previous = readJson(file, null);
    if (previous !== null) writeJson(file, { ...previous, tools: null });
  }
}
