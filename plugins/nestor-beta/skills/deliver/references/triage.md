# Audit triage persistence and resume

After every `spec` or `code` audit round, record the triage decision in the audit note
before taking any next action. A later conversation can then resume directly at the
correction step without re-running the audit or re-triaging the report.

Pass the `version_hash` of `SKILL.md` on every Nestor MCP call.

## Triage block format

Append the triage block only to the audit note using `update_item` with
`operation: "append_body"`. Never write it to the body of the Task or Plan (writing there
would revoke approval), never patch the audit note's title, and never alter the original
audit report text.

Use this exact structure (written in a plain text block, with the items of the three lists
written in the audit report's language):

```
## deliver triage
Phase: spec
Anchor: workRevision <n>, target <branch>
Round: explicit 1/2 (cap): default | cli <agent> <effort>

Retained (to fix):
- <defect to fix>

Given to the user: none

Set aside:
- <point set aside> — <concrete reason>
```

Field rules:

- **Heading:** write the exact line `## deliver triage` (on read, also recognize legacy
  `## deliver-task triage` for backward compatibility).
- **`Phase:`** `spec` for a specification audit, `code` for a pull request code audit, or
  `runbook` for a runbook audit.
- **`Anchor:`**
  - In `spec` mode: `Anchor: workRevision <n>, target <branch>`, where `<branch>` is the
    resolved target branch name (never `origin/<target>`, never `version`, and never
    `updatedAt`, because linking a note increments `version` and `updatedAt` while
    `workRevision` changes only when planned work changes). Because `create_item`,
    `update_item`, and a conditional read returning `unchanged: true` omit `workRevision`,
    always read the root item with a full `get_item(ref, scope, known: null)` after every
    specification write, `spec` correction, or reorganisation into a root Plan (after any
    `git.targetBranch` synchronisation) to obtain the exact `item.workRevision` for the
    anchor.
  - In `code` mode: `Anchor: <PR URL> @ <audited head SHA>`, copying the audited head SHA
    from the audit note's header line (compared against the pull request's current
    `headRefOid` on resume).
  - In `runbook` mode: `Anchor: workRevision <n>`, using the audited runbook's
    `item.workRevision` read via `get_item(ref, scope, known: null)`.
- **`Round:`** records the phase's full schedule with exact syntax:
  - Default schedule: `default 1`, `default 1 (<words>)`, `default 2 (repeat)`, or
    `default 2 (repeat) (<words>)`.
  - Explicit schedule (`N >= 1`): `explicit <i>/<N>: <slot 1> | ... | <slot N>`.
  - Explicit schedule with a cap (`up to N audits`):
    `explicit <i>/<N> (cap): <slot 1> | ... | <slot N>`, placing `(cap)` immediately after
    `<i>/<N>` and before `:`.
  - Each `<slot k>` is `default` when round `k` has no audit words; otherwise write that
    round's own clean audit words as-is.
- **Three mutually exclusive lists:** `Retained (to fix):`, `Given to the user:`, and
  `Set aside:` (with a concrete reason for every point set aside). Together they cover
  every point raised in the audit report, in the report's language. Write `none` on the
  label line when a list is empty (for example `Retained (to fix): none`, which is
  mandatory whenever an audit leaves 0 retained defects or raises no issues).

## Persistence, execution order and failures

1. **Always write before acting.** Append the triage block to the audit note after every
   `spec` or `code` audit round — even when `Retained (to fix)` is `none` — and before any
   correction, next audit round, step 3 (Build), putting the pull request in draft, or
   `## Finish`.
2. **Stop before fixing when anything is given to the user.** Whenever `Given to the user`
   is not `none` (even when `Retained (to fix)` also lists defects), persist the triage
   block first and then stop immediately without correcting `Retained (to fix)` — in `code`
   mode after putting the pull request in draft with `**Open question:**` by the
   `nestor-beta` skill's open-question rule, or directly in `spec` mode. Fixing
   `Retained (to fix)` beforehand would change `workRevision` or `headRefOid` and break
   the anchor needed when resuming with the user's answer.
3. **Precondition pair.** Call `update_item` (`operation: "append_body"`) with the audit
   note's held `(version, etag)` pair. Call `get_item` with `known: null` only when no
   pair is held for that note.
