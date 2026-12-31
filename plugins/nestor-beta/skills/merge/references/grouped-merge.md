# Grouped merge

One grouped PR brings several ready PRs into `main`, so that the CI runs once. Traceability rests on
one rule: **merge commits only, inside the group branch and at the final merge**. The original
commits then reach `main` unchanged, each original PR keeps its page, GitHub marks it as merged by
itself, and one PR can be reverted alone. A squash or a rebase breaks all of that.

## Who goes in

The candidates are the chosen PRs and the ones they need
([the pull request selection](../../nestor-beta/references/pull-request-selection.md)).

Every candidate that is ready or "ready once …", whatever its risk, after all the checks of
section 2: GitHub marks the originals as merged even when their own protections are not met, so
nothing else catches a missing review or a wrong footer. Its own CI, when only waiting, to launch or
to run again after a branch update, is replaced by the grouped PR's; a failed one still blocks it.
Order: dependencies first, then the oldest PR. When ready standalone PRs coexist with a ready
own-git plan tree (`references/plan-assembly.md`), test the plan assembly together with the group
before proposing or pushing; on `"one by one"`, still assemble each plan tree into its root PR
first (never merge a leaf sub-plan directly into `main`), then merge the root PR and standalone
PRs one by one.

A stacked PR never joins the group that holds its base. It follows alone, once its base is on `main`
(section 3 of the selection).

Do not group, say why in one sentence and merge one by one when the repository refuses merge
commits, its merge command squashes or rebases, `main` has a merge queue, or its instructions forbid
it. When `main` requires reviews, the grouped PR waits for its own; with `yolo`, which waits for
nobody, merge one by one instead, since the originals already carry their reviews.

Recognize an existing grouped PR opened earlier by checking three signals together: its branch
prefix (`merge/group-…` or legacy `ship/group-…`), the `#N` original PR references listed in its
description, and Git ancestry (`git merge-base --is-ancestor <headRefOid> <grouped head>`). Such a
grouped PR is never a candidate for a new group: propose to merge it if every original head is still
in it and its CI did not fail, else to replace it. When it holds a PR that is not a candidate, section
6 of the selection applies instead: never merge it.

## Try it, then propose

1. Fetch each head with `git fetch REMOTE pull/N/head` and check that it is the verified
   `headRefOid`. In a clean temporary worktree, detached at the baseline, run for each
   `git merge --no-ff -m "Merge pull request #N" <headRefOid>`. Push nothing, keep the hooks enabled,
   and remove the worktree.
2. A PR that conflicts leaves the group (`git merge --abort`), and its State names the PR it
   conflicts with. It is then not ready, and section 4 of the selection says what happens to the
   others. Fewer than two PRs left: no group.
3. Except with `yolo`, open with the workflow header (`MERGE WORKFLOW` alone, or `ship`'s
   `## Header` when `called by ship`) and the lines of section 7 of the selection, then propose,
   naming every PR in order:

```text
## ▶ PROPOSED ACTION

**Merge [#12](https://github.com/OWNER/REPO/pull/12) — CSV export of the journal — and [#16](https://github.com/OWNER/REPO/pull/16) — installation guide in three steps — into main together, through one grouped PR that keeps a merge commit for each, so that the local tests run once**

Shall I do it? Reply "yes", "one by one" or "details".
```

- **"yes"** covers the group branch, the grouped PR, its CI, its merge, the reviews shown, the
  deletion of that branch, and post-merge cleanup of eligible merged branches and linked worktrees
  (`references/cleanup.md`), for those PRs at those heads.
- **"one by one"** is the agreement to merge the same list in the same order, one PR after the other,
  with the same reviews, the branch updates and the CI each one needs, even if not announced, by the
  documented method or else with a merge commit. When this publishes more than the group does, the `⚠` line says so.
- **A plain refusal** brings back the one-by-one proposal, which waits for its own agreement, unless
  the user wants nothing merged.

## Build and merge

1. Read every original again: base, head, title, footer, reviews and conditions still hold.
2. Fetch and read the baseline again as in section 1. In a clean temporary worktree, create
   `merge/group-<YYYYMMDD-HHMM>`, or the name the repository's convention requires, from that SHA of
   `REMOTE/main`, never from the local `main`. Then merge each verified head in order:

   ```bash
   git merge --no-ff -F <message-file> <headRefOid>
   ```

   The message is `Merge pull request #N: <its title>` and nothing else, written with your file tool
   since a title can hold shell code. Add no other commit.
3. Push the branch and open one PR to `main` with `gh pr create`, following the repository's
   template. Its title says what the group delivers, under the title rule of section 2. Its
   description lists each original as `#N` with one sentence, keeps the issue-closing keywords of the
   originals, and ends with one `nestor tasks:` footer holding every slug of their footers once.
   Never put a closing keyword before a PR number: it would close that PR instead of letting GitHub
   mark it as merged.
4. Verify the grouped PR as in section 2, then follow steps 1 to 6 of "The merges" on it alone, with
   a merge commit. Just before merging, read each original again as in step 1 — still open, not a draft,
   same head, reviews, title and footer still good — with the `closures` of its cited Tasks, and check
   that `git merge-base --is-ancestor <headRefOid> <grouped head>` succeeds: an original that changed,
   or whose Task can no longer be closed, stops the group.
5. Read each original with `gh pr view N --repo OWNER/REPO --json state,mergedAt`, a few times:
   GitHub needs some seconds. Each `state` must be `MERGED`. Report one that stays open with its
   cause, and never close it by hand. Then close each Task once, with the address of its own original
   ([the delivery closure](../../nestor-beta/references/delivery-closure.md), section 4).
6. Remove the temporary worktree, then delete the group branch, local and remote; one that GitHub
   already deleted is not a failure. Once the merge into `main` is confirmed and fetched, clean up
   eligible merged original branches and linked worktrees (and any assembled plan tree) per
   `references/cleanup.md`.

## When it fails

With `yolo`, `yolo.md` decides instead of this section. Otherwise nothing has reached `main`: leave
the grouped PR open so that its failure can be read, and the originals untouched. From the failure
and the diffs, name the PR that most likely causes it, then propose a new group without it, on a new
branch and a new PR, or the merge of the one PR left when only one remains: the same action announces
that the failed grouped PR will be closed and its branch deleted. Never fall back to one-by-one
merges, and never fix an original's code or a conflict without a separate authorization.
