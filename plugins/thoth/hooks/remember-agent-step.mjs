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
