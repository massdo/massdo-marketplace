// Hook SubagentStart: remembers the flow and the step under which a subagent starts, so that its usage reports keep
// them even when the session has moved to another step before they are sent. The flow is the session's now, from its
// last mark; the step, that of step.json only when it is of the same flow. Outside a flow, nothing is written.
import path from "node:path";

import { agentStepFile, currentFlow, readHookInput, readJson, sessionDir, writeJson } from "./session-state.mjs";

const input = await readHookInput();
if (typeof input.agent_id === "string") {
  const folder = sessionDir(input.session_id);
  const flowId = currentFlow(folder);
  if (flowId !== null) {
    const step = readJson(path.join(folder, "step.json"), null);
    writeJson(agentStepFile(folder, input.agent_id), {
      flowId,
      stepId: step?.flowId === flowId && typeof step.stepId === "string" ? step.stepId : null,
    });
  }
}
