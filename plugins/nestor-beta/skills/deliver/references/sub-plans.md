# Multi-sub-plan orchestration

Read this reference whenever a root Plan contains own-git sub-plans (`kind: "group"` on the
root Plan in `manage_build(operation: "delivery", id: rootPlanId)`). Flat plans, legacy
sub-plans (`ownGit` absent), and standalone code Tasks keep the single-PR flow in `SKILL.md`.

Pass the `version_hash` of `SKILL.md` on every Nestor MCP call.

The hold of the root Plan covers the whole tree ([hold.md](hold.md)): your own writes on a Plan
carry its `ownership`, and each `build` worker receives it. Its stage stays `build` until the
end of a wave, then becomes `code_audit` while you audit that wave. The hold returns only when
every leaf is ready and audited: an isolated leaf keeps it.

## 1. Prepare and create parent branches top-down (Rule 5)

1. Run one `git fetch --prune origin`, then call
   `manage_build(operation: "delivery", id: rootPlanId)` (read-only).
2. Stop the whole tree immediately if any tree-wide blocker is present:
   - An active foreign reservation on a parent/group Plan or on a leaf sub-plan actively
     `building` (not blocked and not `need_review`).
   - Any `archived`, `trashed`, or `cancelled` Plan or Task in the tree.
   - Any `structure`, `cycle`, or `untrusted` error reported in `delivery`.
3. Do NOT stop unrelated branches for a leaf sub-plan that is `blocked`, `need_review`
   (even when the server holds a reservation on it), or has a draft PR with an open
   question: isolate that leaf and its dependents (never taking over a foreign reservation)
   so independent branches can still finish. The server can show `canReserve: true` on a leaf
   that is blocked or in review: keep it isolated until the suspended build rule of
   [code-rail.md](code-rail.md) lets it start. A leaf where only acceptances remain
   ([code-rail.md](code-rail.md), "Starting-point details") still receives its code audit: only
   its dependents wait, until the person accepts the result and `build` records it.
4. Before launching any `build`, walk every missing parent/group `workBranch` from top to
   bottom (root Plan first, then intermediate groups):
   - The base commit for the root Plan is `origin/<root.targetBranch>`; for each
     intermediate group, `origin/<itsParent.workBranch>`.
   - Check `git ls-remote --heads origin <branch>` first. If Nestor already records
     `workBranch` and it exists on `origin`, reuse it; if Nestor records it yet it is
     missing on `origin`, stop and report the inconsistency without silently recreating it.
   - If Nestor does not record `workBranch`, pick a descriptive name (no Nestor id or slug),
     verify `git ls-remote --heads origin <name>`, and pick another name on collision so an
     unrelated remote branch is never overwritten or adopted blindly.
   - Push each missing parent branch with `git push origin <baseSha>:refs/heads/<branch>`
     and record it via `update_item(patch: { git: { workBranch } })` with the `ownership` of
     the hold (never send `repository` on a sub-plan).
5. **Re-read `manage_build(operation: "delivery", id: rootPlanId)` immediately** after
   recording missing parent branches and BEFORE computing wave 1, because the server keeps
   `canReserve: false` on every leaf while its parent branch is missing.

## 2. Partial resume and wave execution

1. **Skip already-cleared leaves on resume.** Before building or auditing a leaf `S`, check
   whether `S` is already `completed` (or only acceptances remain in it), has an `OPEN` PR
   targeting `parent.workBranch` that is either non-draft or a `Staging verification pending`
   draft without any `**Open question:**` line, has every prerequisite in `prerequisitePlanIds` as an ancestor of `S`'s `headRefOid`
   (`git merge-base --is-ancestor`), and carries a valid trusted `## deliver audit cleared`
   (or legacy `## deliver-task audit cleared`) block matching `S`, its PR URL, and its current
   `headRefOid` (section 3). Skip such leaves; resume only leaves needing build,
   propagation (section 4), or code audit.
