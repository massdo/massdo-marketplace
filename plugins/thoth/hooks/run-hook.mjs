// Test support: runs a hook script as Claude Code does, its JSON input on the standard input.
import { spawn } from "node:child_process";
import path from "node:path";

/** Runs plugin/hooks/<script> with the input and the environment given; server-URL sources are cleared by default. */
export function runHook(script, input, env = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [path.join(import.meta.dirname, script)], {
      env: {
        ...process.env,
        CLAUDE_PLUGIN_OPTION_SERVER_URL: "",
        THOTH_SERVER_URL: "",
        PLUGIN_DATA: "",
        HOME: "",
        ...env,
      },
    });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => (stdout += chunk));
    child.stderr.on("data", (chunk) => (stderr += chunk));
    child.on("error", reject);
    child.on("close", (status) => resolve({ status, stdout, stderr }));
    child.stdin.end(JSON.stringify(input));
  });
}
