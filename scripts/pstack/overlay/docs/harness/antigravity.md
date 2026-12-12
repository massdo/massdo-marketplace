# pstack in Antigravity

pstack skills use Cursor names. In Antigravity (`agy`), read this file once per session, then map each Cursor name in a skill with the tables below. `<pstack>` means the folder that holds `skills/`, `agents/`, and `docs/`. If a Cursor field has no row, drop it and say so. Never pass a field or value the tool schema rejects.

## Tools

| Cursor | Antigravity |
| --- | --- |
| `Task` | `invoke_subagent` |
| `AskQuestion` | `ask_question` (`is_multi_select` instead of `allow_multiple`; put the recommended choice first prefixed with `(Recommended)`; ask trivial yes/no questions in plain text; in `-p` mode ask in plain text). |
| Open a todolist, or copy steps into the todolist tool | `update_steps`. Keep the checklist updated at each phase. |
| Run another pstack skill (`/name` or "the **name** skill") | `read_file` `<pstack>/skills/<name>/SKILL.md` and follow it. Most pstack skills set `disable-model-invocation: true`, so read their `SKILL.md` directly. When you tell the user to type a command, write `/<name>` (Antigravity exposes plugin skills in a flat `/` namespace, filterable by `pstack-agy`). Note that upstream `/swarm` is renamed to `/pstack-swarm` to avoid colliding with Antigravity's built-in `/swarm`. |
| `/loop` | `/goal` for long-running autonomous execution, and the `schedule` tool for recurring or timed checks. |
| `create-skill` | Built-in `agy-customizations` skill or `/learn`. |
| `Plan Mode` | `/plan`. |
| `visual-parity` | `/browser`. |
| `image-generation` tool | Invoke the `image-generator` subagent via `invoke_subagent(TypeName="image-generator", ...)`. |

## Subagent fields

| Cursor | Antigravity |
| --- | --- |
| `subagent_type: generalPurpose` | `TypeName: "self"`. |
| `poteto-agent`, `comment-sicko` | Bare names `poteto-agent` and `comment-sicko` in `TypeName`. Both are configured with `mainAgent: false` and `subagent: true`. |
| `readonly: true` | `TypeName: "research"`. Note that `research` runs in a read-only sandbox with no network and no MCP access. When a read-only check needs MCP or network access, use `TypeName: "self"`, instruct the subagent not to edit files, and verify `git status` afterward. |
| `readonly: false` | `TypeName: "self"`. Keeps MCP servers and write tools. |
| `environment: "cloud"` | `Workspace: "branch"` or `Workspace: "share"`. Both workspaces are ephemeral when the subagent is killed, so require the subagent to commit its work or write a patch file before finishing. |
| `environment: "local"` | `Workspace: "inherit"` (default). |
| `cloud_base_branch: <b>` | Pass `<b>` in the subagent `Prompt` and instruct it to branch from or check out `<b>` first. |
| `run_in_background: true` | Omit. `invoke_subagent` always runs in the background and notifies you on completion. |
| `resume` | Call `send_message(Recipient=<conversationId>, Message=...)` while the subagent is still active; otherwise spawn a fresh subagent with the prior summary in its `Prompt`. |
| `file_attachments` | List the absolute file paths in the `Prompt`. |

## Models (two-track strategy)

Antigravity uses two tracks for model selection:

1. **Track 1 (`invoke_subagent`, `agents/*.md`, `run_workflow`)** accepts only the four model tiers: `inherit`, `flash_lite`, `flash`, and `pro`.
2. **Track 2 (cross-vendor panels and model discovery)** uses Antigravity's native `swarm` tool to discover exact model IDs (`swarm(action="models", all=true)`) and pin workers to exact cross-vendor models (`swarm(action="add", model=...)`).

### Explicit `swarm` tool authorization

This adapter explicitly authorizes calling the native `swarm` tool (`swarm(action="models", all=true)` and `swarm(action="add", model=...)`) **exclusively** for the following 7 pstack skills:

1. `setup-pstack`
2. `arena`
3. `interrogate`
4. `show-me-your-work`
5. `no-prose`
6. `pstack-swarm`
7. `poteto-mode` (specifically when running `playbooks/eval.md`)

No other pstack skill may call `swarm` unprompted. If `swarm` is unavailable or fails in a session, fall back to `invoke_subagent` with Track 1 tiers (`inherit`, `flash_lite`, `flash`, `pro`) and explicitly announce the degraded single-tier / same-vendor fallback in your reply.

### `swarm` protocol and blinding rules

