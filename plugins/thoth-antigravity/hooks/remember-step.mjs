// Hook PostToolUse on thoth_next_step: remembers the last answer of the session, its flow, its step and, for an
// agent step only, its tools. Any other answer keeps the flow for the usage reports and lifts the tool restriction;
// a refusal, which says nothing of the step, only lifts the restriction. Each answer with a kind also dates the flow
// of the session in flows.jsonl, which says to which flow each request of the session goes: none after a flow is
// delivered or abandoned, until the session moves to a flow again.
// On Antigravity, PostToolUse omits tool_response: we inspect the matching step in transcript.jsonl when already
// flushed, and fall back to recording flowId so Stop reconciliation completes stepId/delivered if flushed later.
import path from "node:path";

import { formatEmptyOutput, normalizeHookInput, thothToolBaseName } from "./host.mjs";
import { answerOf, currentFlow, markFlow, readHookInput, readJson, sessionDir, writeJson } from "./session-state.mjs";
import {
  floorSecondIso,
  isSuccessfulAnswer,
  markStepReconciled,
  readToolResponse,
  writeStepIfNewer,
} from "./transcript-antigravity.mjs";

const input = normalizeHookInput(await readHookInput());
const folder = sessionDir(input.sessionId);
const file = path.join(folder, "step.json");

if (input.host === "antigravity") {
  if (thothToolBaseName(input) === "thoth_next_step" && input.toolError === null) {
    const flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
    const response = readToolResponse(input.transcriptPath, input.stepIdx);
    const answer = response && isSuccessfulAnswer(response.answer) ? response.answer : null;
    if (typeof answer?.kind === "string") {
      writeStepIfNewer(folder, input.stepIdx, {
        flowId,
        stepId: typeof answer.stepId === "string" ? answer.stepId : null,
        tools: answer.kind === "agent_step" && Array.isArray(answer.tools) ? answer.tools : null,
      });
      const ended = answer.kind === "delivered" || answer.kind === "abandoned";
      markFlow(folder, ended ? null : flowId, response.at ?? floorSecondIso(), input.stepIdx);
      markStepReconciled(folder, input.stepIdx);
    } else if (response === null && flowId !== null) {
      writeStepIfNewer(folder, input.stepIdx, { flowId, stepId: null, tools: null });
      if (currentFlow(folder) !== flowId) markFlow(folder, flowId, floorSecondIso(), input.stepIdx);
    } else {
      const previous = readJson(file, null);
      if (previous !== null) writeJson(file, { ...previous, tools: null });
    }
  }
  const output = formatEmptyOutput(input);
  if (output !== "") process.stdout.write(output);
} else {
  const answer = answerOf(input.toolResponse);
  if (typeof answer?.kind === "string") {
    const flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
    writeJson(file, {
      flowId,
      stepId: typeof answer.stepId === "string" ? answer.stepId : null,
      tools: answer.kind === "agent_step" && Array.isArray(answer.tools) ? answer.tools : null,
    });
    const ended = answer.kind === "delivered" || answer.kind === "abandoned";
    markFlow(folder, ended ? null : flowId);
  } else {
    const previous = readJson(file, null);
    if (previous !== null) writeJson(file, { ...previous, tools: null });
  }
}