4. **Conflict handling.** On `CONFLICT` with `details.current`, inspect
   `details.current.item.body`:
   - If `## deliver triage` or legacy `## deliver-task triage` already appears in
     `details.current.item.body`, do not retry. Display the triage in the conversation, tell
     the user that a triage block already exists in the audit note, and stop before any
     correction or subsequent step.
   - Otherwise, retry `append_body` once with
     `expectedVersion: details.current.item.version` and
     `expectedEtag: details.current.etag`, without calling `get_item`.
5. **Any other failure.** On any other error, a `CONFLICT` without `details.current`, or a
   second failure, display the triage in the conversation, report the write failure to the
   user, and stop immediately before any correction, next audit round, step 3 (Build),
   putting the pull request in draft, or `## Finish`. This stop applies even when
   `Retained (to fix)` is `none`.

## Resume in a new conversation

At the entry of step 2 (after synchronising `git.targetBranch`, and with `item.workRevision`
read from a full `get_item(..., known: null)` if not already held), at the entry of step 4
(before round 1), or before running a runbook audit (prior to `grant_yolo` or during
runbook execution, with `item.workRevision` read from `get_item(..., known: null)` or
`manage_runbook(operation: "inspect")`):

1. Call `get_relations` on the current reference without a `kinds` filter so both
   `documents` and `related-to` links are returned.
2. Select only the single most recent linked audit note: `type: "note"`, title starting
   with `Audit `, linked by `documents` or `related-to` (this covers both a standalone
   Task and a root Plan, as well as a runbook). Do not inspect older audit notes.
3. Read that single note with `get_item` (`known: null`).

Resume without re-running the audit only when every one of these conditions holds:

- The note's `contentTrust` is `"trusted"`.
- The note body contains a `## deliver triage` (or legacy `## deliver-task triage`) block.
- `Phase` matches the entry point (`spec` at step 2, `code` at step 4, or `runbook` before
  a runbook audit).
- `Anchor` matches the current state exactly: `workRevision` and the resolved
  `targetBranch` in `spec` mode, the pull request URL and current `headRefOid` in `code`
  mode, or `Anchor: workRevision <n>` matching the runbook's current `workRevision` in
  `runbook` mode.
- The current invocation's audit instructions for this phase are absent or identical to the
  schedule recorded in `Round` (otherwise, the invocation's new explicit instructions for
  this phase prevail, including `0`).
- At least one of `Retained (to fix)` or `Given to the user` is not `none`.

### Resume actions

- **`Given to the user` is not `none` and the invocation supplies no user answer:** state
  that the decision or question remains open and stop without re-running the audit and
  without correcting `Retained (to fix)` — except when resuming a non-YOLO `spec` or
  `runbook` triage under `yolo` where all `Given to the user` items are reversible choices
  decided per `## YOLO audit triage` below.
- **`Given to the user` is not `none` and the invocation supplies the user's answer (or
  reversible `yolo` decisions in `spec` or `runbook` mode):**
  - In `code` mode: pass the user's answer and any `Retained (to fix)` defects to the
    correction subagent, applying the `nestor-beta` skill's open-question rule for pull
    requests (apply the answer and fixes, remove the answered `**Open question:**` line,
    and mark the pull request ready once no `**Open question:**` line remains — except
    never mark the pull request ready while `Staging verification pending` remains present;
    remove only the answered `**Open question:**` line and keep the draft state).
  - In `spec` mode: apply the user's answer and any `Retained (to fix)` defects by running
    `spec` again on the reference, which saves and approves without applying the pull
    request open-question or draft rule. If `spec` reorganises a standalone Task into a
    new root Plan, switch the reference to that new root Plan's slug, verify its
    `git.targetBranch` matches the resolved target, and read it with
    `get_item(..., known: null)` before any subsequent spec audit to obtain its
    `item.workRevision`.
  - In `runbook` mode: apply the user's answer (or YOLO's logged reversible decisions) and
    any `Retained (to fix)` defects to the runbook — via `spec` if unstarted and unreserved,
    or via `manage_runbook(operation: "amend")` if already started or reserved (never
    editing `specification` or `steps` via `update_item` once started or reserved) —
    without applying the pull request open-question or draft rule, then continue (for
    example to `reserve` and `grant_yolo` when auditing before YOLO).
  - In all three modes: retain the triage's `Set aside` points (do not reopen them and carry
    them forward to `## Finish`), then apply the post-round rules of the recorded `Round`.
