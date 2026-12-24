import path from "node:path";

import {
  formatPreToolDeny,
  formatPreToolPass,
  isPilotOnlyThothTool,
  isThothTool,
  normalizeHookInput,
  thothToolBaseName,
} from "./host.mjs";
import { agentStepFile, readHookInput, readJsonStrict, sessionDir } from "./session-state.mjs";

const AGENT_TOOLS = ["SubagentHandback", "ToolSearch"];
const isRecord = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

const input = normalizeHookInput(await readHookInput());
const tool = input.toolName;

const deny = (reason) => {
  process.stdout.write(formatPreToolDeny(input, reason));
  process.exit(0);
};

const denyNative = (stepId, tools) => {
  const allowed =
    Array.isArray(tools) && tools.length > 0
      ? `outils permis : ${tools.join(", ")}`
      : "seuls les outils de Thoth sont permis";
  deny(`L'étape ${String(stepId ?? "en cours")} de Thoth n'autorise pas l'outil ${tool} (${allowed}).`);
};

if (input.agentId !== null && isPilotOnlyThothTool(input)) {
  const base = thothToolBaseName(input) ?? tool;
  deny(`Un sous-agent ne peut pas appeler l'outil pilote ${base} de Thoth.`);
}

if (input.agentId !== null && !isThothTool(input) && !AGENT_TOOLS.includes(tool)) {
  const folder = sessionDir(input.sessionId);
  const agent = readJsonStrict(agentStepFile(folder, input.agentId));
  if (agent.status === "invalid") {
    denyNative(null, null);
  } else if (agent.status === "ok") {
    const value = agent.value;
    if (!isRecord(value) || !Object.hasOwn(value, "tools") || (value.tools !== null && !Array.isArray(value.tools))) {
      denyNative(isRecord(value) ? value.stepId : null, null);
    } else if (Array.isArray(value.tools) && !value.tools.includes(tool)) {
      denyNative(value.stepId, value.tools);
    }
  } else {
    const step = readJsonStrict(path.join(folder, "step.json"));
    if (step.status === "invalid" || (step.status === "ok" && !isRecord(step.value))) {
      denyNative(null, null);
    } else if (step.status === "ok") {
      if (!Object.hasOwn(step.value, "tools") || (step.value.tools !== null && !Array.isArray(step.value.tools))) {
        denyNative(step.value.stepId, null);
      } else if (Array.isArray(step.value.tools) && !step.value.tools.includes(tool)) {
        denyNative(step.value.stepId, step.value.tools);
      }
    }
  }
}

const pass = formatPreToolPass(input);
if (pass !== "") process.stdout.write(pass);
