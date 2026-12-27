---
name: build
description: Build one approved Nestor code Task or an approved Plan subtree into a shared open pull request, using the server's build reservation and progression decisions. Use when the user or an agent asks to build an item given by its id or slug; an agent invokes it on its own with the same arguments and ends with the delivery as the result. Do not use for code that no approved Nestor item specifies. Stop after verified delivery; never merge, wait for CI or deployment, publish a release, or tag.
argument-hint: "<plan-or-task-id-or-slug> [prod] [target:<branch>] [--worktree]"
---

# Nestor Build

Execute the saved specification yourself, one code Task at a time. One explicit Plan
invocation authorises its server-selected subtree in this session; a Task invocation
selects only that Task. Never reinvoke a skill or create an agent or branch per child.
The server owns approval, selection, ordering, reservation and status transitions.

## Identify the plugin version

Pass `{ "version_hash": "2fa084743f5bd1368" }` on every Nestor MCP call.

## Arguments

Accept `<id-or-slug> [prod] [target:<branch>] [--worktree]` only from a direct invocation
or an explicit request for this process. A task mentioned in conversation is insufficient.

An agent can also invoke the skill on its own, with the same arguments, when a build is
asked of it: by its user in plain words, by its instructions, or by the agent that started
it, as for a subagent. It then follows these steps itself. Its questions, such as the target
branch, go to whoever asked: the user, or the agent that asked, which answers from what it
holds or asks its own user.

Read the arguments after the skill name; an invocation without them takes them from the
request that asked for the build. With no item reference there either, reply exactly and
stop without searching:

> id or task slug is needed to build ! :)

The first argument identifies a Plan or code Task. The literal `prod` defaults the target
to `main`; a non-empty `target:<branch>` overrides it (for own-git sub-plans, these apply
only to the root Plan; see [sub-plan builds](references/sub-plan-build.md)). Preserve everything after the first
colon, including `/`. An empty `target:` leaves the target unspecified. The literal
`--worktree` moves the work into a linked Git worktree, as section 2 describes; without it,
the build works in the current checkout. Reject unknown arguments and a repeated `target:`
or `--worktree`, naming the invalid input. Without a resolved target (when required), ask
for `target:<branch>` during preparation and stop there until the answer comes back.

## 1. Read and prepare before Git

Read the reference with `get_item(ref, scope: { mode: "global" }, known, version_hash)`
following the `get_item` contract. Group known refs by up to five.

Read the server's published contracts. Require `manage_build` operations `inspect`,
`delivery`, `reserve`, `next`, `block`, `resume`, `complete`, `release` and `transfer`, plus the code-work
fields of `get_item` and `update_item`. If unavailable, stop before Git or writes; never
fall back to status patches. Read [the MCP call examples](references/mcp-examples.md) when
preparing calls; the current catalogue takes precedence. Read
[sub-plan builds](references/sub-plan-build.md) whenever the Plan has `ownGit: true`, a
root Plan groups own-git sub-plans, or an attached Task belongs to an own-git sub-plan.

Keep the selection id distinct from the shared context id and the active Task id. For a
Plan, read its mixed tree with `get_tree` and the complete member objects. Follow any
truncated or hidden subtree until the read is complete. For an attached Task, follow
`planId` and `parentPlanId` to the root Plan to read its effective Git context (from the
nearest own-git Plan up to the root; legacy sub-plans without `ownGit` inherit the root
Plan). Refuse grouping plans (`kind: "group"` in `delivery`), ordinary Tasks and other
item types; do not convert, approve, or rewrite a specification to force a build.

For an explicit continuation of an existing owned reservation, reconcile its state through
section 5 first. Do not attempt a fresh reservation or restart already completed work.
An existing foreign reservation stops preparation; reads cannot recover its private proof.

Prepare a new build from these reads, then call `reserve` directly in section 2. It owns
eligibility, selection and dependency order; do not calculate a competing selection or use
`inspect` as a prerequisite. Keep `inspect` for an explicitly requested read-only diagnosis
or readiness check, including Spec; it is not an automatic response to a build refusal.

