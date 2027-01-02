# Build execution, worktree, and continuation details

Read this reference when managing `--worktree` checkouts, private ownership, branch
recovery, or resuming a blocked or interrupted build.

## Ownership, preconditions, and branch recovery

- Retain `ownership: { executionId, proof }` privately for every reserved write. Never print
  the proof or place it in files committed to Git, item bodies, PRs, logs, errors, or a
  transmission. Read APIs never return it. A reservation persists without expiry.
- A foreign reservation stops the build; only an explicit owner-authorised `transfer` can
  replace its credential. Never fabricate an execution id or proof.
- After `reserve` succeeds, use `reservation.contextId` for the shared Git context,
  `selectionId` for this invocation, and `taskIds` as the server's ordered selection.
  Confirm the first id's current status with `get_item`; never guess a child or call `next`
  before completing it. Reuse held specifications, dependencies, and evidence; read any
  missing content in groups of up to five.
- Save recovered `git.workBranch` and `git.pullRequestUrl` together on the context via an
  owned `update_item` patch before editing. When neither recorded references nor a matching
  PR supply a work branch, create one descriptive branch from `origin/<targetBranch>` (such
  as `feat/csv-export`) and record `git.workBranch` via an owned `update_item` patch.
  Repository, target, planned work, membership, and dependencies stay frozen while reserved.
- Use each addressed item's own matched `(version, etag)` pair; never reuse a Task's pair
  for its context. A second refusal stops execution. Reconcile confirmed state after a lost
  response before repeating any mutation, especially `reserve` or `transfer`.

## Linked worktrees (`--worktree`)

- Never switch or edit the user's checkout: work in a linked worktree of the same
  repository.
- Read `git worktree list --porcelain` first. Reuse an existing worktree already on the work
  branch when its working tree is clean (Git refuses a second checkout of the same branch);
  a dirty worktree stops the build.
- Otherwise create a linked worktree on the work branch, or on the new descriptive branch
  from `origin/<targetBranch>`, via the client's worktree mechanism or `git worktree add` at
  a path outside the user's working tree or in a Git-ignored directory.
- Run every Git, verification, and commit command in that worktree, install the dependencies
  the repository's checks need there, and leave it in place after delivery (its branch is
  the open PR's head).
- Without `--worktree`, if `git worktree list --porcelain` shows the work branch checked out
  in another worktree, continue there rather than switching branches.

## Review requests

A criterion that only production can show is not a reason for a review: mark it `pending`, and
the merge leaves its check to a follow-up task. Never give that mark to a criterion that a test,
a local run, a preview or a staging version can show, and never say that a `pending` criterion
was verified. When it is all that remains, the Task is complete with `review: "none"`.

A requested review says what the person must do:

- **`reviewRequest.kind: "acceptance"`:** every criterion passes or is `pending`, and the person
  only has to accept the result. `text` says that result in plain words.
- **`reviewRequest.kind: "decision"`:** the person must answer a question before the work can
  end. `text` repeats that question, and the PR is in draft with the same one.

`merge` shows the result of an acceptance and asks for the agreement itself, so its PR opens
normally, without draft or `**Open question:**` line, when these three conditions hold:

1. nothing remains to build in the selection;
2. the delivery ends in `main`: the PR's target branch, or the root Plan's for an own-git leaf
   sub-plan;
3. the build does not serve a runbook step: `staging-pending` is absent.

When one of them fails, the rest of the Plan, the runbook (which needs a `completed` Task) or the
other branch waits for the answer: the PR follows the open-question rule, and `build` records the
acceptance itself, before the merge.

After either request, `release` ends the reservation at once and keeps the Task in `need_review`
with its evidence, so that no reservation waits for a person. To apply the answer, reserve the
same reference again (`SKILL.md`, section 5): `resume` for corrections or a decision that changes
the work, `complete(review: "accepted")` for an acceptance, then `release`. A review requested
by an older version still holds its reservation: continue it with the proof you kept.

## Continuation, resumption, and transfer details

- On an explicit continuation, read the selection, root context, remaining Tasks, and shared
  Git references conditionally. Preserve completed Tasks and evidence; never rebuild them or
  recreate children.
- Reconcile `contextId`, `selectionId`, and `taskIds`, then re-validate repository,
  checkout, pushed head, open PR, and prerequisite checks (with `--worktree`, locate the
  worktree via `git worktree list --porcelain` or recreate it from the pushed work branch).
- Do not call `reserve` again, except after a requested review or a takeover (`SKILL.md`,
  section 5), or insert an automatic `inspect`. Keep `need_review` suspended until explicit
  acceptance or correction authorisation. Use retained private ownership; if another execution
  must take over, require explicit `transfer` by the current owner.
- An already `building` unblocked Task continues directly without an invalid `resume` call;
  if no Task is active and work remains in a selected Plan, call `next` with the selection's
  current pair.
- Use `complete(review: "accepted")` only after a person's actual acceptance of reviewed
  work, with valid evidence; never grant acceptance yourself.
- If planned work must change, call `release` explicitly before seeking revised
  specification and approval; explicit abandonment also releases the context while keeping
  completed work and restoring unfinished Tasks to `ready_to_build`.

## Target branch and open PR resolution

- **Remote target resolution:** after `git fetch --prune origin`, run
  `git for-each-ref --format='%(refname:strip=3)' refs/remotes/origin`, excluding symbolic
  `HEAD`. Without a requested target, show available branches and ask for `target:<branch>`.
  For a missing name, propose only a case-insensitive exact or unique one-edit match and
  stop there until it is confirmed; otherwise request an available target. An empty remote
  list ends preparation. Never silently substitute a branch.
- **Shared context and open PR matching:** an attached direct build reuses its nearest
  own-git context and does not create an independent PR. Read open PR footers with
  `gh pr list --state open --limit 1000 --json number,url,headRefName,baseRefName,body` and
  compare the actual contributing family with recorded references, reading each footer above
  any trailing agent attribution block as the `nestor-beta` skill defines it. Conflicting
  references, several matching PRs, or a different base stop the build. Never infer
  ownership from a branch name. When exactly one PR matches, check its head and URL against
  any recorded references, then adopt its `headRefName` and `url` as the shared work branch
  and PR, including when those Git fields are missing in Nestor; persist missing fields only
  after reservation succeeds. When saving an unset `git.targetBranch` with `update_item`,
  use the resulting pair when the context is also the selection, otherwise retain each
  object's own pair. A recorded different target requires explicit resolution.
