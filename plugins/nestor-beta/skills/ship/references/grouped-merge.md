# Grouped merge

One grouped PR brings several ready PRs into `main`, so that the CI runs once. Traceability rests on
one rule: **merge commits only, inside the group branch and at the final merge**. The original
commits then reach `main` unchanged, each original PR keeps its page, GitHub marks it as merged by
itself, and one PR can be reverted alone. A squash or a rebase breaks all of that.

## Who goes in

Every candidate that is ready or "ready once …", whatever its risk, after all the checks of
section 2: GitHub marks the originals as merged even when their own protections are not met, so
nothing else catches a missing review or a wrong footer. Its own CI, when only waiting, to launch or
to run again after a branch update, is replaced by the grouped PR's; a failed one still blocks it.
Order: dependencies first, then the oldest PR.

Do not group, say why in one sentence and merge one by one when the repository refuses merge
commits, its merge command squashes or rebases, `main` has a merge queue, or its instructions forbid
it. When `main` requires reviews, the grouped PR waits for its own.

A grouped PR that ship already opened (`ship/group-…` branch) is never a candidate for a new group:
propose to merge it if every original head is still in it, else to replace it.

## Try it, then propose

1. Fetch each head with `git fetch REMOTE pull/N/head` and check that it is the verified
   `headRefOid`. In a clean temporary worktree, detached at the baseline, play the merges of
   step 2 below. Push nothing, keep the hooks enabled, and remove the worktree.
2. A PR that conflicts leaves the group (`git merge --abort`), and its State names the PR it
   conflicts with. Fewer than two PRs left: no group.
3. Propose, naming every PR in order:

```text
## ▶ PROPOSED ACTION

**Merge [#12](https://github.com/OWNER/REPO/pull/12) — CSV export of the journal — and [#16](https://github.com/OWNER/REPO/pull/16) — installation guide in three steps — into main together, through one grouped PR that keeps a merge commit for each, so that the local tests run once**

Shall I do it? Reply "yes", "one by one" or "details".
```

- **"yes"** covers the group branch, the grouped PR, its CI, its merge and the deletion of that
  branch, for those PRs at those heads.
- **"one by one"** is the agreement to merge the same list in the same order, one PR after the other,
  with the branch updates and the CI each one needs, as the repository documents or else with a
  merge commit. When this publishes more than the group does, the ⚠ line says so.
- **A plain refusal** brings back the one-by-one proposal, which waits for its own agreement.

## Build and merge

1. Read every original again: base, head, title, footer, reviews and conditions still hold.
2. In a clean temporary worktree, create `ship/group-<YYYYMMDD-HHMM>` from the current `main`, or the
   name the repository's convention requires, and merge each verified head in order:

   ```bash
   git merge --no-ff -m "Merge pull request #N: <its title>" <headRefOid>
   ```

   Add no other commit.
3. Push the branch and open one PR to `main` with `gh pr create`, following the repository's
   template and the title rule. Its description lists each original as `#N` with one sentence, keeps
   the issue-closing keywords of the originals, and ends with one `nestor tasks:` footer holding
   every slug of their footers once. Never put a closing keyword before a PR number: it would close
   that PR instead of letting GitHub mark it as merged.
4. Verify the grouped PR as in section 2, then follow steps 1 to 6 of "The merges" on it alone, with
   a merge commit. Just before merging, read each original's head again and check that
   `git merge-base --is-ancestor <headRefOid> <grouped head>` succeeds: a head that moved stops the
   group.
5. Read each original with `gh pr view N --repo OWNER/REPO --json state,mergedAt`, a few times:
   GitHub needs some seconds. Each `state` must be `MERGED`. Report one that stays open with its
   cause, and never close it by hand.
6. Delete the group branch if GitHub has not, and the temporary worktree; never the originals'
   branches.

## When it fails

Nothing has reached `main`. Leave the grouped PR open so that its failure can be read, and the
originals untouched. From the failure and the diffs, name the PR that most likely causes it, then
propose a new group without it, on a new branch and a new PR: the same action announces that the
failed grouped PR will be closed and its branch deleted. Never fall back to one-by-one merges, and
never fix an original's code or a conflict without a separate authorization.
