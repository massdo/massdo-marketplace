# Designated PR, own-git Plan, and runbook step merges

Read this reference when `merge` is invoked with an exact designation: a pull request at its commit
(`<pr> commit:<sha>`), an own-git grouping Plan (`plan:<slug> tree:<treeSha>`), or a runbook step
(`runbook:<slug> step:<stepKey>`), alone or with one of the other two or with a `<pr>`. A `<pr>`
without `commit:` and without `runbook:` is not an exact designation:
[the pull request selection](../../nestor-beta/references/pull-request-selection.md) applies instead.

## 1. Designated single pull request (`<pr> commit:<sha>`, or `<pr>` in a runbook step)

- **Strict single-PR scope:** ONLY the designated pull request is a candidate. Never merge,
  group, edit, or propose any other open pull request in the repository, even one that it needs.
- **Exact commit pin (`commit:<sha>`):** when `commit:<sha>` is given, `headRefOid` MUST
  equal `<sha>` exactly. If it differs, stop without merging and return the actual
  `headRefOid` found.
- **No branch update when `main` moved:** if the PR branch is behind `REMOTE/main`, do NOT
  update it (`gh pr update-branch` is forbidden here) because updating changes the tested
  content. Stop and report that `main` moved so the caller can update and test again, on staging
  too in a runbook.
- **Staging-pending drafts:** a draft PR whose description starts with
  `Staging verification pending` may have that line removed and be marked ready
  (`gh pr ready`) ONLY when explicitly designated with `commit:<sha>` (or `plan:<slug>
  tree:<treeSha>` below) AND no `**Open question:**` line is present. An `**Open question:**`
  line ALWAYS blocks readiness.
- **Repository rules first:** execute the repository's documented merge command, hooks, and
  checks on `REMOTE/main` without bypassing protections.
- **Return evidence:** report both the **merge commit SHA** and its **Git tree SHA**
  (`<mergeCommit>^{tree}`) so the caller can record verified code evidence.

## 2. Designated own-git grouping Plan (`plan:<slug> tree:<treeSha>`)

- **Strict single-tree scope:** ONLY this root Plan's tree is a candidate
  ([plan-assembly.md](plan-assembly.md)); every other open pull request in the repository
  stays untouched.
- **Read-only local tree proof BEFORE touching any draft or remote ref:** inside a clean
  temporary worktree detached at `REMOTE/main`, simulate bottom-up assembly of every leaf
  sub-plan PR head in `delivery.assemblyOrder` without pushing anything and without lifting
  any draft. Verify that the assembled commit's Git tree (`HEAD^{tree}`) equals `<treeSha>`
  exactly (and remove the temporary worktree afterwards). If `main` moved, any merge
  conflicts, or `HEAD^{tree} !== <treeSha>`, stop immediately without lifting any
  `Staging verification pending` draft and without pushing anything, say whether `main` moved, and
  let the caller assemble and test again, on staging too in a runbook.
- **Lift drafts, assemble, re-verify tree, and merge:** only after the read-only trial
  proves exact tree equality AND confirms no leaf PR carries an `**Open question:**` line:
  1. Remove `Staging verification pending` from each leaf PR description and mark each leaf
     PR ready (`gh pr ready`).
  2. Assemble bottom-up onto `REMOTE/main` in `delivery.assemblyOrder` per
     [plan-assembly.md](plan-assembly.md) and confirm `assembledRootHead^{tree} === <treeSha>`
     before merging.
  3. Merge the assembled root PR using the repository's documented merge command.
  4. Return the merge commit SHA and its Git tree SHA, then clean up the tree's branches
     and ephemeral `staging/<workBranch>-try-*` branches per [cleanup.md](cleanup.md).

## 3. Verified runbook step agreement (`runbook:<slug> step:<stepKey>`)

When `runbook:<slug> step:<stepKey>` is passed, call
`manage_runbook(operation: "inspect", id: <slug>)` and verify every condition:

1. Step `<stepKey>` is active (its current attempt is open).
2. The step's real `codeAction` is `"merge"`, the repository resolved from `target.itemId`
   matches `OWNER/REPO`, and when `referenceCodeTrees` applies,
   `referenceCodeTrees[resolvedDeliveryKey]` (after resolving any `replaces` chain) matches
   the tested Git tree.
3. Read the active attempt's `agreement` field:
   - **`agreement: "step"` or `agreement: "yolo"`:** the server already verified human
     agreement for this step. Do NOT ask the user again. This verified agreement also
     authorizes post-merge cleanup ([cleanup.md](cleanup.md)) of the merged branches,
     linked worktrees, and ephemeral `staging/*-try-*` branches without another question,
     even outside `yolo`.
   - **`agreement: "none"`** (such as in an isolated journal) or step not active: the server
     verified no agreement, so show the diagnostic and ask the user for agreement in the
     conversation as outside a runbook (the calling agent did not ask beforehand, so the
     user answers once with the effects in view).
4. **Risks and unannounced effects:** any effect declared in the step's `risks` (including
   `server_config`) is covered by the verified agreement. Blocking gates apply only to
   effects actually executed or automatically triggered by this merge step itself (never
   merely because the diff contains migration or payment code that runs only in a later
   step such as `deploy`). If this merge step itself produces an effect not announced by
   its `risks` (data, payment, or server configuration), stop without merging and return
   that finding to the calling agent so the runbook can be amended.

**Tasks of the step.** The agreement of a step never accepts a review: a PR that waits for an
acceptance is not merged. Return it in `leftOutPrs` with the Task title and the result to accept,
so that the calling agent asks the person. Nor does it free a reserved review: return that PR the
same way, with its question. The "yes" of the person that this agent brings back answers exactly what
you returned, and nothing wider. When you close the Tasks of a runbook, use the
`ownership` of the hold that `ship` gives only for `close`
([the delivery closure](../../nestor-beta/references/delivery-closure.md), section 4), and return
`closedTasks`, `followUpTasks` and `unconfirmedClosures` with the evidence.
