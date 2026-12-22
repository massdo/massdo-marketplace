import { isSessionId, thothConnection } from "./connection.mjs";
import { answerOf } from "./session-state.mjs";

export function waitedStep(input, env = process.env) {
  if (env.CLAUDECODE !== "1" || thothConnection(env) === null || !isSessionId(input.session_id)) return null;
  const answer = answerOf(input.tool_response);
  const flowId = input.tool_input?.flowId;
  if (answer?.kind !== "working" || answer.overdue !== false || typeof flowId !== "string") return null;
  return {
    sessionId: input.session_id,
    flowId,
    stepId: answer.stepId,
    startedAt: answer.startedAt,
    deadline: Date.parse(answer.startedAt) + answer.maxDurationMinutes * 60_000,
  };
}
