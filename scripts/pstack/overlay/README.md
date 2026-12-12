# PStack-agy (`pstack` for Antigravity)

Portable Antigravity port of [pstack](https://github.com/cursor/plugins/tree/main/pstack), generated reproducibly from the pinned upstream commit.

## Provenance and license

- **Upstream repository:** `https://github.com/cursor/plugins` (`pstack/`)
- **Upstream version:** `0.15.51`
- **Pinned commit:** `c6a1d764ee9eb0308ee099e17c04e566c76128b9`
- **Plugin version:** `1.0.0`
- **Author:** Lauren Tan
- **License:** MIT (see [`LICENSE`](LICENSE))
- **Generator:** `scripts/generate_pstack.py` (configured by `scripts/pstack/upstream.json`, patches in `scripts/pstack/patches/`, and Antigravity overlay in `scripts/pstack/overlay/`)

## Installation

`agy plugin install` requires a local folder or a catalog entry rather than a GitHub subdirectory URL. Clone `massdo/massdo-marketplace` locally and install `plugins/pstack-agy`:

```bash
git clone https://github.com/massdo/massdo-marketplace.git
agy plugin install ./massdo-marketplace/plugins/pstack-agy
```

Verify the installation:

```bash
agy plugin list --json
```

Then run `/setup-pstack` in a new Antigravity session to configure per-role models in `~/.gemini/config/rules/pstack-models.md` (with `trigger: always_on`).

## CLI prerequisites

Some skills and helper scripts invoke external CLIs:

- `gh`: GitHub PR creation, review triage, `worktree-audit.sh`, and `watch-pr`
- `jq`: JSON processing in `worktree-audit.sh` and shell helpers
- `rg`: fast transcript and repository search (`worktree-audit.sh`, `recall`, `automate-me`)
- `bun`: required only for `skills/poteto-mode/scripts/watch-pr/` and `skills/statechart/`

## Context budget footprint

Antigravity enforces separate 20,000-token budgets for always-on rules and for customizations (skills, agents, workflows):

- **Always-on rules shipped by this plugin:** 0 (`docs/harness/antigravity.md` is loaded on demand only when a skill that needs Cursor-to-Antigravity mapping runs; never injected via `rules/AGENTS.md`).
- **Skills:** 59 total — 58 set `disable-model-invocation: true` (invoked explicitly via slash command or read on demand) and 1 (`setup-pstack`) is model-invocable.
- **Agents:** 2 subagents (`poteto-agent`, `comment-sicko`), both configured with `mainAgent: false` and `subagent: true`.
- **Measured metadata footprint:** ~17,000 characters (~4,250 tokens) across all 59 skill + 2 agent frontmatter blocks combined, with only ~1,100 characters (~275 tokens) exposed in the default model-invocable surface (`setup-pstack` + 2 subagent descriptions).

## Known limitations

- **No Cursor Automations:** `automations/benny/` and `skills/make-bot-ui` are excluded. Any step referencing `api2.cursor.sh/automations`, `update_state`, or `SendToUser` is skipped with `Skipped in Antigravity: ...`.
- **No external `cursor-team-kit` or `/visualize`:** References to `/deslop`, `control-ui`, `control-cli`, and `/visualize` are not bundled.
- **No Cursor cloud agents or Bugbot triggers:** `environment: "cloud"` maps to ephemeral Antigravity `branch`/`share` workspaces (requiring commits or patches before exit). Existing Bugbot comments on GitHub PRs are triaged as standard review threads; triggering or waiting for Bugbot is skipped.
- **No guaranteed inline video/image terminal rendering:** `ketchup` and `ketchup-video` keep their workflows, but terminal rendering depends on the user's client.
- **Read-only plugin directories:** `watch-pr/bootstrap.ts` should not run `bun install` inside a read-only installed plugin directory under `~/.gemini/config/plugins/`.
- **Transcript layout:** Antigravity stores transcripts at `<appDataDir>/brain/<conversation-id>/.system_generated/logs/transcript.jsonl` without workspace-path subdirectories. `worktree-audit.sh` searches Antigravity brain directories (overrideable via `PSTACK_TRANSCRIPTS_DIR`) and falls back to `LAST_CHAT=unknown` so active worktrees are never misclassified as `safe`.

## Skill triage table (60 upstream skills)

| Upstream skill | Antigravity status | Notes |
| --- | --- | --- |
| `architect` | Kept + adapter | Reads `docs/harness/antigravity.md` on demand |
| `arena` | Adapted + adapter | Model config path rewritten to `~/.gemini/config/rules/pstack-models.md`; cross-vendor panel authorized to use native `swarm` tool |
| `automate-me` | Adapted + adapter | Paths rewritten to `.agents/skills/` and Antigravity transcripts; reads `docs/harness/antigravity.md` on demand |
| `benchmark-checklist` | Kept | Portable |
| `blast-radius` | Kept | Portable |
| `bro` | Kept | Portable |
| `correct` | Kept | Portable |
| `create-formal-verification-skill` | Kept + adapter | Reads `docs/harness/antigravity.md` on demand |
| `create-verification-skill` | Adapted + adapter | Target paths rewritten to `.agents/skills/verify-<app>/`; reads `docs/harness/antigravity.md` on demand |
| `figure-it-out` | Kept + adapter | Reads `docs/harness/antigravity.md` on demand |
| `how` | Kept + adapter | Reads `docs/harness/antigravity.md` on demand |
| `in-your-own-words` | Kept | Portable |
| `interrogate` | Kept + adapter | Cross-vendor panel authorized to use native `swarm` tool |
| `ketchup` | Kept | Terminal media rendering depends on client |
| `ketchup-video` | Kept | Terminal video rendering depends on client |
| `maintain-formal-verification-skill` | Kept + adapter | Reads `docs/harness/antigravity.md` on demand |
| `maintain-verification-skill` | Adapted + adapter | Target paths rewritten to `.agents/skills/verify-<app>/`; reads `docs/harness/antigravity.md` on demand |
| `make-bot-ui` | **Excluded** | Targets Cursor Automations webhooks and contains a bearer auth header example forbidden by repository validation |
| `no-comments` | Kept + adapter | Delegates to `comment-sicko` subagent |
| `no-prose` | Adapted + adapter | Paths rewritten; cross-vendor evaluation authorized to use native `swarm` tool |
| `poteto-help` | Adapted + adapter | Patched to remove `/make-bot-ui`, rewrite `/swarm` to `/pstack-swarm`, and pin excluded links |
| `poteto-mode` | Adapted + adapter | Cursor-only frontmatter (`icon`, `color`) removed; `worktree-audit.sh` patched; `playbooks/eval.md` authorized to use native `swarm` tool |
| `principle-attack-the-premise` | Kept | Portable principle |
| `principle-boundary-discipline` | Kept | Portable principle |
| `principle-build-the-lever` | Kept | Portable principle |
| `principle-encode-lessons-in-structure` | Kept | Portable principle |
| `principle-exhaust-the-design-space` | Kept | Portable principle |
| `principle-experience-first` | Kept | Portable principle |
| `principle-explain-the-number` | Kept | Portable principle |
| `principle-fix-root-causes` | Kept | Portable principle |
| `principle-foundational-thinking` | Kept | Portable principle |
| `principle-guard-the-context-window` | Kept | Portable principle |
| `principle-laziness-protocol` | Kept | Portable principle |
| `principle-make-operations-idempotent` | Kept | Portable principle |
| `principle-migrate-callers-then-delete-legacy-apis` | Kept | Portable principle |
| `principle-minimize-reader-load` | Kept | Portable principle |
| `principle-model-the-domain` | Kept | Portable principle |
| `principle-never-block-on-the-human` | Kept | Portable principle |
| `principle-outcome-oriented-execution` | Kept | Portable principle |
| `principle-prove-it-works` | Kept | Portable principle |
| `principle-redesign-from-first-principles` | Kept | Portable principle |
| `principle-separate-before-serializing-shared-state` | Kept | Portable principle |
| `principle-sequence-verifiable-units` | Kept | Portable principle |
| `principle-subtract-before-you-add` | Kept | Portable principle |
| `principle-test-behavior-not-implementation` | Kept | Portable principle |
| `principle-type-system-discipline` | Kept + adapter | Portable principle; reads `docs/harness/antigravity.md` on demand |
| `recall` | Adapted + adapter | Transcript paths rewritten to Antigravity brain transcripts; reads `docs/harness/antigravity.md` on demand |
| `reflect` | Adapted | Skill destination paths rewritten to `.agents/skills/` and `~/.gemini/config/skills/` |
| `reframe` | Kept | Portable |
| `setup-pstack` | Adapted + adapter | Writes `~/.gemini/config/rules/pstack-models.md` with `trigger: always_on`, detects via `swarm(action="models", all=true)` / `agy models` |
| `sharpen` | Kept | Portable |
| `show-me-your-work` | Adapted + adapter | Transcript paths rewritten; authorized to use native `swarm` tool |
| `statechart` | Kept | Requires `bun` for helper scripts |
| `swarm` | **Renamed to `pstack-swarm`** + adapter | Avoids collision with Antigravity built-in `/swarm`; authorized to use native `swarm` tool |
| `tdd` | Kept | Portable |
| `teach` | Kept + adapter | Maps image generation to `image-generator` subagent |
| `technical-writing` | Kept + adapter | Reads `docs/harness/antigravity.md` on demand |
| `typescript-best-practices` | Adapted | Cursor-only frontmatter (`paths`) removed |
| `unslop` | Kept | Portable |
| `why` | Kept | Portable |
