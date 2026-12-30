# Own-Git Sub-Plan Builds

Read this guide whenever the requested Plan has `ownGit: true`, whenever a root Plan
contains own-git sub-plans (`kind: "group"` in `manage_build(operation: "delivery")`), or
whenever an attached code Task belongs to an own-git sub-plan.

Flat plans, autonomous code Tasks, and legacy sub-plans (`ownGit` absent) keep the
standard single-PR flow in `SKILL.md` unchanged.

## 1. Detect own-git structure and respect group boundaries

1. Follow `parentPlanId` up to the root Plan and call
   `manage_build(operation: "delivery", id: rootPlanId)` (read-only, no version or ETag).
   Read `hasOwnGit`, `kind`, `assemblyOrder`, `plans[]`, `prerequisitePlanIds`, `canReserve`,
   and `reservation` from the response.
2. Never toggle `hasOwnGit` (`git: {}` vs `git: null`) during a build; `spec` owns that
   structure.
3. Refuse a grouping Plan (`kind: "group"` in `delivery`, or a server refusal naming
   `subPlanIds`): `build` constructs one leaf sub-plan at a time. Point the caller to
   `deliver` to orchestrate the group's sub-plans and stop without reserving.
4. For an own-git leaf sub-plan `S` (or a code Task attached to `S`), `S` is the shared
   Git and reservation context (`reservation.contextId` = `S.id`), not the root Plan.
   Each own-git leaf sub-plan gets its own branch and its own pull request targeting its
   parent Plan's branch.

## 2. Resolve target branches and create missing parent branches

1. `target:<branch>` and `prod` apply only to the root Plan. On an own-git sub-plan `S`,
   leave `S.git.targetBranch` unset (`null`): its effective target is `parent.workBranch`.
2. When `build <S>` runs standalone and every ancestor Plan up to the root already records
   its `workBranch`, do not ask for `target:<branch>`.
3. If `root.git.workBranch` is missing and `root.git.targetBranch` is also absent, resolve
   the root target first using `target:<branch>` or `prod` if provided, otherwise list
   remote branches and ask for `target:<branch>` per section 2.2 of `SKILL.md` (never
   assume `main`). Record that target on the root Plan only via `update_item`.
4. When `build` runs alone and one or more ancestor branches are missing (in orchestrated
   runs, `deliver` creates them beforehand):
   - First check in `delivery` that no descendant Plan has an active reservation; active
     descendant reservations freeze ancestor Git fields, so stop if one exists.
   - Walk ancestors top-down from the root Plan to `S`'s direct parent:
     - The base commit for the root Plan is `origin/<root.targetBranch>`; the base commit
       for each intermediate group is `origin/<itsParent.workBranch>`.
     - If `ancestor.git.workBranch` is already recorded in Nestor, check
       `git ls-remote --heads origin <branch>`. Reuse it when present on `origin`; if
       missing on `origin`, stop and report the inconsistency instead of recreating it
       silently.
     - If `ancestor.git.workBranch` is absent in Nestor, pick a descriptive branch name
       (no Nestor id or slug), verify `git ls-remote --heads origin <name>`, and pick a
       different name on collision so an unrelated remote branch is never overwritten or
       adopted blindly.
     - Push each missing parent branch from top to bottom BEFORE calling `reserve` using
       `git push origin <baseSha>:refs/heads/<branch>`, then save it on that ancestor with
       `update_item(patch: { git: { workBranch } })` (never send `repository` on a
       sub-plan). On an ancestor held by `deliver`, this write carries the hold proof that
       `deliver` gave, as `ownership`.

## 3. Bring prerequisite sub-plan code before editing

Nothing is merged into parent branches before `ship`, so `origin/<parent.workBranch>`
stays at its base commit while sibling and dependent sub-plans are built.

1. **Order and deduplicate prerequisites.** Sort `S`'s `prerequisitePlanIds` from
   `delivery` by their index in `delivery.assemblyOrder`. Resolve each prerequisite `P`'s
   current pushed open PR head (`headRefOid`) from GitHub and `origin`. Skip any
   prerequisite whose `headRefOid` is already an ancestor of a later prerequisite in that
   sorted list (`git merge-base --is-ancestor <earlierHead> <laterHead>`) to avoid
   redundant merge commits.
2. **Pre-reserve read-only checks.** Before calling `reserve`, inspect every required
   prerequisite result read-only on each prerequisite's current open PR `headRefOid` (not
   on the empty parent branch). When Git supports it, test clean mergeability read-only
   with `git merge-tree --write-tree` from `origin/<parent.workBranch>` across the
   retained prerequisite heads before acquiring the reservation.
3. **Post-reserve branch setup and merges.** After `reserve` succeeds (and `S` has no
   existing work branch to resume):
   - Create `S`'s local branch from `origin/<parent.workBranch>` (in a linked worktree
     when `--worktree` is active).
   - Merge each retained prerequisite head in sorted order with `git merge --no-ff` and a
     descriptive commit message containing no Nestor id or slug.
   - Verify the declared file anchors and prerequisite results in the actual checkout.
   - Record `S.git.workBranch` on `S` via an owned `update_item` patch ONLY AFTER every
     prerequisite merge succeeds, so no ghost branch is saved if a merge fails.
4. **Conflict handling before editing.** If a prerequisite merge conflicts after `reserve`
   and before any task edit: run `git merge --abort`, remove the unpushed local branch
   (and any newly created worktree for it), release the reservation with
   `manage_build(operation: "release")` on `S` (do not call `block`), and stop while
   naming both conflicting sub-plans and the conflicting file paths.

## 4. Self-audit, PR description, and footer

1. **Self-audit range.** In section 3 of `SKILL.md`, isolate `S`'s own commits with
   `git log <prereqBaseSha>..HEAD` (or `git log --first-parent <prereqBaseSha>..HEAD` when
   follow-up propagation merges exist) so you review `S`'s changes without re-auditing
   merged prerequisite commits.
2. **Pull request base and Compare links.** Open `S`'s pull request against
   `parent.workBranch` (`--base <parent.workBranch>`). When `staging-pending` was passed,
   open `S`'s PR in draft (`gh pr create --draft`) with `Staging verification pending` at
   the top of its description and keep that line and draft state across fixes. When
   prerequisites were merged into `S`'s branch, list their PR references (`#N`) in the description without closing
   keywords, and add a 2-dot GitHub Compare link isolating `S`'s own work:
   - With 1 effective prerequisite `P`:
     `https://github.com/<owner>/<repo>/compare/<P_head>..<headRefName>`
   - With 2 or more independent prerequisites:
     `https://github.com/<owner>/<repo>/compare/<initialLastPrereqMergeSha>..<headRefName>`
     Keep this initial base fixed across later propagation merges; after a propagation
     merge, add a secondary link `compare/<prePropagationSHead>..<headRefName>`.
3. **Footer scope.** End `S`'s PR description with `nestor tasks:` listing ONLY `S` and
   its own contributing tasks — never a parent Plan and never a prerequisite sub-plan.
4. **Never merge pull requests.** Bringing prerequisite branches into `S`'s work branch by
   merge commit is not merging a pull request. `build` never merges any PR; assembly and
   merging happen later through `merge` / `ship`.
