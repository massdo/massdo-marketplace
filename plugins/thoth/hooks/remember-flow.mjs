// Hook PostToolUse on the tools that deposit a flow, prepare its launch or resume it, thoth_next_step apart: the
// session works on that flow from their successful answer, and its usage goes to it (flows.jsonl). The deposit gives
// the flow of its answer; thoth_flow_status counts only for a deposited flow, the first call of the procedure on a
// flow deposited by the web form; the others, the flow of their call. A subagent's call never moves the session.
import { answerOf, markFlow, readHookInput, sessionDir, succeeded } from "./session-state.mjs";

const input = await readHookInput();

/** The flow the call puts the session on, or null. */
function flowOf(tool, answer) {
  if (tool.endsWith("__thoth_deposit_original")) return typeof answer?.flowId === "string" ? answer.flowId : null;
  if (tool.endsWith("__thoth_flow_status") && answer?.state !== "deposited") return null;
  return typeof input.tool_input?.flowId === "string" ? input.tool_input.flowId : null;
}

const flowId = flowOf(String(input.tool_name ?? ""), answerOf(input.tool_response));
if (typeof input.agent_id !== "string" && flowId !== null && succeeded(input.tool_response))
  markFlow(sessionDir(input.session_id), flowId);