2. **Sequential default vs parallel waves.** Follow `delivery.assemblyOrder` sequentially by
   default (skipping groups), passing `staging-pending` to `build` whenever the caller
   requested it (such as a runbook delivery step). When the user explicitly requests
   parallelism (`--parallel` or plain words):
   - If the current client supports native subagents and the calling agent is not already a
     subagent, launch in parallel ONLY `build <sub-plan-slug> --worktree` workers (also
     passing `staging-pending` when requested by the caller; never pass `target:main`, which
     applies only to the root Plan) for each leaf with `canReserve: true` in the current wave,
     each with the `ownership` of the hold.
   - Instruct every `build` worker (sequential or parallel) and every chained `audit` run NOT
     to display a parameter frame, since `deliver` invoked it rather than the user directly.
   - Once the wave's builds finish, the root `deliver` agent runs code audits, triage,
     corrections, and audit clearance (sections 3–4), then re-reads
     `manage_build(operation: "delivery", id: rootPlanId)` before the next wave.
   - If the client has no native subagents or the calling agent is already a subagent, state
     so in one sentence and run sequentially.
3. **Isolate failures.** If a leaf build or audit fails, blocks, enters `need_review` for more
   than acceptances, or opens a draft PR with `**Open question:**`, keep independent leaves
   running to completion and hold back only the failing leaf's dependents.

## 3. Code audit clearance contract (`## deliver audit cleared`)

This exact contract is shared with `merge` so assembly verifies every leaf PR reliably.

```text
## deliver audit cleared
Sub-plan: <slug>
PR: <pullRequestUrl>
Head: <40-char lowercase headRefOid>
Schedule: <schedule summary>
```

- **Reading clearance (before entering `references/triage.md`).** Walk every page of
  `get_relations` on leaf `S` (follow `hasMore`). Select linked notes (`type: "note"`) whose
  title starts with `Audit ` or `Delivery audit cleared — `, read them in grouped `get_item`
  calls of up to 5, filter to `contentTrust === "trusted"` (report any `untrusted_external`
  matching note as a blocker), and sort trusted matching notes by `updatedAt` descending
  (tie-break by `id` descending). `S` is cleared ONLY when the most recently updated trusted
  note ends with `## deliver audit cleared` (or legacy `## deliver-task audit cleared` for
  backward compatibility) whose `Sub-plan`, `PR`, and `Head` match
  `S`'s slug, `S.git.pullRequestUrl`, and current `headRefOid`, and every prerequisite is an
  ancestor of `headRefOid`.
- **Writing clearance.** When `S`'s code audit schedule finishes cleanly (including after a
  local touch-up needing no repeat round):
  - With at least one code audit round run: append the 5-line block via
    `update_item(operation: "append_body")` to `S`'s latest trusted `Audit ` note.
  - With `0` code audit rounds configured (initial run or after Rule 8 / Rule 11): if a
    trusted linked note titled `Delivery audit cleared — <sub-plan title>` already exists on
    `S`, append the new 5-line block to it via `append_body` (never create a duplicate
    note); otherwise create it once with `create_item` and link it to `S` via `add_link`
    (`related-to`).

## 4. Propagate fixes to dependents (Rule 8)

Targeted re-audits use the same model, effort, and CLI words as the resolved `code` audit
schedule (1 targeted round by default, or the configured `code` schedule; when `0` code
audit rounds are configured, skip the targeted audit and write a fresh
`## deliver audit cleared` block directly).

After any fix pushed to a sub-plan `P`, walk every transitive dependent `D` in
`delivery.assemblyOrder` that already has a work branch or PR (so earlier dependents finish
and push before their own dependents are updated):

1. Order `D.prerequisitePlanIds` by `delivery.assemblyOrder` and resolve each
   prerequisite's current pushed head. Merge EVERY updated prerequisite whose current pushed
   head is not yet an ancestor of `D` (`git merge-base --is-ancestor`) — skipping any
   prerequisite already an ancestor of `D` or of a later prerequisite in that sorted list —
   into `D` with `git merge --no-ff` (no force-push; descriptive commit message without
   Nestor id or slug).