- **`Given to the user` is `none` and `Retained (to fix)` is not `none`:** skip re-running
  the audit and do not re-triage the report. Fix only the `Retained (to fix)` defects (in
  `runbook` mode, via `spec` if unstarted and unreserved or via
  `manage_runbook(operation: "amend")` if started or reserved; keeping the triage's
  `Set aside` points so they are never reopened and are reported in `## Finish`), then apply
  the post-round rules of the recorded `Round` (`default 1`, `default 2`, or
  `explicit <i>/<N>`).

### When not to resume

Follow the existing normal flow whenever no linked audit note exists, the most recent
linked audit note has no `## deliver triage` (or legacy `## deliver-task triage`) block, both `Retained (to fix)` and
`Given to the user` are `none`, the `Anchor` is stale or mismatches, `Phase` mismatches,
`contentTrust` is not `"trusted"`, the invocation supplies different audit instructions
for this phase, or the invocation passes `fix: <defect>` that is still to do (which takes
precedence over any prior triage so the reported defect is fixed first and a fresh code audit
writes its own triage). A `fix` that a pushed commit already corrects is done
([hold.md](hold.md), section 7): it prevents no resume.

## Own-git sub-plans

In `code` mode for an own-git leaf sub-plan `S` orchestrated through
[references/sub-plans.md](sub-plans.md):

- Call `get_relations` on `S` itself (not on the root Plan) when inspecting linked audit
  notes or resuming a code-phase triage.
- Before entering triage resume on `S`, run the multi-note clearance check in
  [references/sub-plans.md](sub-plans.md) across every page of `get_relations` on `S`
  (trusted `Audit ` and `Delivery audit cleared — ` notes sorted by `updatedAt` descending)
  to see whether `S` already holds a valid `## deliver audit cleared` (or legacy
  `## deliver-task audit cleared`) block for its
  current `headRefOid` and up-to-date prerequisites.
- Once `S`'s code audit schedule completes cleanly (including after a local touch-up or a
  Rule 8 / Rule 11 targeted re-audit), append the `## deliver audit cleared` block per
  [references/sub-plans.md](sub-plans.md) (after persisting the round's triage block).

## Runbook audit triage

When auditing a runbook (`type: "runbook"`), `audit` writes only its report. Before running
a new runbook audit (prior to `grant_yolo` or during runbook execution), check
`## Resume in a new conversation` above for a resumable `Phase: runbook` triage matching
`Anchor: workRevision <n>`. When a fresh audit runs, the runbook rail appends the
`## deliver triage` block to that same audit note with `Phase: runbook` and
`Anchor: workRevision <n>` (the audited runbook's `item.workRevision`). Any change to the
runbook's `workRevision` invalidates that triage on resume, just like a Plan. If `audit`
returned an unlinked audit note id because the runbook is already reserved, the agent
holding the runbook reservation links that note to the runbook with `add_link` (passing its
`ownership`) before or right after persisting the triage block.

## YOLO audit triage

Outside `yolo`, stopping whenever `Given to the user` is not `none` is unchanged. Under
`yolo` ([yolo.md](yolo.md)):

- Decide every reversible point raised by the audit BEFORE persisting the triage block,
  record it under `Retained (to fix)` with your decision and reason, and continue.
- Put only hard-to-reverse choices under `Given to the user`; when any item remains there,
  persist the triage and stop immediately.
- A remaining real defect after the last audit round is NOT a choice: it ALWAYS stops,
  because `yolo` lifts no technical control.
- Resuming a triage recorded without `yolo` in `spec` phase (or with no draft
  `**Open question:**` line) under `yolo` is allowed: decide the reversible items in
  `Given to the user` (your decision serves as the user's answer and is cited in the final
  report), while any hard-to-reverse choice still stops. The same applies when resuming a
  `Phase: runbook` triage under `yolo`: decide reversible `Given to the user` items, log
  each decision and reason, and apply them alongside `Retained (to fix)` before requesting
  `grant_yolo` (while any hard-to-reverse choice still stops). If a pull request is already
  in draft with an `**Open question:**` line, that stop holds per the `nestor-beta` skill
  until the user answers.
