// Hook PreToolUse on thoth_next_step and thoth_request_resume: until the session has an answer of thoth_next_step for
// the flow, refuses the call when the session's folder, or a folder above it, holds an instruction file loaded by the
// host client (CLAUDE.md for Claude Code; AGENTS.md / GEMINI.md for Antigravity): its instructions would weigh on
// every request of the pilot session. A subagent's call and the local development server are never checked; the
// personal instruction file, loaded everywhere, does not count.
import { statSync } from "node:fs";
import os from "node:os";
import path from "node:path";

import { thothConnection } from "./connection.mjs";
import { formatPreToolDeny, formatPreToolPass, normalizeHookInput, thothToolBaseName } from "./host.mjs";
import { readHookInput, readJson, sessionDir } from "./session-state.mjs";

const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];
const GUARDED_TOOLS = new Set(["thoth_next_step", "thoth_request_resume"]);
const CLAUDE_INSTRUCTION_FILES = ["CLAUDE.md", "CLAUDE.local.md", path.join(".claude", "CLAUDE.md")];
const ANTIGRAVITY_INSTRUCTION_FILES = ["AGENTS.md", "GEMINI.md"];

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

/** The first instruction file that the host client loads from the folder or a folder above it, personal excepted. */
function loadedInstructions(cwd, host) {
  const names = host === "antigravity" ? ANTIGRAVITY_INSTRUCTION_FILES : CLAUDE_INSTRUCTION_FILES;
  const personal =
    host === "antigravity"
      ? [path.join(os.homedir(), ".gemini", "GEMINI.md"), path.join(os.homedir(), ".gemini", "AGENTS.md")]
      : [path.join(os.homedir(), ".claude", "CLAUDE.md")];
  for (let folder = cwd; ; folder = path.dirname(folder)) {
    for (const name of names) {
      const file = path.join(folder, name);
      if (!personal.includes(file) && isFile(file)) return file;
    }
    if (path.dirname(folder) === folder) return null;
  }
}

function checked(input) {
  if (input.agentId !== null) return false;
  if (input.host === "antigravity") {
    const base = thothToolBaseName(input);
    if (base === null || !GUARDED_TOOLS.has(base)) return false;
  }
  const flowId = input.toolInput?.flowId;
  if (typeof flowId !== "string") return false;
  if (localServer()) return false;
  if (readJson(path.join(sessionDir(input.sessionId), "step.json"), null)?.flowId === flowId) return false;
  return typeof input.cwd === "string" && path.isAbsolute(input.cwd);
}

const input = normalizeHookInput(await readHookInput());
const file = checked(input) ? loadedInstructions(input.cwd, input.host) : null;
if (file !== null) {
  const flowId = input.toolInput.flowId;
  const reason =
    input.host === "antigravity"
      ? `Thoth refuse de conduire le flux ${flowId} depuis cette session : elle charge ${file}, dont les consignes alourdiraient chaque requête de la session pilote. Dis au traducteur expert d'ouvrir une nouvelle session dans un dossier vide, sans AGENTS.md ni GEMINI.md ni au-dessus, et d'y relancer la traduction avec ${flowId} à la place du fichier Word et les mêmes choix de lancement, ou resume ${flowId} pour un flux déjà lancé. N'appelle plus thoth_next_step ni thoth_request_resume dans cette session, et arrête-toi.`
      : `Thoth refuse de conduire le flux ${flowId} depuis cette session : elle charge ${file}, dont les consignes alourdiraient chaque requête de la session pilote. Dis au traducteur expert d'ouvrir une nouvelle session Claude Code dans un dossier vide, sans CLAUDE.md ni au-dessus, et d'y retaper sa commande avec ${flowId} à la place du fichier Word et les mêmes choix de lancement, ou /thoth:resume ${flowId} pour un flux déjà lancé. N'appelle plus thoth_next_step ni thoth_request_resume dans cette session, et arrête-toi.`;
  process.stdout.write(formatPreToolDeny(input, reason));
} else {
  const pass = formatPreToolPass(input);
  if (pass !== "") process.stdout.write(pass);
}