If the full read shows the requested Task completed, or a Plan subtree with at least one
code Task and all its code Tasks completed, use the closing rule below and stop before
reserve or Git, except to apply the answer to an open question as section 5 describes.
Release a retained owned reservation explicitly through section 5 if present. If any
Task in the requested work is `need_review`, suspend the build; only explicit review
acceptance or correction work may continue through section 5. These observations do not
replace the server's eligibility decision for unfinished work.

Read the unfinished Tasks' full `specification`, declared dependency objects and completion
evidence, reusing held content and grouped conditional reads. Read required prerequisites
outside the requested subtree for their results, not to add them to the build. Refuse open
decisions, steps without executable verification and required actions the agent cannot
perform. Resolve the effective repository from the root Plan, or from the autonomous Task.
For an incomplete plan, stop using the closing rule below; never repair it here.

## 2. Validate Git, then reserve

Read `CLAUDE.md`, `AGENTS.md` and `CONTRIBUTING.md` where present. Their workflow and hooks
apply. Branch names, commit subjects and PR titles describe changes without Nestor ids or
slugs. Commit subjects, PR titles and PR descriptions are in the language these files set
for commits or pull requests, explicitly or through a rule on all written texts; the
language they are written in does not count. Without such a rule, they are in English.

1. Check the checkout's `origin` URL, in HTTPS form without `.git`, against the effective
   repository. Confirm a clean working tree; never stash or discard user changes. With
   `--worktree`, the clean tree is the linked worktree's, chosen below; the user's checkout
   may stay dirty and on any branch.
2. Run `git fetch --prune origin`, then
   `git for-each-ref --format='%(refname:strip=3)' refs/remotes/origin`, excluding symbolic
   `HEAD`. For own-git sub-plans, resolve targets per
   [sub-plan builds](references/sub-plan-build.md) (section 2). Otherwise resolve the
   requested target exactly. Without one, show available branches and ask for
   `target:<branch>`. For a missing name, propose only a case-insensitive exact or unique
   one-edit match and stop there until it is confirmed; otherwise request an available
   target. An empty remote list ends preparation. Never silently substitute a branch.
