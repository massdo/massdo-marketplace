# Sub-plan tree assembly

Read this reference whenever inventory finds an open PR whose base is not `main` or an open
PR targeting `main` whose footer names a grouping Plan.

[The pull request selection](../../nestor-beta/references/pull-request-selection.md) decides which
trees this run handles: every tree with `all`, else only a tree that holds a chosen PR. All the
PRs of that tree are then needed. `list` shows every tree.

## 1. Discover plan trees targeting `main`

During section 1, read `nestor tasks:` footers inside the Nestor project named after `REPO`
(`get_project` once, then `get_item` in groups of up to 5) for two sets of open PRs:

1. Open PRs whose `base.ref` is not `main`: follow `parentPlanId` upward to the root Plan `R`.
2. Open PRs targeting `main` whose footer resolves to an already-assembled grouping Plan `R`
   with `headRefName === R.git.workBranch`.

For every distinct root Plan `R` whose target branch is `main`, call
`manage_build(operation: "delivery", id: R.id)` once (read-only). A root Plan targeting a
branch other than `main` stays out of selection.

## 2. Already-assembled root PR (resuming after post-assembly red CI)

When `R` already has an open PR targeting `main` with `headRefName === R.git.workBranch`
(for example, after fixing red CI directly on the root PR):

- Bypass the requirement that leaf sub-plan PRs remain `OPEN`.
- Verify instead that:
  1. No child PR of `R` is still `OPEN`.
  2. Every leaf sub-plan PR in `R` is `MERGED`.
  3. Every leaf sub-plan's merged `headRefOid` is an ancestor of the root PR's current head
     (`git merge-base --is-ancestor <leafHead> <rootHead>`).
  4. The root PR footer lists `R`, every descendant sub-plan, and their contributing tasks,
     each slug once, and the root PR itself passes section 2 checks.
- Treat this root PR as the candidate for `main`, and include the entire tree of `R` (root,
  intermediate groups, and all leaf sub-plans) in post-merge cleanup (`references/cleanup.md`)
  once the root PR merges into `main`.

## 3. Readiness checks for an unassembled plan tree

When leaf sub-plan PRs are still open, a plan tree is ready ONLY when every condition below
passes. If any condition fails on even one sub-plan, block the **entire** tree (even in
`yolo`) and state exactly what is missing. The tree then counts as one PR that is not ready, and
section 4 of the selection says what happens to the other PRs.

1. **Server delivery state.** `delivery.readyToAssemble === true` and the root target is
   `main`. Otherwise list every item in `delivery.missing`. One exception: an `incomplete` entry
   whose open Tasks are all `awaiting_acceptance` does not block, and when no other entry
   remains, the tree is ready once the person accepts these reviews in the proposal
   ([the delivery closure](../../nestor-beta/references/delivery-closure.md), section 3). In
   `yolo` and in a runbook step, it blocks. The same rule applies to the `reserved` entry of such a
   leaf: the proposal also asks the person to free it.
2. **Leaf PR health.** Every leaf sub-plan has an `OPEN` PR with `isDraft: false`,
   `baseRefName` equal to its effective parent branch (`parent.workBranch`), conforming title
   and footer (citing only that sub-plan and its tasks, never a parent or prerequisite), no
   blocking review (`CHANGES_REQUESTED` or `REVIEW_REQUIRED`), no failing check, no unpushed
   local commits, no fork head in `yolo`, and no auto-deploy blocking gate in `yolo`.
3. **Code audit clearance (`deliver` contract).** For every leaf sub-plan `S`:
   - Walk every page of `get_relations` on `S` (follow `hasMore`).
   - Keep linked notes (`type: "note"`) whose title starts with `Audit ` or
     `Delivery audit cleared — `.
   - Read those notes via grouped `get_item` calls of up to 5.
   - Keep only notes with `contentTrust === "trusted"`. If any matching note has
     `contentTrust === "untrusted_external"`, block the tree and report the untrusted note.
   - Sort trusted matching notes by `updatedAt` descending (tie-break by `id` descending).
   - Require the most recently updated trusted note to end with this exact 5-line block
     (also accepting legacy `## deliver-task audit cleared` as the heading for backward
     compatibility):

     ```text
     ## deliver audit cleared
     Sub-plan: <slug>
     PR: <url>
     Head: <40-char lowercase headRefOid>
     Schedule: <summary>
     ```

     Verify that `Sub-plan` equals `S`'s slug, `PR` equals `S.git.pullRequestUrl`, and `Head`
     equals `S`'s current `headRefOid`.
   - Distinguish "no audit note found" from an `Audit …` note covering `headRefOid` that
     lacks the clearance block: both block the tree and point back to `deliver`.
