# Audit a Nestor Plan, Task, or Runbook

The audit of a Plan, Task, or runbook reads the item, pins the commits from its Git context
when applicable, writes the part of the brief proper to the item and, once the report comes
back, logs it in a Nestor note linked to the item (never writing a triage block, which
belongs to whoever requested the audit).

## Read the item

Only a Plan, Task (code or ordinary), or runbook (`type: "runbook"`) can be audited: refuse
a note or a transmission. An archived or trashed item cannot receive a link: stop before
launching the audit.

For a Plan, or a code Task attached to one, read the whole subtree of its root Plan, with
every member's complete content.

For a runbook, read it with BOTH `get_item` AND
`manage_runbook(operation: "inspect", id: <id>)` (never only `get_item`, which omits full
attempt history, `journal`, `yoloUncoveredStepKeys`, `referenceCodeTrees`, `waitingSteps`,
and `next`, and never only `manage_runbook(operation: "inspect")`, which omits
`specification`, `body`, `archivedAt`, and `trashedAt`). `get_item` returns `specification`
(`objective`, `completionCriteria`, `limits`, `humanNeeds`), `body`, `archivedAt`,
`trashedAt`, and `steps`; `manage_runbook(operation: "inspect")` returns runtime `status`,
`needsHuman`, `journal`, `reservation`, `yolo`, `yoloUncoveredStepKeys`, `agreements`,
`blockage`, `referenceCodeTrees`, `waitingSteps`, `steps` with full `attempts` and `wait`
history, and `next`. Also read every `target.itemId` of its `delivery` steps via grouped
`get_item` calls (up to five per call) and `get_tree` when a target is a Plan (own-git
sub-plans included) to resolve target repositories and include those targets as context in
the brief.

The effective Git context comes from the nearest own-git Plan (`ownGit: true`) walking up
`parentPlanId` to the root Plan (the root Plan for a flat Plan or a legacy sub-plan with
`ownGit` absent), otherwise the autonomous code Task's. An ordinary Task or a runbook has no
`git` field of its own.

## Check the repository

For a Plan or Task: work from the root of the workspace's Git repository. Its `origin`, in
HTTPS form without `.git`, must equal the effective Git context's `repository`; otherwise
stop and say to run the audit again from a checkout of that repository. Without an effective
repository, audit the workspace's repository; without a Git repository, stop.

For a runbook, resolve repositories from its `delivery` steps' targets:

- **Zero `delivery` steps (such as a trip):** audit the runbook **without a Git repository**
  (pass no-repository mode to [cli.md](cli.md) or [subagent.md](subagent.md)).
- **One target repository:** verify the current checkout matches that repository, run
  `git fetch --prune origin`, and pin the SHA of `origin/<targetBranch>`, as for a Plan.
- **Multiple target repositories:** verify the current checkout if it matches one of the
  targeted repositories (fetching and pinning its SHA), and explicitly state in the brief
  which other targeted repositories cannot be verified locally — never claim to have read
  them and never fail silently.

When a Git repository applies, run `git fetch --prune origin`, then never switch branches,
stash or modify the working tree.

## Choose the mode

The calling agent chooses the mode from the effective Git context and resolves every commit
it gives the auditor to a full SHA.

- With `git.pullRequestUrl`, read
  `gh pr view <url> --json state,baseRefName,headRefOid,mergeCommit`. Unless it was closed
  without a merge, fetch its head with `git fetch origin pull/<number>/head`, the number
  being the last segment of its URL, which also reaches the branch of a fork or a deleted
  branch. Check that `git rev-parse FETCH_HEAD` is `headRefOid`; otherwise read the pull
  request again.
  - OPEN: base is `git merge-base origin/<baseRefName> <headRefOid>`, head is `headRefOid`.
  - MERGED: base is `git merge-base <mergeCommit>^1 <headRefOid>`, head is `headRefOid`,
    whether the pull request was merged with a merge commit, squashed or rebased.
  - CLOSED without a merge: nothing is delivered.
  - If the pull request cannot be read, stop and say so.
- Otherwise, when `git.workBranch` exists on `origin`: base is the merge base of
  `origin/<targetBranch>`, or of `origin`'s default branch, and `origin/<workBranch>`; head
  is `origin/<workBranch>`.

When a delivery is found and `base !== head`, the audit runs in code mode on the changes
`git diff <base> <head>`. Otherwise — including any empty parent branch (`base === head`) —
it runs in spec mode against the SHA of `origin/<targetBranch>`, or of `origin`'s default
branch as `git ls-remote --symref origin HEAD` names it. Never run a code audit on an empty
diff.

To choose the mode, a `need_review` Task whose `completionEvidence.reviewRequest.kind` is
`acceptance` counts as `completed`: its work is delivered, and the user only has to accept it.

