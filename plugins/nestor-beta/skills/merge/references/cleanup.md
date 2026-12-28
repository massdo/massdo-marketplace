# Post-merge worktree and branch cleanup

Read this reference when proposing a merge and after confirming that a merge into `main` has
completed.

## When cleanup runs

- **Timing.** Run cleanup ONLY after confirming `state === "MERGED"` into `main` and running
  `git fetch REMOTE` so `REMOTE/main` reflects the merge commit.
- **Standalone or grouped PRs.** Clean up merged branches and linked worktrees after the merge
  into `main` is confirmed and fetched.
- **Assembled plan trees (including resumed already-assembled root PRs).** Defer ALL cleanup
  for the root Plan, intermediate group Plans, and every leaf sub-plan until AFTER the root
  Plan PR is confirmed `MERGED` into `main` and `REMOTE/main` is fetched. Never clean up
  sub-plan branches or worktrees right after parent assembly while the root PR is still open.
- **Consent.** Announce the planned cleanup in the proposed action. Replying `"yes"`,
  running in `yolo`, or running under a server-verified active runbook step agreement
  (`agreement: "step"` or `agreement: "yolo"` on `codeAction: "merge"`, even outside `yolo`)
  authorizes this cleanup (including ephemeral `staging/*-try-*` branches); report every
  worktree or branch kept and why.

## Safe deletion order and guards

Inspect `git worktree list --porcelain` and open PRs (`gh api --paginate "repos/OWNER/REPO/pulls?state=open&per_page=100"`)
before deleting anything. Apply these three steps strictly in order:

1. **Linked worktrees (never the main checkout).**
   - Identify the main checkout (the first entry of `git worktree list --porcelain`) and NEVER
     remove or switch it.
   - For any **linked** worktree checked out on a merged branch, check that its working tree
     is clean (`git -C <path> status --porcelain=v1` is empty) and that it has zero unpushed
     commits (`git -C <path> log --oneline HEAD --not --remotes` is empty).
   - Remove eligible linked worktrees with `git worktree remove <path>` (never `--force`).
     Keep any dirty or unpushed worktree and report why.

2. **Local branches.**
   - Delete a local branch ONLY when ALL of these hold:
     - It is not checked out in any remaining worktree (including the main checkout).
     - It is an ancestor of `REMOTE/main` (`git merge-base --is-ancestor <localBranch> REMOTE/main`).
     - It has no unpushed commits (`git log --oneline <localBranch> --not --remotes` is empty).
     - No open PR targets it as `base.ref`.
   - Create a clean temporary worktree detached at `REMOTE/main`. From inside it, if the local
     branch has a configured upstream, unset it with
     `git branch --unset-upstream <localBranch>`, then delete the branch with
     `git branch -d <localBranch>` (NEVER `git branch -D`). Remove the temporary worktree
     afterwards.
   - Keep any local branch failing a guard and report the exact reason.

3. **Remote branches.**
   - Delete a remote branch ONLY when ALL of these hold:
     - Its PR head does NOT belong to a fork (`headRepository` equals `OWNER/REPO`).
     - It is NOT the repository's default branch.
     - No open PR targets it as `base.ref`.
     - `git ls-remote REMOTE refs/heads/<branch>` still matches the exact merged `headRefOid`
       (never delete a remote branch that received new commits after the merge).
   - Delete with `git push REMOTE --delete <branch>`. If GitHub already deleted the branch
     automatically, treat that as already clean rather than an error.
   - Keep any remote branch failing a guard and report the exact reason.

4. **Ephemeral staging assembly branches (`staging/<workBranch>-try-*`).**
   - Because ephemeral staging assembly branches are NOT ancestors of `REMOTE/main`, delete
     a remote `staging/<workBranch>-try-*` branch ONLY AFTER confirming the root Plan PR is
     `MERGED` into `main` and fetched, when ALL of these hold:
     - No open PR uses it as `base.ref` or `head.ref`.
     - `git ls-remote REMOTE refs/heads/<branch>` still matches the expected staging head
       SHA (never delete a staging branch that moved unexpectedly).
   - Delete with `git push REMOTE --delete <branch>` (treating an already-deleted remote ref
     as clean), and keep any branch failing a guard while reporting why.
