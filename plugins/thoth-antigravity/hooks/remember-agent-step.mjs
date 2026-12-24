import { existsSync } from "node:fs";
import path from "node:path";

import { agentStepFile, currentFlow, readHookInput, readJsonStrict, sessionDir, writeJson } from "./session-state.mjs";

const isRecord = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

const input = await readHookInput();
if (typeof input.agent_id === "string" && typeof input.session_id === "string") {
  const folder = sessionDir(input.session_id);
  const file = agentStepFile(folder, input.agent_id);
  if (!existsSync(file)) {
    const flowId = currentFlow(folder);
    if (flowId !== null) {
      const step = readJsonStrict(path.join(folder, "step.json"));
      if (step.status === "missing") {
        writeJson(file, { flowId, stepId: null, tools: null });
      } else if (
        step.status === "invalid" ||
        !isRecord(step.value) ||
        !Object.hasOwn(step.value, "tools") ||
        (step.value.tools !== null && !Array.isArray(step.value.tools)) ||
        (step.value.flowId !== null && typeof step.value.flowId !== "string")
      ) {
        const stepId = isRecord(step.value) && typeof step.value.stepId === "string" ? step.value.stepId : null;
        writeJson(file, { flowId, stepId, tools: [] });
      } else {
        const sameFlow = step.value.flowId === flowId;
        writeJson(file, {
          flowId,
          stepId: sameFlow && typeof step.value.stepId === "string" ? step.value.stepId : null,
          tools: sameFlow ? step.value.tools : null,
        });
      }
    }
  }
}