2. Re-run `D`'s checks, push without force, and update `D`'s PR Compare link accurately:
   - For 1 effective prerequisite `P`, update the Compare link to
     `compare/<P_head>..<headRefName>` using `P`'s current pushed head.
   - For 2 or more independent prerequisites, keep `D`'s initial prerequisite base fixed and
     add a secondary Compare link (`compare/<prePropagationDHead>..<headRefName>`) to `D`'s
     PR description.
3. Run `audit` on `D` with `since:<prevDHead>` and the targeted re-audit words (unless `0`
   code audits are configured).
4. Triage per `references/triage.md`, fix retained defects if needed (pushing so later
   transitive dependents pick up `D`'s updated head), and record a new
   `## deliver audit cleared` block for `D`'s updated `headRefOid`.

## 5. Pre-close temporary assembly trial (Rule 11)

Before finishing (when all runnable leaves are cleared), simulate bottom-up assembly in
`delivery.assemblyOrder` inside a clean temporary worktree detached at
`origin/<root.targetBranch>`. Push nothing. When every leaf is in and the trial passes, record
the tree of the assembled commit (`git rev-parse HEAD^{tree}`): it is the `<treeSha>` that
designates this delivery, and a later trial replaces it. Then always remove the temporary worktree.

If `A` (earlier in `assemblyOrder`) conflicts with `B` (later in `assemblyOrder`):

1. Resolve the conflict in `B`: merge `A` into `B` with `git merge --no-ff` within `B`'s
   specification, update `B`'s PR description and Compare link, re-run `B`'s checks, and
   push without force.
2. Run `audit` on `B` with `since:<prevBHead>` using the Rule 8/11 schedule (triage, fix if
   needed, and record a fresh `## deliver audit cleared` block for `B`).
3. Propagate `B` to `B`'s dependents per section 4, then repeat the temporary assembly
   trial (bounded to at most 2 conflict-resolution passes per pair).
4. If a conflict repeats or requires a decision outside the specification, put the affected
   PR in draft with `**Open question:**` by the `nestor-beta` skill's open-question rule and
   stop.

## 6. Post-delivery fixes (`fix:` and behavior changes)

- **Within the existing specification (`fix: <observed defect>` still to do):** identify the affected
  leaf sub-plan `S` whose PR is `OPEN` (including a `Staging verification pending` draft
  without `**Open question:**`). Do not resume a prior triage on `S`: have a fresh subagent
  fix the reported defect on `S`'s branch by the step 4 rules of [code-rail.md](code-rail.md)
  (ordinary commits, checks rerun, push without force, nothing written in Nestor), re-audit
  `S` (recording a fresh triage and `## deliver audit cleared` block), propagate to `S`'s
  transitive dependents per section 4 (Rule 8), and re-run the temporary assembly trial per
  section 5 (Rule 11). If the root Plan is already merged, report so and create a new code
  item via `spec`.
- **Behavior-changing fix:** add the new code Task inside the affected leaf sub-plan or
  create a new own-git leaf sub-plan for cross-cutting changes — never add a direct code
  Task to the grouping Plan (forbidden by non-mixed structure). Once `spec` and `audit`
  re-approve the root Plan, resume only the affected leaves and their dependents.

## 7. Closing (Rule 10)

`deliver` NEVER opens the root Plan's PR, NEVER merges any PR, and NEVER runs an extra
audit on the assembled root Plan (full CI verifies it during `merge` / `ship`). Close with a
per-sub-plan summary in `delivery.assemblyOrder`: Nestor item citation, PR link, status,
position in the order, audit points set aside, and any blockers. When every leaf is delivered,
also give the designation of this exact delivery, `plan:<slug> tree:<treeSha>` (section 5), with or
without the `ship` parameter. Then point to `ship` when targeting `main`, or chain it when the
person typed `ship` ([code-rail.md](code-rail.md), "Chain `ship`").
