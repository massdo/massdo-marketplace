# Audit through a subagent

Without the word `cli`, a subagent of the current client audits unless `## Model selection`
delegates to [cli.md](cli.md). The calling agent launches it through the client's own subagent
mechanism, with the whole brief as its prompt, waits for it to end and takes its last message
as the report. Nothing is written to a file in this mode.

## Read the words

Read the other words by their meaning, in any order, case or abbreviation, to identify any
requested client, model or effort:

- **Structural contradictions only.** Ask in one line and stop before any read or write only
  when the arguments contradict each other structurally (two conflicting clients, two
  conflicting models or two conflicting efforts for the same audit) or are uninterpretable and
  cannot designate an audit choice. Never ask a question because a model name or identifier is
  unknown in the current client.
- **No model or effort named.** Stay on a subagent of the current client and apply rule 1 of
  `## Model selection`: use the calling agent's own model and effort (or stronger/higher, never
  weaker/lower), letting the subagent inherit the model when the client allows it or naming the
  calling agent's model explicitly otherwise.
- **Current client named alone.** Naming the current client alone without `cli` (such as
  `claude` in Claude Code, `codex` in Codex, or `agy`/`antigravity` in Antigravity) adds
  nothing and stays on a subagent of the current client.
- **Requested model or effort supported by the subagent.** When the user names a model and/or
  effort that the current client offers and its subagent mechanism can pass verbatim (including
  the exact version when a specific version was named, and the exact effort when an effort was
  named), run the subagent with that exact choice, even if weaker or lower than the calling
  agent's own model or effort. When a model is named without an effort, keep the calling
  agent's effort (or the closest higher supported effort, or that model's maximum supported
  effort if its ceiling is lower).
- **Delegate to [cli.md](cli.md) without asking.** Switch to [cli.md](cli.md) in any of these
  cases:
  - The current client does not offer the requested model (including any model name or
    identifier unrecognized by the client, or a specific version the client does not provide —
    never substitute another version).
  - The current client's subagent mechanism cannot pass the exact requested version or exact
    requested effort.
  - Another client (`codex`, `claude`, or `agy`/`antigravity` different from the current
    client) is named, even without `cli` (with or without a model).
  - The calling agent cannot launch a native subagent (the client has no subagent mechanism or
    the calling agent is already a subagent): delegate to [cli.md](cli.md) using the calling
    agent's own client CLI with its own model and effort, or the user's requested CLI, model
    and effort.

## Launch the audit

Launch one subagent through the client's own mechanism, with the whole brief as its prompt.
The subagent inherits the calling agent's configuration, such as its MCP servers,
instructions and hooks, without any restriction of its tools. It may use the client's web
search and web reading tools; the brief's rules, not its tools, are what keep it read-only
and out of the journal.

When [cli.md](cli.md) hands back here for a rule 4 fallback, launch the subagent at the calling
agent's own model and effort as in rule 1, reusing the neutral brief already prepared, and keep
the one-sentence fallback explanation (what was requested, what ran instead and why) for the
note and final reply.

Wait for the subagent to end; its last message is the report. On the user's invocation, say
meanwhile in one sentence that the audit is running, with the client and the model and effort
when chosen. When an agent invoked the skill on its own, keep waiting for the subagent within
the same turn and write nothing before the report: whoever asked, such as the agent that
started a subagent, may receive only what the turn ends with.

On an error of the subagent or an empty last message, write no note: say that the audit failed
and give its cause in plain words. A failed audit never counts as an audit without defects.