- **Spawn and collect:** Call `swarm(action="add", name="<worker>", model="<slug>", workspace="inherit"|"share"|"branch", brief="...")`. Communicate via `post_message`, read results via `read_board`, sleep via `swarm_wait`, and collect or commit all changes before calling `swarm(action="kill", name="<worker>")` (killing a worker permanently deletes its `share`/`branch` workspace).
- **Public board — preserve blinding:** Every `brief`, message, and `swarm(action="status")` entry (including exact model names) is visible to all members of the same swarm. Never co-locate blind candidates with each other or a blind judge with candidates on the same swarm board. For blind evaluation (`playbooks/eval.md`, `no-prose`, and the cross-judge in `arena`), kill candidate workers and pass only sanitized outputs/labels to a fresh isolated judge (via `invoke_subagent` or a separate isolated `agy -p --model <slug>` run when available).

### Model mapping

| Cursor | Antigravity |
| --- | --- |
| `claude-` (e.g. `claude-opus-5-5-xhigh-fast`, `claude-opus-5-5-high-fast`, `claude-fable-5-2-high`) | Track 1 (`invoke_subagent`): `pro` (or `inherit`). Track 2 (the 7 `swarm`-authorized skills): pin an available exact model from `swarm(action="models", all=true)` / `agy models`, such as `claude-opus-5-5-high` or `claude-sonnet-5-5-high`. Antigravity does not expose `claude-fable-*`, `-fast` suffixes, or `claude-opus-5-5-xhigh`. |
| `grok-`, `gpt-` | Track 1: `pro` or `inherit`. Track 2: pick an available cross-vendor model from `swarm(action="models", all=true)` / `agy models` (for example `gemini-4-neon-xhigh` paired with `claude-opus-5-5-high`), and state the substitution. |
| `gemini-4-neon-xhigh` and other `gemini-*` slugs | Track 1: `pro` (or `flash` / `flash_lite` for light work). Track 2: pin the exact slug (e.g. `gemini-4-neon-xhigh`, `gemini-4-neon-high`, `gemini-4-neon-medium`) when listed by `swarm(action="models", all=true)`. |
| `auto` or `inherit-parent` | Track 1: `Model: "inherit"` (or omit `Model`). Track 2: omit `model` on `swarm(action="add")`. |
| `~/.gemini/config/rules/pstack-models.md` (`pstack-models.mdc` in upstream) | Always-on Antigravity rule written by `/setup-pstack`. It MUST contain YAML frontmatter with `trigger: always_on`; without `trigger`, Antigravity silently ignores the rule file. |

## Paths and transcripts

| Concept | Antigravity |
| --- | --- |
| Project and user skills | `.agents/skills/` and `~/.gemini/config/skills/`. Antigravity scans only 1 directory level deep under each skills directory, so place skills directly at `.agents/skills/<skill-name>/SKILL.md` (not nested under a handle subdirectory). |
| Installed plugins and manifest | `.agents/plugins/pstack-agy/`, `~/.gemini/config/plugins/pstack-agy/`, and `.antigravity-plugin/plugin.json`. |
| Model configuration rule | `~/.gemini/config/rules/pstack-models.md` with `trigger: always_on` in YAML frontmatter. |
| Session transcripts | `<appDataDir>/brain/<conversation-id>/.system_generated/logs/transcript.jsonl` (where `<appDataDir>` is `~/.gemini/antigravity-cli` or `~/.gemini/antigravity`). Use `agy conversations list` to inspect conversations; note that Antigravity does not group transcript directories by workspace path. |
| Upstream GitHub links | When a skill links to `https://github.com/cursor/plugins/blob/.../pstack/<path>` and `<pstack>/<path>` exists locally, read the local copy instead of fetching it. |

## Cursor-only features

Antigravity has no Cursor Automations, Bugbot trigger, Cursor cloud agent dashboard, `cursor-team-kit`, or `/visualize`. When a step needs one, emit one line in your reply:

`Skipped in Antigravity: <step>. <reason>.`

Then continue to the next step. Do not stop, ask, or retry. When a later step needs a value the skipped step would have produced, leave a named placeholder and note it in the skip line.

| Cursor-only feature | Antigravity behavior |
| --- | --- |
| Cursor Automations (`automations/`, `update_state`, `api2.cursor.sh/automations`, `SendToUser`) | Skip with the line above. |
| Bugbot | Triage existing Bugbot comments on a GitHub PR as ordinary review threads using `gh`. Skip any step that triggers, waits for, or configures Bugbot. |
| Cursor cloud agents | Map `environment: "cloud"` to `Workspace: "branch"` or `"share"`. Skip any step that queries a Cursor cloud dashboard or remote VM. |
| `cursor-team-kit` (`/deslop`, `control-ui`, `control-cli`) and `/visualize` | Skip with the line above unless the user's project provides an equivalent local command or skill. |
| Built-in PR tool | Use `gh` directly (`gh pr create`, `gh pr view`, etc.). Not a skip. |
