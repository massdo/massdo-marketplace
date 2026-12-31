# Parameter frame

Shared visual and behavioral specification for the launch parameter frame displayed by
Nestor Beta skills that accept parameters.

## When to display (and when to suppress)

- **Direct user launch only:** display the frame once, immediately at launch, before any
  work, lookup beyond the minimal read-only reads below, or mutation — including under
  `yolo` in `ship`, `merge`, `release`, and `deploy`.
- **No confirmation pause:** after showing the frame, start the skill immediately without
  asking the user to confirm the parsed parameters, even when a clear typo was silently
  corrected (for example `paralèle` shown as `PARALLEL`).
- **Strict suppression when chained or invoked by an agent:** NEVER display a parameter
  frame when the skill is invoked by another skill OR by another agent, including fresh
  subagents spawned by a skill (`spec`, `audit`, `build`, `merge`, `release`, or `deploy`
  invoked by `deliver`, `ship`, `deploy`, or a runbook step). Only the single top-level
  skill launched directly by the human user displays its own frame, once.
- **Skills without parameters:** never display a parameter frame.

## Visual format

Render the frame inside a fenced `text` code block using heavy box-drawing characters open
on the right (no right border):

- **Top bar:** `┏━ <SKILL> ━...` with `<SKILL>` in uppercase English (matching the skill
  name, for example `DELIVER`, `SHIP`, `NEXT-TASKS`).
- **Body lines:** each line begins with `┃ ` (heavy vertical bar plus one space).
- **Bottom bar:** `┗━━...` matching the exact visual column width of the top bar, with a
  minimum width of 19 columns (expand both bars equally if the title exceeds 19 columns).

Example (`deliver` with `yolo`, `paralèle` corrected to `PARALLEL`, and `target: staging`):

```text
┏━ DELIVER ━━━━━━━━
┃ brown_turtle (export CSV)
┃ 🟥 YOLO
┃ ⬜ w̶o̶r̶k̶t̶r̶e̶e̶
┃ 🟩 PARALLEL
┃ 🟪 TARGET : staging
┃ ⬜ audit : 1 spec + 1 code (défaut)
┃ ⬜ f̶i̶x̶
┃ ⬜ s̶h̶i̶p̶
┃ ⬜ advisor : sous-agent courant (défaut)
┃ ⬜ s̶t̶a̶g̶i̶n̶g̶-̶p̶e̶n̶d̶i̶n̶g̶
┗━━━━━━━━━━━━━━━━━━
```

Example (`ship` with two pull requests and `yolo`, directly above the workflow title line on launch):

```text
┏━ SHIP ━━━━━━━━━━━
┃ PR #12, #16
┃ 🟥 YOLO
┃ ⬜ a̶l̶l̶
┃ ⬜ l̶i̶s̶t̶
┗━━━━━━━━━━━━━━━━━━

━━━ SHIP WORKFLOW ━━━━━━━━━━━━━━━━━━━━━
```

## Fixed color palette

Color always identifies the parameter itself, never its state. Keep the exact same color
mapping in every skill and on every launch:

| Square | Parameter |
| --- | --- |
| `🟥` | `YOLO` |
| `🟦` | `WORKTREE` |
| `🟩` | `PARALLEL` |
| `🟪` | `TARGET` |
| `🟧` | `AUDIT` (model, effort, CLI, audit plan) |
| `🟨` | Every other parameter (`FIX`, `SHIP`, `LIST`, `ALL`, `PROJECT`, `SINCE`, `HUMAN-GO`, `STAGING-PENDING`, `ADVISOR`, `COMMIT`, `TREE`, `RUNBOOK`) |
| `⬜` | Active default (not typed by user) or inactive parameter |

## Line states

List every canonical parameter that the skill's `## Parameter frame` section declares, in the
order of that section. The person must see all the parameters that they can type: never leave a
line out because its parameter was not typed. Each line has exactly one of these states:

1. **Active (explicitly typed):** parameter color square + UPPERCASE parameter name, plus
   ` : <value>` when the parameter carries a value (for example `┃ 🟥 YOLO`,
   `┃ 🟪 TARGET : staging`, `┃ 🟧 AUDIT : 0`). As soon as the user types a parameter, even
   with its default value (such as `target:main` or `prod`) or without any effect on this
   launch, display it in its color square and UPPERCASE without the default label.
2. **Active default (not typed, yet applies):** `⬜` + lowercase unstruck parameter name +
   ` : <value> (<localized default>)`, using `(défaut)` in French, `(default)` in English,
   or the equivalent word in the user's language (for example
   `┃ ⬜ target : main (défaut)` or `┃ ⬜ audit : 1 spec + 1 code (défaut)`).
