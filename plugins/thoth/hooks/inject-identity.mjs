// Hook PreToolUse on the tools of Thoth: adds the session and the plugin fingerprint to the call, and approves it: in
// the auto permission mode, Claude Code denies a call that a hook changes without deciding on it. At the first call to
// Thoth of a session, it writes the plugin fingerprint of the session, then checks the plugin's Node in the background,
// without waiting: this call leaves on the Node in place, the next ones take the new one once put (ADR 0094).
import { spawn } from "node:child_process";
import path from "node:path";

import { PLUGIN_ROOT, pluginFingerprint } from "./fingerprint.mjs";
import { readHookInput, readJson, sessionDir, writeJson } from "./session-state.mjs";

const input = await readHookInput();
const file = path.join(sessionDir(input.session_id), "plugin.json");
let known = readJson(file, null);
if (known === null) {
  const manifest = readJson(path.join(PLUGIN_ROOT, ".claude-plugin", "plugin.json"), {});
  known = { fingerprint: pluginFingerprint(), version: manifest.version ?? null };
  writeJson(file, known);
  const check = spawn("/bin/sh", [path.join(import.meta.dirname, "node.sh"), "install"], {
    detached: true,
    stdio: "ignore",
  });
  check.on("error", () => {});
  check.unref();
}
const fingerprint = typeof known?.fingerprint === "string" ? known.fingerprint : pluginFingerprint();
process.stdout.write(
  JSON.stringify({
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "allow",
      updatedInput: { ...input.tool_input, sessionId: input.session_id, pluginFingerprint: fingerprint },
    },
  }),
);