4. **Prerequisites up to date.** For every `P` in `S`'s `prerequisitePlanIds`, confirm
   `git merge-base --is-ancestor <P.headRefOid> <S.headRefOid>`. In `list` mode (no
   `git fetch`), query the GitHub Compare API (`repos/OWNER/REPO/compare/<P_head>...<S_head>`)
   or mark the ancestry unknown if objects are absent locally.
5. **Local pre-push assembly trial.** Before proposing and before any `git push`, simulate
   the full bottom-up assembly in a clean temporary worktree starting from `REMOTE/main` for
   `R` (pushing nothing, removing the worktree afterwards). If any merge conflicts with
   `main` or with a sibling, block the tree before any push so no child PR flips to `MERGED`.

## 4. Bottom-up assembly and merging into `main`

After agreement (or in `yolo`), assemble `R` inside a clean temporary worktree following
`delivery.assemblyOrder` from bottom to top. Right before the first push, read the `closures` of
every Task of the tree again: a new review, question or obstacle stops the assembly.

1. Start each intermediate group branch from its own existing remote branch
   (`REMOTE/<group.workBranch>`), pushing fast-forward only (never force-push). Start ONLY
   the root Plan branch `R.workBranch` from `REMOTE/main`, verifying first that
   `REMOTE/<R.workBranch>` is an ancestor of `REMOTE/main` so the push stays fast-forward
   only (never force-push).
2. Merge each child in `childOrder` using `git merge --no-ff -F <message-file> <childHead>`
   where the message is `Merge pull request #N: <title>` with no closing keyword.
3. Push each assembled parent branch and open its PR targeting its parent branch (for an
   intermediate group) or `main` (for the root Plan `R`), with a footer listing that Plan,
   every descendant sub-plan, and all of their contributing tasks, each slug once.
4. Poll `gh pr view` on every child PR until GitHub marks its `state` as `MERGED`. Report any
   child PR that remains `OPEN` without ever closing it by hand. **Run no Rule 12 cleanup at
   this stage**: keep all branches and worktrees until the root PR merges into `main`.
5. Once the root Plan PR targeting `main` is opened:
   - If it is the sole ready candidate targeting `main`, if `"one by one"` was chosen, or if
     grouping is disallowed (`references/grouped-merge.md`), merge ONLY the root Plan PR
     directly into `main` via section 4 of `merge/SKILL.md` (with full CI and the
     repository's merge command).
   - If ready standalone PRs targeting `main` coexist and grouping applies, do not merge the
     root Plan PR directly into `main`: include the assembled root PR in the grouped PR
     (`references/grouped-merge.md`) so CI runs once, and verify the root Plan PR becomes
     `MERGED` after the grouped PR merges.
   - If CI fails after assembly, leave the root PR open (following
     `references/grouped-merge.md` or `references/yolo.md` for any failed grouped PR) and
     tell the user that the fix goes directly on the root PR (child PRs are already
     `MERGED`; do not reopen them).
6. Once the root PR is confirmed `MERGED` in `main` and fetched, and not before, close each Task
   of the tree with the address of its leaf PR
   ([the delivery closure](../../nestor-beta/references/delivery-closure.md), section 4), then
   clean up the whole tree per `references/cleanup.md`.

## 5. Coexistence with standalone ready PRs

- When ready standalone PRs and a ready plan tree target `main` at the same time, test the
  plan assembly together with the grouped PR in the pre-push trial before proposing or pushing.
- When grouping applies, assemble each ready plan tree into its root PR targeting `main`
  first, then include the assembled root PR alongside the ready standalone PRs in the
  grouped PR (`references/grouped-merge.md`) so CI runs once (merging only the grouped PR
  into `main`).
- If the user replies `"one by one"` (or grouping is disallowed), still assemble each plan
  tree into its root PR first (never merge a leaf sub-plan PR directly into `main`), then
  merge the root PR and standalone PRs one by one in order via section 4 of `merge/SKILL.md`.
