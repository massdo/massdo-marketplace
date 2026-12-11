// Host adapter for the plugin's hooks: normalizes Claude Code (snake_case) and Antigravity (camelCase protojson)
// hook inputs and formats strict host-specific outputs.

const CLAUDE_THOTH_PREFIX = "mcp__plugin_thoth_thoth__";
// Only Thoth's own server names: `thoth` (configured by hand), `thoth_thoth` (plugin `thoth`, server `thoth`), and the
// Claude Code plugin name. A third-party server whose name merely contains "thoth" is not Thoth: it gets neither the
// session's identity nor an automatic approval.
const GENERIC_THOTH_PREFIX = /^mcp__(?:plugin_thoth_)?thoth(?:_thoth)?__/u;

/** Whether the hook input or environment comes from Antigravity rather than Claude Code. */
export function isAntigravityHost(input, env = process.env) {
  if (input && typeof input === "object") {
    if (
      typeof input.conversationId === "string" ||
      (typeof input.toolCall === "object" && input.toolCall !== null) ||
      typeof input.hookEventName === "string" ||
      typeof input.transcriptPath === "string"
    ) {
      return true;
    }
    if (
      typeof input.session_id === "string" ||
      typeof input.tool_name === "string" ||
      typeof input.hook_event_name === "string" ||
      typeof input.transcript_path === "string"
    ) {
      return false;
    }
  }
  return Boolean(env.PLUGIN_ROOT) && !env.CLAUDE_PLUGIN_ROOT;
}

const isRecord = (value) => typeof value === "object" && value !== null && !Array.isArray(value);

const isThothServerName = (name) => typeof name === "string" && (name === "thoth" || name === "thoth_thoth");

/**
 * Normalizes a hook JSON payload from Claude Code or Antigravity into one common shape.
 * For Antigravity lazy MCP calls (`call_mcp_tool`), unwraps `Arguments` and records `isLazyMcp: true`.
 */
export function normalizeHookInput(input, env = process.env) {
  const raw = isRecord(input) ? input : {};
  const host = isAntigravityHost(raw, env) ? "antigravity" : "claude";
  if (host === "claude") {
    return {
      host,
      sessionId: typeof raw.session_id === "string" ? raw.session_id : null,
      eventName: typeof raw.hook_event_name === "string" ? raw.hook_event_name : null,
      cwd: typeof raw.cwd === "string" ? raw.cwd : null,
      transcriptPath: typeof raw.transcript_path === "string" ? raw.transcript_path : null,
      agentId: typeof raw.agent_id === "string" ? raw.agent_id : null,
      agentTranscriptPath: typeof raw.agent_transcript_path === "string" ? raw.agent_transcript_path : null,
      toolName: typeof raw.tool_name === "string" ? raw.tool_name : "",
      mcpServerName: null,
      isLazyMcp: false,
      stepIdx: null,
      fullyIdle: false,
      toolInput: isRecord(raw.tool_input) ? raw.tool_input : {},
      toolResponse: raw.tool_response,
      toolError: null,
    };
  }
  const call = isRecord(raw.toolCall) ? raw.toolCall : null;
  const rawName = typeof call?.name === "string" ? call.name : "";
  const rawArgs = isRecord(call?.args) ? call.args : {};
  const isLazyMcp = rawName === "call_mcp_tool";
  const mcpServerName = isLazyMcp && typeof rawArgs.ServerName === "string" ? rawArgs.ServerName : null;
  const toolName = isLazyMcp ? (typeof rawArgs.ToolName === "string" ? rawArgs.ToolName : "") : rawName;
  const toolInput = isLazyMcp ? (isRecord(rawArgs.Arguments) ? rawArgs.Arguments : {}) : rawArgs;
  return {
    host,
    sessionId: typeof raw.conversationId === "string" ? raw.conversationId : null,
    eventName: typeof raw.hookEventName === "string" ? raw.hookEventName : null,
    cwd: typeof raw.cwd === "string" ? raw.cwd : null,
    transcriptPath: typeof raw.transcriptPath === "string" ? raw.transcriptPath : null,
    agentId: null,
    agentTranscriptPath: null,
    toolName,
    mcpServerName,
    isLazyMcp,
    stepIdx: Number.isInteger(raw.stepIdx) ? raw.stepIdx : null,
    fullyIdle: raw.fullyIdle !== false,
    toolInput,
    toolResponse: undefined,
    toolError: typeof raw.error === "string" && raw.error.length > 0 ? raw.error : null,
  };
}

/** Whether the normalized tool call targets a Thoth MCP tool. */
export function isThothTool(normalized) {
  const toolName = typeof normalized?.toolName === "string" ? normalized.toolName : "";
  if (normalized?.host === "claude") return toolName.startsWith(CLAUDE_THOTH_PREFIX);
  if (normalized?.isLazyMcp) {
    if (normalized.mcpServerName !== null && normalized.mcpServerName !== undefined) {
      return isThothServerName(normalized.mcpServerName);
    }
    return toolName.startsWith("thoth_");
  }
  return (
    toolName.startsWith(CLAUDE_THOTH_PREFIX) || GENERIC_THOTH_PREFIX.test(toolName) || toolName.startsWith("thoth_")
  );
}

/** The unprefixed Thoth tool name (e.g. `thoth_next_step`, `ping`), or null if not a Thoth tool. */
export function thothToolBaseName(normalized) {
  if (!isThothTool(normalized)) return null;
  if (normalized.toolName.startsWith(CLAUDE_THOTH_PREFIX)) return normalized.toolName.slice(CLAUDE_THOTH_PREFIX.length);
  return normalized.toolName.replace(GENERIC_THOTH_PREFIX, "");
}

/** Formats a PreToolUse approval that injects top-level fields into the Thoth tool arguments. */
export function formatPreToolAllowWithInjected(normalized, injected) {
  if (normalized.host === "antigravity") {
    const overwrite = normalized.isLazyMcp ? { Arguments: { ...normalized.toolInput, ...injected } } : { ...injected };
    return JSON.stringify({ decision: "allow", overwrite });
  }
  return JSON.stringify({
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "allow",
      updatedInput: { ...normalized.toolInput, ...injected },
    },
  });
}

/**
 * Formats a PreToolUse pass-through: empty on Claude Code; on Antigravity, `allow` for Thoth tools so guard hooks do
 * not trigger redundant prompts, and `ask` for third-party or non-Thoth tools so normal permissions apply.
 */
export function formatPreToolPass(normalized) {
  if (normalized.host !== "antigravity") return "";
  return JSON.stringify({ decision: isThothTool(normalized) ? "allow" : "ask" });
}

/** Formats a PreToolUse denial. */
export function formatPreToolDeny(normalized, reason) {
  if (normalized.host === "antigravity") return JSON.stringify({ decision: "deny", reason });
  return JSON.stringify({
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: reason,
    },
  });
}

/** Formats an empty non-PreToolUse hook response (strict protojson `{}` for Antigravity, empty for Claude Code). */
export function formatEmptyOutput(normalized) {
  return normalized.host === "antigravity" ? "{}" : "";
}