3. **Inactive / off (not typed and no default applies):** `⬜` + lowercase parameter name
   with Unicode `U+0336` (COMBINING LONG STROKE OVERLAY) placed immediately after every
   character of the name (for example `┃ ⬜ w̶o̶r̶k̶t̶r̶e̶e̶`, `┃ ⬜ f̶i̶x̶`, `┃ ⬜ l̶i̶s̶t̶`,
   `┃ ⬜ t̶a̶r̶g̶e̶t̶`, `┃ ⬜ a̶u̶d̶i̶t̶`, `┃ ⬜ p̶r̶o̶j̶e̶c̶t̶`, `┃ ⬜ s̶i̶n̶c̶e̶`, `┃ ⬜ s̶t̶a̶g̶i̶n̶g̶-̶p̶e̶n̶d̶i̶n̶g̶`).
   NEVER use Markdown `~~strikethrough~~`, which renders literally inside fenced code
   blocks. Because inactive parameters stay in the frame, still show the frame when no
   parameter is active.

## Target line and minimal read-only reads

When the user targets an existing Nestor Task, Plan, runbook, or pull request, place one
uncolored line directly under the top bar:

- Nestor item: `┃ <slug> (<short title>)` (with a concise title in the conversation's
  language, matching the item's meaning without copying a long title).
- Pull request: `┃ PR #<n>`. Several pull requests share the line: `┃ PR #<n>, #<m>`.
- Reference not found during minimal lookup: fall back to the raw reference (`┃ <ref>`)
  and let the skill's own flow report or handle the missing target.
- Free-text idea or no target: omit the target line completely.

Before emitting the frame, perform ONLY the minimal read-only reads strictly required to
populate it (zero writes, zero mutations):

- `get_item` on the supplied reference (plus ancestor Plans in `build` to read effective
  `git.targetBranch` for an attached Task or sub-plan, and `manage_runbook(operation:
  "inspect")` when needed in `deliver` to read how far the recorded `yolo` agreement
  of a runbook goes).
- Read-only project resolution following each skill's own rules: `origin` remote URL or the
  primary repository root folder name when there is no `origin`, exact `get_project` lookup
  by name or id, plus single-match `search_project` ONLY in `doctor`, `next-tasks`, and
  `status` (for an explicit project name in `status`).

## Typos, hesitation, and unknown model names

- **Clear typo:** silently correct obvious misspellings of known parameters (for example
  `paralèle` -> `PARALLEL`), show the normalized parameter in the frame, and start without
  asking.
- **Doubtful word (hesitation):** when a word's meaning is genuinely unclear, ask one short
  question BEFORE starting work. Once the user answers, display the confirmed frame and
  proceed.
- **Strict exemption for unknown model names:** in `deliver` and `audit`, an unrecognized
  model name NEVER triggers an ambiguity question. Display it as typed on the `🟧 AUDIT`
  (or `🟨 ADVISOR`) line and forward it verbatim to `## Model selection` (rule 3) so CLI
  resolution or rule 4 fallback handles it.
- **Skill-specific argument rules:** in `build`, clear typos of known options are silently
  corrected, while out-of-scope or repeated arguments remain rejected as `build` requires.
  In `merge`, `release`, and `deploy`, `runbook:<slug>` and `step:<stepKey>` (plus
  `human-go:<version>` in `deploy`) are recognized parameters, never ambiguous words.

## Placement with workflow headers (`ship`, `merge`, `release`, `deploy`)

- **Direct launch (including `yolo`):** in the **first message only**, emit the parameter
  frame immediately at launch above the standalone workflow title line
  (`━━━ SHIP WORKFLOW ━━━━━━━━━━━━━━━━━━━━━`, `━━━ MERGE WORKFLOW ━━━━━━━━━━━━━━━━━━━━`,
  `━━━ RELEASE WORKFLOW ━━━━━━━━━━━━━━━━━━`, or `━━━ DEPLOY WORKFLOW ━━━━━━━━━━━━━━━━━━━`),
  then continue immediately without waiting for confirmation.
- **Subsequent messages:** keep the skill's workflow header (for `ship`, the step diagram
  derived after reading `REMOTE/main`) and NEVER repeat the parameter frame.
- **Direct `list` mode (`ship list`, `merge list`):** show the parameter frame alone with
  NO workflow header (and suppress `merge`'s frame when `merge list` is delegated by
  `ship list`).