3. Read the nearest own-git Plan's shared `git.targetBranch`, `git.workBranch` and
   `git.pullRequestUrl` (root Plan for flat plans and legacy sub-plans, or the autonomous
   Task's Git fields). For an own-git leaf sub-plan, follow
   [sub-plan builds](references/sub-plan-build.md) for parent branches, prerequisite merges
   and target resolution (`parent.workBranch`). An attached direct build reuses its nearest
   own-git context; it does not create an independent PR. Read open PR footers with
   `gh pr list --state open --limit 1000 --json number,url,headRefName,baseRefName,body` and
   compare the actual contributing family with those references, reading each footer above
   any trailing agent attribution block as the `nestor-beta` skill defines it. Conflicting
   references, several matching PRs or a different base stop the build. Never infer
   ownership from a branch name. When exactly one PR matches, check its head and URL
   against any recorded references, then adopt its `headRefName` and `url` as the shared
   work branch and PR, including when those Git fields are missing in Nestor. Use these
   resolved references in step 4; persist missing fields only after reservation succeeds.
   If the target is unset, save the validated `git.targetBranch` with `update_item` on the
   context, using its held pair. Use the resulting pair when the context is also the
   selection; otherwise retain each object's own pair. Continue directly to reserve without
   an inspect call. A recorded different target requires explicit resolution.
4. Resolve the intended checkout to the shared work branch when present, otherwise
   `origin/<targetBranch>`. Before switching, inspect that ref read-only with Git. Check
   applicable cited files and symbols, allowing harmless line-number drift. For each external
   prerequisite, read its completion evidence and verify the required result in this ref,
   using its recorded commit where applicable. A completed status or open PR alone is
   insufficient. If a required result is absent, stop; never merge or cherry-pick it
   automatically (for own-git sub-plans, verify and merge prerequisites per
   [sub-plan builds](references/sub-plan-build.md), section 3). After reservation and
   checkout, confirm the files, symbols and relevant
   checks again in the actual working tree before editing. Anchors or results that an
   earlier internal Task must produce are checked when the dependent Task becomes active.
5. With no existing reservation, call `manage_build(operation: "reserve", id: selectionId)`
   with that item's latest held pair. It acquires the root context and starts the first
   eligible Task in `building`. A refusal ends preparation: retain its code, message,
   `details.id` and `details.dependencyId` when supplied for recovery, and use the closing
   rule below without an automatic inspect.
   Never skip a refused child, reorder work or patch status to bypass the core. Only after
   success may you create or switch a work branch, add a worktree or edit code.

Retain ownership immediately on success. Use `reservation.contextId` for the shared Git
context, `selectionId` for this invocation and `taskIds` as the server's ordered selection.
Confirm the first id's current status with `get_item`; do not guess a child or call next
before completing it. Reuse the held specifications, dependencies and evidence for those
ids; read any missing content in groups of up to five. Reserve does not return the Tasks'
content or an `externalDependencies` list: use their declared dependencies and the complete
membership already read to find the required external results. Verify section 2.4 in the
resolved ref and actual checkout before editing. If the active Task is in review, suspend
for review or authorised corrections. If a persistent obstacle is discovered after reserve,
block the active building Task through section 5, retaining ownership and a resume condition;
never leave an acquired reservation without an explicit interruption, review or blockage
state. Changes to planned work require release and revised approval, not edits while reserved.

Retain returned `ownership: { executionId, proof }` privately for every reserved write.
Never print the proof or put it in files committed to Git, item bodies, PRs, logs, errors
or a transmission. Read APIs never return it. A reservation persists without expiry.
For an interrupted owned reservation, follow section 5 instead of calling reserve again.
A foreign reservation stops the build; only an explicit owner-authorised transfer can
replace its credential. Never fabricate an execution id or proof.

Reuse the shared work branch and PR resolved in step 2.3, whether recorded or found through
the footer. After reservation, save recovered `git.workBranch` and `git.pullRequestUrl`
together on the context through an owned `update_item` patch before editing. Create one descriptive branch from `origin/<targetBranch>`, such as `feat/csv-export`, for
the shared context Plan only when neither recorded references nor a matching PR supply a
work branch, and record `git.workBranch` on that context through an owned `update_item`
patch (for own-git sub-plans, follow [sub-plan builds](references/sub-plan-build.md),
section 3: branch from `origin/<parent.workBranch>` and record `git.workBranch` only after
prerequisite merges succeed). A reserved Git
patch may update workBranch and pullRequestUrl; repository, target, planned work, membership and
dependencies stay frozen. Revalidate the checkout and anchors before the first edit.

With `--worktree`, never switch or edit the user's checkout: work in a linked worktree of
the same repository. Read `git worktree list --porcelain` first. A worktree already on the
work branch is reused when its tree is clean, since Git refuses a second checkout of that
branch; a dirty one stops the build. Otherwise create one on the work branch, or on the new
descriptive branch from `origin/<targetBranch>`, through the client's own worktree
mechanism when it offers one, else with `git worktree add` at a path outside the user's
working tree or in a directory Git ignores. Run every Git, verification and commit command
in that worktree, install the dependencies the repository's checks need there, and leave
it in place after delivery: its branch is the open PR's head. Without `--worktree`, a work
branch that `git worktree list --porcelain` shows checked out in another worktree is
continued there rather than switched to, for the same Git reason.

For every MCP mutation, use the matched pair belonging to the addressed item and follow
the tool's optimistic-precondition contract; never reuse a Task's pair for its context.
A second refusal stops execution. Never bypass an approval or ownership failure. A lost
response has unknown outcome: reconcile confirmed state before repeating any mutation,
especially reserve or transfer.

## 3. Implement and audit the active Task

Reread the active Task's full held specification before editing. Load installed
`karpathy-guidelines` when available. Follow its sections in order and change only what
the specification requires. Never edit French prose with string-rewriting shell tools;
use file editing tools. For each Task started by next, repeat section 2.4's ref and checkout
checks for its anchors and prerequisite results before editing.

Implement one Task at a time on the common branch. Run each section's verification before
committing that section, using the repository's convention. Keep one descriptive commit
per section and retain the command and real output for completionEvidence and the PR. Diagnose and fix ordinary correctable
failures without inventing a successful result. Run the Task's atomic checks and all
required repository checks before recording completion.

Audit the actual diffs yourself: run `git log origin/<targetBranch>..HEAD` (or
`git log <prereqBaseSha>..HEAD` for own-git sub-plans per
[sub-plan builds](references/sub-plan-build.md), section 4), then `git show`
for every commit. Check scope, unrelated files and weakened tests against the installed
Karpathy checklist. Rerun every declared verification from the specification and check
each `doneWhen` criterion against observations. Commit audit fixes separately, one concern
per commit. If the specification itself is wrong, stop using the closing rule below without redesigning.

## 4. Deliver, complete, then advance

For the active Task, before completion:

1. Push the common branch without force or history rewriting. Open or update its common PR
   with `gh`, explicitly using `targetBranch` as base when creating it. Keep hooks enabled.
   Adjust the title and description, in that language, to the complete current scope.
   If an open question remains, open the PR in draft or convert it, with the question on top,
   by the `nestor-beta` skill's open-question rule; otherwise open it normally.
2. End its description with one visible last line, the last you write:

   ```
   nestor tasks: brown_turtle, gray_xerinae, copper_manatee
   ```

   Use exact returned slugs, once each, comma-space separated. Keep existing contributors
   and add the Tasks and Plans the changes actually contribute to (for an own-git sub-plan
   PR, only that sub-plan and its tasks; never a parent or prerequisite); dependencies
   alone do not belong. Keep all Nestor references in this footer. A
   trailing agent attribution block that the environment adds under it is tolerated.
3. Read back `gh pr view --json url,state,isDraft,title,body,baseRefName,headRefName,headRefOid`.
   Verify OPEN, target base, common head branch, descriptive title in that language and footer.
   Verify that the PR is in draft exactly when an open question remains; leave a PR drafted
   for another reason as it is. If it cannot be drafted, follow that rule's failure case.
   Check the full local commit SHA against the pushed remote head and PR head. Correct
   metadata and reread when needed. A trailing agent attribution block under the footer is
   not a metadata defect: never rewrite the description only to remove it. A failed push,
   missing PR or wrong reference stops completion. Record the verified
   `git.pullRequestUrl` on the context with ownership.
4. Call `manage_build(operation: "complete", id: activeTaskId)` with that Task's held pair,
   ownership and `completionEvidence`: an observed result for every exact `doneWhen`
   criterion and every exact step verification command, the full pushed commit SHA, and
   the verified open PR. Use `review: "none"` only when every criterion passes. When work
   stands but human review is required, first put the PR in draft with its question by the
   same rule, then record `review: "requested"`; the returned
   `need_review` suspends the whole cascade. Never claim unexecuted checks passed or
   manufacture evidence. A failing required check cannot complete the Task.

Only after confirmed completion may a Plan build call `manage_build(operation: "next",
id: selectionId)` with ownership and that item's current pair. It rechecks the selection
and starts the next authorised Task. Its returned `item.id` identifies that Task; read its
full content and repeat sections 3–4, without invoking a skill again. A direct Task build
ends with its single Task, even when siblings remain.

Any refusal, blockage or `need_review` stops the loop. Never try other children. The root
Plan's completion is derived from all actionable Tasks, including those outside a directly
built Task or selected sub-plan; never patch the root completed yourself.

When the selected work is confirmed complete, call `manage_build(operation: "release")`
explicitly on the context with its current pair and ownership. The last completion alone
does not release it. Use the closing rule below, then stop. Never merge, wait for CI or
deployment, publish a release, or create a tag.
Local results and an open PR are delivery evidence, not production proof.

## 5. Block, interrupt and resume

For a persistent obstacle on an active building Task, call `manage_build(operation:
"block", id: activeTaskId)` with ownership, its held pair, and non-empty
`blockage: { reason, resumeCondition }`. Use the closing rule below and stop. It retains
the reservation and suspends every remaining Task. Ordinary correctable errors need no
persistent blockage. An interruption also retains the reservation; do not silently release.
If a blockage or stop awaits a user decision and the common PR is already open, first put it
in draft with the question by the `nestor-beta` skill's open-question rule. Without an open
PR, never create one to ask the question.

On an explicit continuation, read the selection, root context, remaining Tasks and shared
Git references with conditional reads. Keep completed Tasks and their evidence; never
rebuild them or recreate children. If the selected work is already completed, release its
retained reservation with the current context pair and ownership, then stop before Git.
One exception: when its open PR carries an open question and the user's answer is given,
apply that answer by the `nestor-beta` skill's open-question rule, without rebuilding the
Task or reserving again, then stop.
For unfinished work, reconcile the held reservation's `contextId`, `selectionId` and ordered
`taskIds` with those reads. Validate the repository, current checkout, pushed head and open PR against
the shared Git references again, including section 2.4's prerequisite checks. With
`--worktree`, find the worktree on the work branch through `git worktree list --porcelain`
first, and recreate it from the pushed work branch when none remains. Do not call
reserve again or insert an automatic inspect into a continuation. Review still requires a
person's explicit acceptance or correction authorisation; otherwise keep the build suspended.
Use the retained private ownership. If another execution must take over, require explicit
transfer by the current owner via `manage_build(operation: "transfer")`; it returns a new
credential and revokes the old one immediately. Missing proof is not authority to recover
it through reads, reserve again, or remove the reservation.

After observing that a stored resumeCondition is resolved, call `manage_build(operation:
"resume", id: activeTaskId, conditionResolved: true)` with ownership and its current pair.
For review corrections without blockage, resume may use false. Continue the interrupted
Task only after acceptance. An already building unblocked Task can continue with its owned
reservation without an invalid resume call; if no Task is active and work remains in a
selected Plan, use next with the selection's current pair. Use `complete(review: "accepted")`
only after a person's actual acceptance of the reviewed work, with valid evidence; never
grant that acceptance yourself to skip review. Once the answer is applied or the review
accepted, remove the question and mark the PR ready by the same open-question rule.

If planned work must change, release explicitly before seeking revised specification and
approval; do not edit frozen work. An explicit abandonment may also release the context:
the server retains completed work and restores eligible unfinished Tasks to ready_to_build.

## User messages

Keep the final message to one or two sentences: explain what the delivered work changes
for the user, cite the contributing work using Nestor's item citation rule, give the PR
link, then the next choice if one exists, such as reviewing and merging the PR. When the PR
is in draft for an open question, cite that question instead of proposing the merge. This
closing replaces Nestor's per-mutation report and goes to whoever asked for the build, the
user or an agent, as its result.

Apply the same rule to intermediate messages, already finished selections, refusals,
incomplete plans, incorrect specifications, reviews, blockages and continuations: explain
the effect on the user's goal, the affected item or PR and the action or decision needed.
Do not hide a real problem or present undelivered work as delivered. Keep raw MCP
diagnostics and recovery details in the held state and Nestor records; keep verification
commands, real outputs and completion evidence in completionEvidence and the PR.

Do not narrate reservation, release, transfer, approval, revocation, inspection, Nestor
statuses, item counts, versions/ETags, ownership, proofs, commits or SHAs, branches,
successful checks, CI not awaited or the local checkout. The one exception is `--worktree`:
name the worktree path once in the closing message, since the code is not in the user's
checkout. Execution and evidence rules above remain unchanged.
