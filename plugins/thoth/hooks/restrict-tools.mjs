// Hook PreToolUse on every tool: within a lot agent, refuses a tool outside the list of the agent step.
// The tools of Thoth stay allowed, the server checking their use by step, and so do the tools of the host that an
// agent needs to load its tools and hand back its report; the main session is never restricted.
import path from "node:path";

import { formatPreToolDeny, formatPreToolPass, isThothTool, normalizeHookInput } from "./host.mjs";
import { readHookInput, readJson, sessionDir } from "./session-state.mjs";

const AGENT_TOOLS = ["SubagentHandback", "ToolSearch"];

const input = normalizeHookInput(await readHookInput());
const tool = input.toolName;
if (input.agentId !== null && !isThothTool(input) && !AGENT_TOOLS.includes(tool)) {
  const step = readJson(path.join(sessionDir(input.sessionId), "step.json"), null);
  if (Array.isArray(step?.tools) && !step.tools.includes(tool)) {
    const allowed =
      step.tools.length > 0 ? `outils permis : ${step.tools.join(", ")}` : "seuls les outils de Thoth sont permis";
    process.stdout.write(
      formatPreToolDeny(input, `L'étape ${String(step.stepId)} de Thoth n'autorise pas l'outil ${tool} (${allowed}).`),
    );
    process.exit(0);
  }
}
const pass = formatPreToolPass(input);
if (pass !== "") process.stdout.write(pass);
