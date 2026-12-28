# Audit through a CLI

In CLI mode — entered with the word `cli`, or delegated from [subagent.md](subagent.md) under
`## Model selection` — a Codex, Claude or Antigravity CLI process audits outside this
conversation. The calling agent writes a neutral brief to a file, launches the CLI command and
reads the report back from a file. The auditor only reads the repository and the web, and has
no access to the journal.

## Read the words

Read the other words by their meaning, in any order, case or abbreviation, to identify the
requested CLI (`codex`, `claude`, or `agy`/`antigravity`), model and effort:

- **Structural contradictions only.** Ask in one line and stop before any read or write only
  when the words contradict each other structurally (two conflicting CLIs, two conflicting
  models or two conflicting efforts for the same audit) or are uninterpretable and cannot
  designate an audit choice. Never ask a question because a model name or identifier is
  unknown, and never stop because a CLI is missing from `PATH`: unavailability triggers the
  rule 4 fallback below.
- **No CLI name and no model** (`cli` alone, `cli <effort>`, or effort-only or no-subagent
  delegation from [subagent.md](subagent.md)): run the calling agent's own model through the
  calling agent's own client CLI (`codex`, `claude`, or `agy`) while applying
  `### Effort resolution` below — pass an explicitly requested effort verbatim (even if lower
  than the calling agent's effort), and use the calling agent's own effort only when no effort
  was named.
- **Named CLI without a model** (`cli codex`, `cli claude`, `cli agy`, or another client named
  without `cli` and without a model): run that CLI's default model by omitting `--model`, with
  the effort rule below. Never refuse `claude` without a model.
- **Explicit CLI with a model** (`cli <agent> <model>` or `<other-client> <model>`): restrict
  the search strictly to that named CLI. If it is absent or cannot run that model or effort,
  apply the rule 4 fallback directly without trying other CLIs.
- **Model without a named CLI** (`cli <model>` or delegated from [subagent.md](subagent.md)
  under rule 3): search installed CLIs in the search order below.

## Resolve the CLI, model and effort

### CLI search order (when no specific CLI is named)

1. If the requested model clearly belongs to the native provider of an installed CLI (`codex`,
   `claude`, or `agy`), try that native CLI first.
2. Then try the remaining installed CLIs in this order:
   - CLIs that list their models: `codex debug models` (JSON output including
     `supported_reasoning_levels`) and `agy models` (exact model identifiers).
   - An installed CLI without a model-listing command: `claude` (by trying `claude -p --model
     <requested-model>` on the already written neutral brief).
3. If a candidate CLI is unavailable or refuses the model or effort (missing from `PATH`, not
   signed in, model or effort refused, or quota exhausted), continue to the next eligible
   candidate CLI. Trigger the rule 4 fallback only once every eligible CLI is exhausted,
   reusing `<dir>/brief.md`.

### Model matching and flags

- **Family or short name without a version number:** match the most recent corresponding
  version listed by the chosen CLI, or pass the family alias as-is to a CLI that resolves
  family aliases itself (such as `claude`).
- **Specific version or exact identifier:** require an exact match on that version. Never
  substitute another version.
- **`agy models` effort-suffixed identifiers:** `agy models` publishes effort-suffixed
  identifiers (`<id>-<effort>`). Match the requested model and chosen effort to `<id>-<effort>`
  (or bare `<id>` when present). When the chosen identifier already carries an effort suffix,
  pass only `--model <exact-id>` and omit `--effort` to avoid any conflict between the two
  options; pass `--effort` only when the identifier has no effort suffix or when `--model` is
  omitted.

### Effort resolution

- **Explicit effort named by the user:** pass that exact effort, even if lower than the calling
  agent's effort. Never lower an explicitly requested effort silently. If the target CLI
  refuses it or does not support it for the target model, try the next eligible CLI if any
  remain; otherwise apply the rule 4 fallback.
- **No effort named by the user (inherited from the calling agent):**
  - On a CLI that publishes a per-model effort catalog (`codex debug models` via
    `supported_reasoning_levels`, or `agy models` via effort-suffixed identifiers): use the
    calling agent's effort if the target model accepts it; otherwise choose the closest higher
    effort accepted by that model; if that model's maximum supported effort is lower than the
    calling agent's effort, use that model's maximum supported effort (do not reject the
    requested model or CLI for that reason).
  - On a CLI without an effort catalog (such as `claude`): try the calling agent's effort
    first; if the CLI refuses that inherited effort value, step down one effort level at a time
    until omitting `--effort` (the CLI default) before treating the CLI as unavailable under
    rule 4.

## Write the brief

Create a new private temporary directory with `mktemp -d` and write the brief to
`<dir>/brief.md`. Keep `<dir>/brief.md` strictly neutral and untouched: never add
Antigravity-specific instructions to `<dir>/brief.md`, so that reusing it for another CLI or a
rule 4 fallback never leaks client-specific instructions to another agent.

## Launch the audit

Run the chosen CLI command from the repository root, with the brief's directory as `<dir>`.
Include `--model` and `--effort` (or `model_reasoning_effort`) only according to the matching
and effort rules above; omit any flag that those rules omit.

For Codex, `<repo-root>` is the repository root, and `<skills-off>` holds one
`{path="<file>",enabled=false}` entry, comma separated, for each file that
`find -L ~/.codex/skills ~/.agents/skills -name SKILL.md` returns:

```sh
codex exec --ignore-user-config -c 'skills.bundled.enabled=false' -c 'skills.config=[<skills-off>]' [--model <model>] [--config 'model_reasoning_effort="<effort>"'] -c 'web_search="live"' --sandbox read-only --cd <repo-root> --output-last-message <dir>/report.md - < <dir>/brief.md > <dir>/audit.log 2>&1
```

`--ignore-user-config` keeps the user's memories, MCP servers, plugins and hooks out of the
audit: nothing from another session enters it, and the auditor cannot write to the journal.
Codex keeps its own sign-in. It still loads skills without that configuration, so the two
`skills` overrides turn off its bundled skills and each of the user's own; a whole skills
folder cannot be turned off at once. `--sandbox read-only` lets the auditor change nothing
and gives its commands no network, which is why the calling agent fetches and pins the
commits beforehand. `web_search="live"` lets it search and read the web live through Codex's
hosted web search tool, which the sandbox does not cut off; since `--ignore-user-config`
drops the user's configuration, the override sets it here.

For Claude, pass `--model <model>` and `--effort <effort>` when selected by the rules above:

```sh
claude -p --safe-mode --setting-sources "" [--model <model>] [--effort <effort>] --tools Bash,WebSearch,WebFetch --allowedTools "Bash(git ls-tree *),WebSearch,WebFetch" --permission-mode dontAsk --no-session-persistence < <dir>/brief.md > <dir>/report.md 2> <dir>/audit.log
```

`--safe-mode` and the empty `--setting-sources` keep the user's CLAUDE.md files, memory,
settings, plugins, hooks and MCP servers out of the audit: nothing from another session
enters it, and the auditor cannot write to the journal. Claude Code keeps its own sign-in.
`--tools Bash,WebSearch,WebFetch` with `--permission-mode dontAsk` leaves the auditor only
the commands that change nothing, plus web search and page reads: Git reads run, while file
writes and network requests from Bash commands are refused without waiting for an approval.
`--allowedTools` adds `git ls-tree`, a read that Claude Code does not count among them, and
lets WebSearch and WebFetch read the web without an approval. `--no-session-persistence`
keeps the audit out of the user's sessions.

For Antigravity, its sandbox lets commands write in the folder they run in, so the audit runs
in a disposable repository that holds only the pinned commits. Write `<dir>/settings.json`:

```json
{"toolPermission": "request-review", "permissions": {"allow": ["command(git show)", "command(git diff)", "command(git grep)", "command(git log)", "command(git ls-tree)", "read_url(*)"], "deny": ["write_file(*)", "execute_url(*)", "mcp(*)"]}}
```

Build a separate `<dir>/agy-prompt.md` from `<dir>/brief.md` (leaving `<dir>/brief.md`
untouched) by appending the Antigravity-only instructions: that the working directory has no
checked-out files, that it may run only those five Git commands, one per call, without a pipe
or a redirection, that it may read web pages with its URL reading tool, and that `report` holds
the whole report. Then, from the repository root, with every SHA of the brief as `<shas>`:

```sh
git init -q <dir>/repo
git -C <dir>/repo fetch -q "$(git rev-parse --path-format=absolute --git-common-dir)" <shas>
(cd <dir>/repo && DEVELOPER_DIR="$(xcode-select -p 2>/dev/null)" agy --sandbox --settings <dir>/settings.json --disable-slash-commands [--model <model>] [--effort <effort>] --output-format json --json-schema '{"type":"object","properties":{"report":{"type":"string"}},"required":["report"]}' --print "$(cat <dir>/agy-prompt.md)" < /dev/null > <dir>/result.json 2> <dir>/audit.log)
```

Under `request-review`, a command outside the five `command(...)` rules needs an approval, which
print mode refuses, and a refusal can end the audit early. `--settings` applies to this run
only and is never saved. `DEVELOPER_DIR` lets the Git of macOS run inside the sandbox;
elsewhere it stays empty. The sandbox keeps writes inside the disposable repository. The
Antigravity documentation says that the domains `read_url` allows join the sandbox's network
allowlist, so with `read_url(*)` the sandbox's commands have the network too, which changes
nothing for the five Git reads of a local disposable repository. The deny rules block file
writes, the browser and MCP servers, the journal included, and the brief's web rule also
forbids sending anything. Antigravity still loads the user's global instructions and keeps the
conversation in its history.

Write the `structured_output.report` value of `result.json` to `<dir>/report.md` as is. When
it is missing, check whether the error is a rule 4 unavailability (missing CLI, not signed in,
model or effort refused, quota exhausted); if so, try the next eligible CLI or apply the rule 4
fallback below. Otherwise the audit failed and its cause is in `result.json` or `audit.log`.

### Runbook audit without a Git repository

When auditing a runbook that has no `delivery` steps and no Git repository (such as a trip),
create an empty temporary directory `<dir>/empty` and launch the chosen CLI from it (with a
Git repository, the commands above do not change):

- **Codex:** pass `--skip-git-repo-check` and `--cd <dir>/empty` instead of `<repo-root>`:
  `codex exec --skip-git-repo-check --ignore-user-config -c 'skills.bundled.enabled=false' -c 'skills.config=[<skills-off>]' [--model <model>] [--config 'model_reasoning_effort="<effort>"'] -c 'web_search="live"' --sandbox read-only --cd <dir>/empty --output-last-message <dir>/report.md - < <dir>/brief.md > <dir>/audit.log 2>&1`
- **Claude:** run `claude -p --safe-mode --setting-sources "" [--model <model>] [--effort <effort>] --tools Bash,WebSearch,WebFetch --allowedTools "Bash(git ls-tree *),WebSearch,WebFetch" --permission-mode dontAsk --no-session-persistence < <dir>/brief.md > <dir>/report.md 2> <dir>/audit.log` as-is inside `<dir>/empty`.
- **Antigravity (`agy`):** initialize `<dir>/repo` with `git init -q <dir>/repo` and run NO
  `git fetch` (leaving the disposable repository empty), then run the same `agy --sandbox`
  command inside `<dir>/repo`.

Wait for the process to end without reading `audit.log`; only `report.md` comes back into
the conversation, at the end. When the client cannot keep a command in the foreground until
the audit ends, run it in the background and resume when it ends. On the user's invocation,
say meanwhile in one sentence that the audit is running, with the agent, the model and effort
when chosen, the cited item or the pull request, and the path of `audit.log`. When an agent
invoked the skill on its own, keep waiting for the process within the same turn and write
nothing before the report: whoever asked, such as the agent that started a subagent, may
receive only what the turn ends with.

## Rule 4 fallback and failures

- **Unavailability (rule 4).** When every eligible CLI is unavailable (missing from `PATH`, not
  signed in, model or effort refused, or quota exhausted — even when the user wrote `cli`),
  reuse the untouched neutral `<dir>/brief.md` and do not stop or ask a question:
  - If the calling agent can launch a native subagent, hand back to [subagent.md](subagent.md)
    at the calling agent's own model and effort (rule 1), carrying the one-sentence fallback
    explanation (requested model or CLI, model and effort used, and reason).
  - If the calling agent cannot launch a native subagent (the client has none, or the calling
    agent is already a subagent), run the calling agent's own client CLI at its own model and
    effort with that same one-sentence explanation. Only if its own client CLI is also
    unavailable, stop and explain that no independent auditor can be launched; never
    self-audit.
- **Execution failure.** If a launched run fails for another cause than rule 4 unavailability
  (crash, timeout, non-zero exit with an execution error, or an empty `report.md`), write no
  note: say that the audit failed and give its cause in plain words with the path of the file
  it comes from — the end of `audit.log`, `report.md` for Claude (which prints its errors
  there), or `result.json` for Antigravity. A failed audit never counts as an audit without
  defects.
