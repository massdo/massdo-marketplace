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

## Continuation, resumption, and transfer details

- On an explicit continuation, read the selection, root context, remaining Tasks, and shared
  Git references conditionally. Preserve completed Tasks and evidence; never rebuild them or
  recreate children.
- Reconcile `contextId`, `selectionId`, and `taskIds`, then re-validate repository,
  checkout, pushed head, open PR, and prerequisite checks (with `--worktree`, locate the
  worktree via `git worktree list --porcelain` or recreate it from the pushed work branch).
- Do not call `reserve` again, except after a takeover (`SKILL.md`, section 5), or insert an
  automatic `inspect`. Keep `need_review` suspended until explicit acceptance or correction
  authorisation. Use retained private ownership; if another execution must take over, require
  explicit `transfer` by the current owner.
- An already `building` unblocked Task continues directly without an invalid `resume` call;
  if no Task is active and work remains in a selected Plan, call `next` with the selection's
  current pair.
- Use `complete(review: "accepted")` only after a person's actual acceptance of reviewed
  work, with valid evidence; never grant acceptance yourself.
- If planned work must change, call `release` explicitly before seeking revised
  specification and approval; explicit abandonment also releases the context while keeping
  completed work and restoring unfinished Tasks to `ready_to_build`.
