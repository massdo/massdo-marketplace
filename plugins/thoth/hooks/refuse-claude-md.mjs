// Hook PreToolUse on thoth_next_step and thoth_request_resume: until the session has an answer of thoth_next_step for
// the flow, refuses the call when the session's folder, or a folder above it, holds a CLAUDE.md that Claude Code
// loads: its instructions would weigh on every request of the pilot session. The lot agent already loads none
// (omitClaudeMd); this is the safety net. A subagent's call and the local development server are never checked; the
// personal CLAUDE.md, loaded everywhere, does not count. It writes nothing when it lets a call through.
import { statSync } from "node:fs";
import os from "node:os";
import path from "node:path";

import { thothConnection } from "./connection.mjs";
import { readHookInput, readJson, sessionDir } from "./session-state.mjs";

const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];
const INSTRUCTION_FILES = ["CLAUDE.md", "CLAUDE.local.md", path.join(".claude", "CLAUDE.md")];

/** Whether the plugin's server is the local development server. */
function localServer() {
  const url = thothConnection()?.url;
  if (!url) return false;
  try {
    return LOCAL_HOSTS.includes(new URL(url).hostname);
  } catch {
    return false;
  }
}

/** Whether a path is a file; an error counts as absent. */
function isFile(file) {
  try {
    return statSync(file).isFile();
  } catch {
    return false;
  }
}

/** The first instruction file that Claude Code loads from the folder or a folder above it, the personal one excepted. */
function loadedInstructions(cwd) {
  const personal = path.join(os.homedir(), ".claude", "CLAUDE.md");
  for (let folder = cwd; ; folder = path.dirname(folder)) {
    for (const name of INSTRUCTION_FILES) {
      const file = path.join(folder, name);
      if (file !== personal && isFile(file)) return file;
    }
    if (path.dirname(folder) === folder) return null;
  }
}

function checked(input) {
  if (typeof input.agent_id === "string") return false;
  const flowId = input.tool_input?.flowId;
  if (typeof flowId !== "string") return false;
  if (localServer()) return false;
  if (readJson(path.join(sessionDir(input.session_id), "step.json"), null)?.flowId === flowId) return false;
  return typeof input.cwd === "string" && path.isAbsolute(input.cwd);
}

const input = await readHookInput();
const file = checked(input) ? loadedInstructions(input.cwd) : null;
if (file !== null) {
  const flowId = input.tool_input.flowId;
  process.stdout.write(
    JSON.stringify({
      hookSpecificOutput: {
        hookEventName: "PreToolUse",
        permissionDecision: "deny",
        permissionDecisionReason: `Thoth refuse de conduire le flux ${flowId} depuis cette session : elle charge ${file}, dont les consignes alourdiraient chaque requête de la session pilote. Dis au traducteur expert d'ouvrir une nouvelle session Claude Code dans un dossier vide, sans CLAUDE.md ni au-dessus, et d'y retaper sa commande avec ${flowId} à la place du fichier Word et les mêmes choix de lancement, ou /thoth:resume ${flowId} pour un flux déjà lancé. N'appelle plus thoth_next_step ni thoth_request_resume dans cette session, et arrête-toi.`,
      },
    }),
  );
}
