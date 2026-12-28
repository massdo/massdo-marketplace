---
name: audit
description: "Have an independent agent audit one Nestor Plan, Task, or runbook, or one pull request by number, by default a subagent at the calling agent's model and effort or higher. Other arguments choose a CLI, model, or effort by meaning: cli, another client name, or an unavailable model, version, or effort routes through an installed Codex, Claude, or Antigravity (agy) CLI, falling back to the calling agent's model and effort when unavailable. For a Plan or Task, it audits the specification until delivered, then the delivered code; for a runbook, it audits the specification (even without a Git repository) and execution evidence; reports go in a linked Nestor note without triage. For a PR number, it audits changes against title and description. Use when asked to audit a reference or PR number; never for self-review."
argument-hint: "<plan-task-or-runbook-id-or-slug|pr-number> [since:<sha>] [cli] [codex|claude|agy] [model] [effort]"
---

# Nestor Audit

Have one Plan, Task, runbook, or pull request audited by an independent agent: by default a
subagent of the current client, or a Codex, Claude or Antigravity CLI process when requested
or required by the model selection rule. The report on a Plan, Task, or runbook is logged in
a Nestor note linked to that item (never writing a triage block, which belongs to the caller).
The calling agent reads the audited work, pins the commits when a Git repository applies,
writes the brief, launches the audit, waits for its end and gives the report. This file sets
the model selection rule and routes the audit: each step lives in the reference files it names.

## Identify the plugin version

Pass `{ "version_hash": "2f15387d1142d46de" }` on every Nestor MCP call.

## Model selection

This rule governs every audit and every read-only advisor consultation, in every client:

1. **No model named by the user.** Launch a subagent of the current client with the calling
   agent's own model and effort. A stronger model or higher effort is allowed; a weaker model
   or lower effort is forbidden. Let the subagent inherit the model when the client allows it;
   otherwise name the calling agent's model explicitly.
2. **Model or effort named by the user.** Use that exact choice, even when it is weaker or
   lower than the calling agent's own model or effort.
3. **Model, version or effort unavailable in the client.** If the current client does not offer
   the requested model, or its subagent mechanism cannot pass the exact requested version or
   effort, find an installed CLI (`codex`, `claude`, or `agy`) that offers it and run through
   that CLI, even without the word `cli`. Another version is not the same model: when the user
   asks for a specific version that the client does not offer, switch to a CLI instead of
   substituting another version.
4. **No eligible CLI can run the request.** When every eligible CLI is unavailable (missing
   from `PATH`, not signed in, model or effort refused, or quota exhausted), fall back to the
   calling agent's own model and effort as in rule 1 — or, when the calling agent cannot launch
   a native subagent, to its own client's CLI at its own model and effort. State in one
   sentence what was requested, what ran instead and why. Do not stop the work and do not ask a
   question for this reason. A fallback only changes the model, never the outcome: a run that
   crashes, times out or returns an empty result still fails.

## 1. Invocation

- Claude Code: `/nestor-beta:audit <ref|PR> [since:<sha>] [cli] [agent] [model] [effort]`.
- Codex: `$nestor-beta:audit <ref|PR> [since:<sha>] [cli] [agent] [model] [effort]`.
- Cursor: select the skill, then supply the arguments.

An agent can also invoke the skill on its own, with the same arguments, when an audit is
asked of it: by its user in plain words, by its instructions, or by the agent that started
it, as for a subagent. It then follows these steps itself and ends with the report, which is
the result of the audit for whoever asked.

Read the arguments after the skill name, including a final `ARGUMENTS: …` line when the
client supplies one; an invocation without arguments takes them from the request that asked
for the audit.

## Parameter frame

On direct launch by a human user (never when invoked by another skill or agent, such as
`deliver`), display the [parameter frame](../nestor-beta/references/parameter-frame.md)
immediately at launch before starting the audit (title `AUDIT`). Perform only minimal
read-only reads (`get_item` on a Nestor reference).

- Target line: `┃ <slug> (<short title>)` for a Nestor item (raw `┃ <ref>` if not found) or
  `┃ PR #<n>` for a pull request number; omit if no reference or number was supplied.
- Canonical lines: `🟧 AUDIT` (`🟧 AUDIT : <words>` when model, effort, or CLI words are
  typed; default `⬜ audit : <current subagent> (<default>)` otherwise) and `🟨 SINCE`
  (`🟨 SINCE : <sha>` when `since:<sha>` is typed; `⬜ s̶i̶n̶c̶e̶` when inactive).
- Unknown model names NEVER trigger an ambiguity question; show them verbatim on `🟧 AUDIT`
  and forward them to `## Model selection` (rule 3).

## 2. Route the audit

The first word is either a Nestor reference — an id, an id prefix or an exact slug — or a
pull request number: digits only, with or without a leading `#`. Without a reference or a
number, ask for one in one line and stop.

Before forwarding the remaining words to the mode file, extract any optional `since:<sha>`
token (a commit SHA for a targeted incremental code audit after a prerequisite propagation
or assembly-conflict fix). Pass `since:<sha>` to the branch file and
[references/brief.md](references/brief.md), never as a model, client or effort word.

The word `cli` or `CLI`, anywhere among the other words, starts in CLI mode
([references/cli.md](references/cli.md)); without it, start in subagent mode
([references/subagent.md](references/subagent.md)). The mode file reads every other word: a
client, a model or an effort.

Mode handoff is allowed only when `## Model selection` calls for it:

- [references/subagent.md](references/subagent.md) delegates to
  [references/cli.md](references/cli.md) when the current client does not offer the requested
  model (rule 3), when its subagent mechanism cannot pass the exact requested version or exact
  requested effort, when another client is named even without `cli`, or when the calling agent
  cannot launch a native subagent.
- [references/cli.md](references/cli.md) delegates back to
  [references/subagent.md](references/subagent.md) for the rule 4 fallback when no eligible CLI
  can run the request and the calling agent can launch a native subagent.

Read the files in this order, reading the other mode file only on a handoff above and never
reading the other branch file:

1. The initial mode file, [references/subagent.md](references/subagent.md), or
   [references/cli.md](references/cli.md) with the word `cli`, to validate the words and
   resolve the execution mode before any read or write.
2. The branch file, [references/nestor-item.md](references/nestor-item.md) for a reference,
   or [references/pull-request.md](references/pull-request.md) for a number, to read the
   audited work, pin its commits and write its part of the brief.
3. [references/brief.md](references/brief.md), to complete the brief.
4. The active mode file, to launch the audit and wait for the report (following a rule 4
   handoff if all eligible CLIs are unavailable).
5. The branch file again, to end the audit: the linked note and citation for a Plan, Task,
   or runbook (returning the note id without a link when a reserved runbook refuses linking),
   or the link to the pull request for a number.
