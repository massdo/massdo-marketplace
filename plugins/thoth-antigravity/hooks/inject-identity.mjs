import { spawn } from "node:child_process";
import path from "node:path";

import { PLUGIN_ROOT, pluginFingerprint } from "./fingerprint.mjs";
import {
  formatPreToolAllowWithInjected,
  formatPreToolDeny,
  formatPreToolPass,
  isPilotOnlyThothTool,
  isThothTool,
  normalizeHookInput,
  thothToolBaseName,
} from "./host.mjs";
import { readHookInput, readJson, sessionDir, writeJson } from "./session-state.mjs";

const input = normalizeHookInput(await readHookInput());
if (input.host === "antigravity" && !isThothTool(input)) {
  const pass = formatPreToolPass(input);
  if (pass !== "") process.stdout.write(pass);
} else if (input.agentId !== null && isPilotOnlyThothTool(input)) {
  const tool = thothToolBaseName(input) ?? input.toolName;
  process.stdout.write(formatPreToolDeny(input, `Un sous-agent ne peut pas appeler l'outil pilote ${tool} de Thoth.`));
} else {
  const file = path.join(sessionDir(input.sessionId), "plugin.json");
  let known = readJson(file, null);
  if (known === null) {
    const manifest = readJson(
      path.join(PLUGIN_ROOT, ".claude-plugin", "plugin.json"),
      readJson(path.join(PLUGIN_ROOT, "plugin.json"), {}),
    );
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
    formatPreToolAllowWithInjected(input, {
      sessionId: input.sessionId,
      pluginFingerprint: fingerprint,
      clientHost: input.host,
    }),
  );
}
