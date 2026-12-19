// Hook PostToolUse on the tools that deposit a flow, prepare its launch or resume it, thoth_next_step apart: the
// session works on that flow from their successful answer, and its usage goes to it (flows.jsonl). The deposit gives
// the flow of its answer; thoth_flow_status counts only for a deposited flow, the first call of the procedure on a
// flow deposited by the web form; the others, the flow of their call. A subagent's call never moves the session.
import { formatEmptyOutput, normalizeHookInput, thothToolBaseName } from "./host.mjs";
import { answerOf, markFlow, readHookInput, sessionDir, succeeded } from "./session-state.mjs";
import {
  floorSecondIso,
  isSuccessfulAnswer,
  markPendingTranscriptCheck,
  markStepReconciled,
  readToolResponse,
} from "./transcript-antigravity.mjs";

const FLOW_TOOLS = new Set([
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

const input = normalizeHookInput(await readHookInput());

if (input.host === "antigravity") {
  const base = thothToolBaseName(input);
  if (base !== null && FLOW_TOOLS.has(base) && input.toolError === null && input.sessionId !== null) {
    const folder = sessionDir(input.sessionId);
    const response = readToolResponse(input.transcriptPath, input.stepIdx);
    if (base === "thoth_deposit_original") {
      if (response === null) {
        markPendingTranscriptCheck(folder);
      } else if (isSuccessfulAnswer(response.answer) && typeof response.answer.flowId === "string") {
        markFlow(folder, response.answer.flowId, response.at ?? floorSecondIso(), input.stepIdx);
        markStepReconciled(folder, input.stepIdx);
      }
    } else if (base === "thoth_flow_status") {
      const flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
      if (response === null) {
        markPendingTranscriptCheck(folder);
      } else if (isSuccessfulAnswer(response.answer) && response.answer.state === "deposited" && flowId !== null) {
        markFlow(folder, flowId, response.at ?? floorSecondIso(), input.stepIdx);
        markStepReconciled(folder, input.stepIdx);
      }
    } else {
      const flowId = typeof input.toolInput?.flowId === "string" ? input.toolInput.flowId : null;
      if (flowId !== null && (response === null || isSuccessfulAnswer(response.answer))) {
        markFlow(folder, flowId, response?.at ?? floorSecondIso(), input.stepIdx);
      }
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