- **Own-git leaf sub-plan (`ownGit: true`, `kind: "leaf"`):** runs in code mode ONLY when
  all of its active code Tasks are `completed` AND its own PR or branch has commits ahead of
  its base (`base !== head`). Otherwise it stays in spec mode.
- **Flat or legacy root Plan with an open PR:** stays in spec mode as long as it still has
  active unfinished code Tasks (even when its open PR already has commits ahead of its base),
  just like an own-git leaf sub-plan. It runs in code mode only when all of its active code
  Tasks are `completed` AND its PR or branch has commits ahead of its base (`base !== head`).
- **Grouping Plan (`kind: "group"`):** stays in spec mode when it has no PR of its own or
  when its parent branch has no commits ahead of its base (`base === head`).
- **Legacy sub-plan (`ownGit` absent) or attached code Task:** shares its context Plan's
  pull request and work branch with its siblings, so they do not prove its own delivery. It
  counts as delivered only once its own work is: a Task whose `completionEvidence` records a
  commit and a pull request, or a legacy sub-plan with at least one such code Task. Until
  then, it runs in spec mode.

For an own-git sub-plan in code mode, call
`manage_build(operation: "delivery", id: rootPlanId)` to read `prerequisitePlanIds` and
resolve each prerequisite's merged head or merge commit SHA.

When `since:<sha>` is supplied in code mode, resolve `<sinceSha>` to its full commit SHA
(confirming it is an ancestor of `<head>`). Pass `<sinceSha>` and `<head>` to the brief so
the auditor runs an incremental delta audit on `<sinceSha>..<head>` instead of a full diff
review.

## Write the item's part of the brief

The brief holds:

- The audited item: its type, slug, title and status.
- Its stored content as is: body, specification, dependencies with their justifications and
  completionEvidence; for a Plan, the same for each member.
- For a code Task attached to a Plan, or a sub-plan, the root Plan and each of its other
  members with the same content, given as context only.

In code mode, the reference that the diff is checked against is the audited item's
specification.

In spec mode, the brief asks the auditor to check against the pinned SHA that the cited
files and symbols exist, that the steps are feasible and their verifications conclusive,
that the completion criteria are observable, that no decision is left to whoever builds the
work, that the dependencies are justified, and which risks the architecture carries.

For a runbook, include both the `get_item` record (`specification` — `objective`,
`completionCriteria`, `limits`, `humanNeeds` — `body`, and `steps`) and the full
`manage_runbook inspect` runtime state (`status`, `needsHuman`, `journal`, `reservation`,
`yolo`, `yoloUncoveredStepKeys`, `agreements`, `blockage`, `referenceCodeTrees`,
`waitingSteps`, `steps` with `attempts` and `wait` history, and `next`), plus referenced
`delivery` targets as context. Ask the auditor to check:

- **Before execution:**
  - Missing steps and step order matching the repository's documented merge, release, and
    deployment procedures.
  - Verifiable checks stating what is observed, where, and the expected result.
  - Accurate `effect` and `risks` classification: a purchase labeled `reversible`, a
    database migration without `data_loss`, or a service that migrates its database on
    startup without `data_loss` are critical defects.
  - The stop at the pull request: the server uses this classification to stop `deliver` there. A
    step without delivered code that changes the production configuration (a variable, a provider
    setting, DNS) without `binding` and `server_config`, and a staging step with `server_config`,
    are defects. In a runbook with a `delivery` step, `inspect` shows the result: a step that changes
    production with `afterPullRequest: false`, and a staging step with `true`, are defects too.
  - Real protection before every risky step: a backup that is never restored onto a copy, or
    taken on a different database than the step modifies, is a critical defect.
  - Automatic effects: a merge or release that auto-deploys to production or immediately
    publishes a package carries those effects, and the code tested before it equals what
    ships.
  - Accurate `codeAction` (`merge`, `release`, or `deploy`) on every `agent` or `human` step
    acting on delivered code, and absent from every `verification` step (declaring a deploy
    as `merge` or `release` would verify the repository instead of the served environment).
  - Environment tests (`verification`): depend on (`requires`) their deployment step (which
    carries `usesCodeOf`) and verify the version actually served.
  - Time-billed resources: `ceiling` states the truth (a monthly price presented as a
    ceiling is a critical defect; a resource without a real total-cost ceiling remains a
    `human` step even in YOLO).
  - Step kind accuracy: flag any `human` step an agent could execute with its own access and
    any `agent` step demanding a production secret or impossible human gesture.
  - Cleanup (`cleanup`) for every temporary resource, complete `humanNeeds` grouped upfront,
    and a numeric budget whenever the runbook spends money.
  - Step approval page clarity (`milestone`, `destructive`, `humanSummary`): `milestone` groups
    related steps into clear, consistent parts; `destructive` accurately reflects whether each
    step permanently deletes or destroys data, copies, or resources or causes an irreversible
    loss (`true` when destructive, `false` otherwise, without ever weakening `risks` or server
    safeguards); and every step that may ask for human approval carries a clear, plain-language
    `humanSummary` (`input`, `steps`, `output`, and optional `approveLabel`) written for the
    person deciding rather than raw agent instructions.
