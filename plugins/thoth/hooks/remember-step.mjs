// Hook PostToolUse on thoth_next_step: remembers the last answer of the session, its flow, its step and, for an
// agent step only, its tools. Any other answer keeps the flow for the usage reports and lifts the tool restriction;
// a refusal, which says nothing of the step, only lifts the restriction. Each answer with a kind also dates the flow
// of the session in flows.jsonl, which says to which flow each request of the session goes: none after a flow is
// delivered or abandoned, until the session moves to a flow again.
// On Antigravity, PostToolUse does not receive tool_response: when thoth_next_step succeeds without error, we still
// record flowId in step.json and flows.jsonl so refuse-claude-md and usage attribution stay functional.
import path from "node:path";

import { formatEmptyOutput, normalizeHookInput, thothToolBaseName } from "./host.mjs";
import { answerOf, markFlow, readHookInput, readJson, sessionDir, writeJson } from "./session-state.mjs";

const input = normalizeHookInput(await readHookInput());
const folder = sessionDir(input.sessionId);
const file = path.join(folder, "step.json");

if (input.host === "antigravity") {
  if (thothToolBaseName(input) === "thoth_next_step" && input.toolError === null) {
    const flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
    if (flowId !== null) {
      writeJson(file, { flowId, stepId: null, tools: null });
      markFlow(folder, flowId);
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
