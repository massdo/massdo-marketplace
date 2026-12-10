// The address of Thoth, given by Claude Code's userConfig option (CLAUDE_PLUGIN_OPTION_SERVER_URL), or for other
// clients (e.g. Antigravity) by THOTH_SERVER_URL or a local plugin config.json ({ "serverUrl": "https://..." }).
import { readFileSync } from "node:fs";
import path from "node:path";

function configuredServerUrl(env) {
  const candidates = [];
  if (env.PLUGIN_DATA) candidates.push(path.join(env.PLUGIN_DATA, "config.json"));
  if (env.HOME) candidates.push(path.join(env.HOME, ".local", "share", "thoth", "config.json"));
  for (const file of candidates) {
    try {
      const parsed = JSON.parse(readFileSync(file, "utf8"));
      const value = typeof parsed?.serverUrl === "string" ? parsed.serverUrl : parsed?.server_url;
      if (typeof value === "string" && value.trim() !== "") return value.trim();
    } catch {
      // Missing or unreadable config file: try the next source.
    }
  }
  return "";
}

/** The connection to Thoth, or null while the address is unset. */
export function thothConnection(env = process.env) {
  const url = env.CLAUDE_PLUGIN_OPTION_SERVER_URL || env.THOTH_SERVER_URL || configuredServerUrl(env);
  if (!url) return null;
  return { url: url.replace(/\/+$/, "") };
}

/** The header that authenticates a hook's call by the host session it runs for (ADR 0038). */
export const SESSION_HEADER = "x-thoth-session";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** A session identifier accepted by Thoth (Claude Code session_id or Antigravity conversationId): a UUID. */
export const isSessionId = (value) => typeof value === "string" && UUID.test(value);
