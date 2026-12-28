# Specification advisor through a CLI

Read this file only when a specification advisor consultation runs through a CLI — under
rule 3 of `## Model selection` (when the current client does not offer the requested model, or
when its subagent mechanism cannot pass the exact requested version or exact requested effort),
when `cli` or another client is named for the advisor, or when the calling agent cannot launch
a native subagent (the client has none or the calling agent is already a subagent). The advisor
runs in its own process, stays strictly read-only (no file edits, no mutating commands, no
Nestor writes), reads only the repository and the web, and has no access to the journal.

## Resolve the CLI, model and effort

### Scope of the request

- **No CLI name and no advisor model** (`cli` alone, `cli <effort>`, effort-only delegation
  from `### Specification advisor`, or a calling agent unable to launch a native subagent with
  no advisor model or CLI named): run the calling agent's own model through the calling agent's
  own client CLI (`codex`, `claude`, or `agy`) while applying `### Effort resolution` below —
  pass an explicitly requested effort verbatim (even if lower than the calling agent's effort),
  and use the calling agent's own effort only when no effort was named.
- **Named CLI without a model** (`cli codex`, `cli claude`, `cli agy`, or another client named
  without `cli` and without a model): run that CLI's default model by omitting `--model`, with
  the effort rule below. Never refuse `claude` without a model.
- **Explicit CLI with a model** (`cli <agent> <model>` or `<other-client> <model>`): restrict
  the search strictly to that named CLI. If it is absent or cannot run that model or effort,
  apply the rule 4 fallback directly without trying other CLIs.
- **Model without a named CLI** (rule 3): search installed CLIs in the search order below.

### CLI search order (when no specific CLI is named)

1. If the requested model clearly belongs to the native provider of an installed CLI (`codex`,
   `claude`, or `agy`), try that native CLI first.
2. Then try the remaining installed CLIs in this order:
   - CLIs that list their models: `codex debug models` (JSON output including
     `supported_reasoning_levels`) and `agy models` (exact model identifiers).
   - An installed CLI without a model-listing command: `claude` (by trying `claude -p --model
     <requested-model>` on `<dir>/question.md`).
3. If a candidate CLI is unavailable or refuses the model or effort (missing from `PATH`, not
   signed in, model or effort refused, or quota exhausted), continue to the next eligible
   candidate CLI. Trigger the rule 4 fallback only once every eligible CLI is exhausted,
   reusing `<dir>/question.md`.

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

## Write the question

Create a private temporary directory with `mktemp -d` and write the advisor question to
`<dir>/question.md`, including the repository, the pinned commit SHA, the relevant context and
the instruction to stay strictly read-only (no file edits, no mutating commands, no Nestor
writes) and inspect code via Git at the pinned SHA. Keep `<dir>/question.md` strictly neutral
and untouched: never add Antigravity-specific instructions to `<dir>/question.md`, so that
reusing it for another CLI or a rule 4 fallback never leaks client-specific instructions to
another agent.

## Launch the advisor

Run the chosen CLI command from the repository root, with the question directory as `<dir>`.
Include `--model` and `--effort` (or `model_reasoning_effort`) only according to the matching
and effort rules above; omit any flag that those rules omit.

For Codex, `<repo-root>` is the repository root, and `<skills-off>` holds one
`{path="<file>",enabled=false}` entry, comma separated, for each file that
`find -L ~/.codex/skills ~/.agents/skills -name SKILL.md` returns:

```sh
codex exec --ignore-user-config -c 'skills.bundled.enabled=false' -c 'skills.config=[<skills-off>]' [--model <model>] [--config 'model_reasoning_effort="<effort>"'] -c 'web_search="live"' --sandbox read-only --cd <repo-root> --output-last-message <dir>/answer.md - < <dir>/question.md > <dir>/advisor.log 2>&1
```

For Claude, pass `--model <model>` and `--effort <effort>` when selected by the rules above:

```sh
claude -p --safe-mode --setting-sources "" [--model <model>] [--effort <effort>] --tools Bash,WebSearch,WebFetch --allowedTools "Bash(git ls-tree *),WebSearch,WebFetch" --permission-mode dontAsk --no-session-persistence < <dir>/question.md > <dir>/answer.md 2> <dir>/advisor.log
```

For Antigravity, its sandbox allows writes in its working directory, so run it in a disposable
repository holding only the pinned commit `<sha>`. Write `<dir>/settings.json`:

```json
{"toolPermission": "request-review", "permissions": {"allow": ["command(git show)", "command(git diff)", "command(git grep)", "command(git log)", "command(git ls-tree)", "read_url(*)"], "deny": ["write_file(*)", "execute_url(*)", "mcp(*)"]}}
```

Build a separate `<dir>/agy-prompt.md` from `<dir>/question.md` (leaving `<dir>/question.md`
untouched) by appending the Antigravity-only instructions: that the working directory has no
checked-out files, that it may run only those five Git commands, one per call, without a pipe
or a redirection, that it may read web pages with its URL reading tool, and that `answer` holds
the whole answer. Then, from the repository root:

```sh
git init -q <dir>/repo
git -C <dir>/repo fetch -q "$(git rev-parse --path-format=absolute --git-common-dir)" <sha>
(cd <dir>/repo && DEVELOPER_DIR="$(xcode-select -p 2>/dev/null)" agy --sandbox --settings <dir>/settings.json --disable-slash-commands [--model <model>] [--effort <effort>] --output-format json --json-schema '{"type":"object","properties":{"answer":{"type":"string"}},"required":["answer"]}' --print "$(cat <dir>/agy-prompt.md)" < /dev/null > <dir>/result.json 2> <dir>/advisor.log)
```

Write the `structured_output.answer` value of `<dir>/result.json` to `<dir>/answer.md` as is.
Read `<dir>/answer.md` when the command finishes.

### Non-code runbook without a Git repository

When consulting an advisor for a non-code runbook that has no Git repository, create an
empty temporary directory `<dir>/empty` and launch the chosen CLI from it (with a Git
repository, the commands above do not change):

- **Codex:** pass `--skip-git-repo-check` and `--cd <dir>/empty` instead of `<repo-root>`.
- **Claude:** run the same `claude -p --safe-mode ...` command as-is inside `<dir>/empty`.
- **Antigravity (`agy`):** initialize `<dir>/repo` with `git init -q <dir>/repo` and run NO
  `git fetch` (leaving the disposable repository empty), then run the same `agy --sandbox`
  command inside `<dir>/repo`.

## Rule 4 fallback and failures

- **Unavailability (rule 4).** When every eligible CLI is unavailable (missing from `PATH`, not
  signed in, model or effort refused, or quota exhausted — even when `cli` was written), reuse
  the untouched neutral `<dir>/question.md` and do not stop or ask a question:
  - If the calling agent can launch a native subagent, consult a native read-only subagent at
    the calling agent's own model and effort (rule 1) and state in one sentence what was
    requested, what ran instead and why.
  - If the calling agent cannot launch a native subagent, run the calling agent's own client
    CLI at its own model and effort with that same one-sentence explanation. If its own client
    CLI is also unavailable, continue the specification without an advisor, state so in one
    sentence, and escalate to the user only on a major blockage.
- **Execution failure.** If a launched consultation fails for another cause than rule 4
  unavailability (crash, timeout, non-zero exit with an execution error, or an empty
  `answer.md`), do not treat the failed run as an advisor approval; continue carefully and
  escalate to the user if a major blockage remains unsettled.