- **During or after execution** (from `manage_runbook(operation: "inspect")`): also verify
  recorded evidence — every cited reference exists, the tested Git tree equals the merged
  and deployed Git tree (including for an own-git grouping Plan whose staging assembly tree
  on `staging/<workBranch>-try-*` must equal the root tree merged by `merge`, even when
  commits differ), and every declared check was actually performed.
- **Proposed weakening amendment audit:** when asked to audit a proposed weakening amendment
  of a running runbook, stay strictly read-only and include verbatim in the brief the exact
  `runbookId` (full 22-character id, never a slug), `workRevision`, `changesFingerprint`,
  and `changes` returned by `weakening_audit_required`, alongside the runbook's current
  `get_item` record and `manage_runbook(operation: "inspect")` state. Ask the auditor to
  judge whether the proposed weakening introduces an uncontrolled risk or an unmitigated
  defect, and to decide `favorable` or `unfavorable`.

For a code Task attached to a Plan, or a sub-plan, the brief also gives the auditor this
rule: judge only the audited item. The root Plan and its other members are context: in code
mode, their changes in the diff are neither issues nor outside the scope. For an own-git
sub-plan with merged prerequisites (`prerequisitePlanIds`), include the PR diff, the
prerequisite head and merge SHAs, and the rule to judge only the sub-plan's own work while
ignoring prerequisite code (recommending `git log --first-parent <prBase>..<head>` when
propagation merges are interleaved).

When `since:<sha>` is provided in code mode, replace the full-diff review instruction with
an incremental instruction: examine ONLY the changes added in `<sinceSha>..<head>` outside
merged prerequisite commits (merge integration, conflict resolution, and adaptation
commits), checking regressions, bugs, missing tests, or deviations introduced by that delta,
without reporting earlier criteria already satisfied before `<sinceSha>` or prerequisite
code.

## Log the report

Once the mode file returns the report, log it in a note in the audited item's project and
link that note to the item (`documents` for a Task, `related-to` for a Plan or runbook).
`audit` writes ONLY the audit report note and NEVER writes a triage block (triage belongs to
whoever requested the audit). For a reserved runbook, `add_link` is refused without the
reservation proof, which `audit` does NOT hold and NEVER asks for: create the note, attempt
`add_link`, and if refused, return the note id to the calling agent (if the calling agent
holds the reservation, it adds the link; otherwise the final report states that the link is
missing and gives the note). Title it `Audit <model> <effort> — <item title>`, with the model
and the effort that actually ran; omit each one that is unknown (for example when `--model`
was omitted on a CLI default and the CLI did not report which model ran, keep the CLI and
chosen effort in the header and omit the unknown model from both title and header, down to
`Audit — <item title>` when neither is known). Its body starts with one header line, an empty
line, then the report as is. The header line gives the local date and time, the client that
ran the subagent or the CLI command, the model and the effort that actually ran when known,
the mode, the item's slug, the repository, the audited SHAs and, in code mode, the pull
request URL when there is one. When a rule 4 fallback occurred, include the one-sentence
fallback explanation (what was requested, what ran instead and why) in the note right under
the header line before the report.

For a **proposed weakening amendment audit**, the `Audit ...` note keeps the standard report
(`ENJEUX / EXEMPLE / SOLUTIONS` or `ISSUES / EXAMPLE / SOLUTIONS`) and MUST end at the very
bottom of the note — with NO text and NO heading after it — with one single
`## weakening audit` block outside any fenced code block, using strict `Key: value` lines
without bullets and without unknown or duplicated keys:

- `Runbook`: exact full 22-character `runbookId` (never a slug)
- `WorkRevision`: positive integer matching the audited runbook revision
- `ChangesFingerprint`: exact 64 lowercase hexadecimal characters matching `changesFingerprint`
- `Verdict`: `favorable` or `unfavorable`
- `Summary`: single non-empty line, at most 1000 Unicode code points
- `Auditor`: optional single non-empty line, at most 200 Unicode code points, written by the
  `audit` skill itself when saving the note from the effective run identity (client, model,
  and effort when known; omitted when unknown)

## Report

At the end, give the report as is to whoever asked for the audit, the user or an agent, then
one sentence that cites the note and the audited item (plus the one-sentence rule 4 fallback
explanation when a fallback occurred).
