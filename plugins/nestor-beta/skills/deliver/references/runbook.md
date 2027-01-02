# Runbook rail

Read this reference when delivering a runbook (`type: "runbook"`) or an ordinary Task
linked to a non-closed runbook. Pass `{ "version_hash": "262c14f897a427839" }` on every
Nestor MCP call. Never keep state outside Nestor, except the proofs of the hold and of the
reservation: a fresh session resumes with the slug and the person's « reprends » / "take over".

This is the only text on how to execute a runbook. `deliver` leads it up to the audited pull
request, then `ship` leads it to its end.

The hold ([hold.md](hold.md)) covers the runbook and the targets of its `delivery` steps:

- `reserve` and `takeover` of the runbook, and every write on a target or on the original
  Task, carry the `ownership` of the hold. After `reserve`, every write on the runbook itself
  carries the `ownership` that it returned.
- A `deliver` launched for the target of a `delivery` step receives the `ownership` of the hold.
- A code item created during the runbook, after a defect, joins the hold at its creation.
- Every wait keeps the hold. It returns after `finish` or `cancel`, and when `deliver` stops at the
  pull request.

## The pull request boundary

`deliver` never merges, releases or deploys to production, with or without `yolo`. The work after
the audited pull request belongs to `ship`. The person launches `ship`, or asks for it with the
`ship` parameter of `deliver`.

The server says where the pull request is. Read its fields, and never work the answer out from
`codeAction`, `effect`, `risks` or a title:

- `pullRequestBoundary` in `inspect`: `ahead`, `reached` or `none`;
- `afterPullRequest` on each step of `inspect` and of `next.actions`.

**Without the `ship` parameter**, `yolo` or not, never call `start`, `resume` or `wait` on a step
with `afterPullRequest: true`, and never ask for its agreement. Never call `grant_yolo` with
`reach: "production"` either. An agreement up to production that the runbook already carries does
not replace the word `ship` of the person: stop at the pull request all the same.

| `pullRequestBoundary` | What `deliver` does without `ship` |
| --- | --- |
| `ahead` | Run every action of `next` whose step has `afterPullRequest: false`, except a `cleanup` (below). Skip the others. When only skipped actions are left, read `inspect` again: follow section 5 if one of your steps waits, and explain the blockage if one cannot advance. |
| `reached` | Stop at the pull request, as below. |
| `none` | No step comes after a pull request. Go on to `finish`, as sections 1 to 7 say. |

**Cleanups wait.** While a step after the pull request remains, open no `cleanup` step, even when
`next` offers it: `ship` needs the staging environment again if `main` moves before the merge. Do a
cleanup earlier only in four cases:

- a paid resource is late: its `cleanupWithinDays` have passed since the `startedAt` of the attempt
  that created it;
- a step that you must do now requires that cleanup;
- the person asks for it;
- the person cancels the runbook.

Before `ship` opens the cleanup of a late paid resource while a merge remains, it makes the check that
precedes `start` on a `merge` step (section 8). When this check asks for a new staging test, `ship`
does that test on the environment that still exists, then the cleanup.

**Environment already gone.** A new staging test can be needed after the cleanup of its environment.
The server then refuses `start` on the creation step, because that step is `done`. Whoever leads the
runbook recreates the environment before the redeployment:

1. Call `amend` with a new step for the creation, for its `cleanup`, and for each other `done` step
   that prepared the environment. Each new step has its own `key`, `replaces` the old one and keeps
   the rest: same `action`, checks, risks, `maxAmount` and `createsResource`.
2. Create the environment, redeploy, and re-test.

The server says which agreement it needs. The budget of the runbook still holds, and the second
creation counts in it. On `budget_exceeded`, only an `amend` that the person agrees to raises the
limit, even in `yolo`.

**Stop at the pull request:**

1. Leave each pull request as it is. A draft keeps `Staging verification pending`: only `merge`
   removes that line, on an explicit designation.
2. Call `manage_runbook(operation: "release")` with the `ownership` of the reservation. The server
   then shows the runbook as waiting for the person.
3. Return the hold ([hold.md](hold.md), section 6).
4. In the final message, give the pull request links and the tests that passed. Name each resource
   that stays, what it costs and its deadline (`startedAt` of the attempt that created it plus
   `cleanupWithinDays`). End with the command to launch: `/nestor-beta:ship <slug>`, or
   `/nestor-beta:ship yolo <slug>` when `yolo` is active, by this launch or by an agreement in force
   on the runbook.

**A runbook that is already `reached` at launch**, without `ship`: take no hold and no reservation,
open nothing, and give the message of point 4. Two things change this: a cleanup in one of the four
cases above, and a `fix: <defect>` still to do, which first reopens the `delivery` step (section 4).

## 1. Upfront meeting and YOLO order

Before the first costly step, gather everything requiring the user in one single exchange:
known business questions, accesses, vault to open, and variables to provide.

In `yolo` mode ([yolo.md](yolo.md)), follow this strict order:
1. Resolve upfront questions and access needs.
2. Before running a new `audit` (prior to `grant_yolo` or during runbook execution), check
   the most recent linked audit note for a resumable `Phase: runbook` triage matching the
   runbook's current `workRevision` (`Anchor: workRevision <n>`) per [triage.md](triage.md),
   applying YOLO's reversible-choice triage rule ([yolo.md](yolo.md)) to any reversible
   `Given to the user` items when resuming in `yolo`. Only when no resumable triage matches,
   run `audit` on the runbook with a fresh independent agent and append the `Phase: runbook`
   triage to the audit note per [triage.md](triage.md) (if `audit` returned an unlinked note
   id because the runbook is reserved, link it with `add_link` using `ownership`).
3. Apply any specification fixes needed.
4. Call `manage_runbook(operation: "reserve")` with the `ownership` of the hold.
5. Call `manage_runbook(operation: "grant_yolo")` so the server verifies one-time upfront
   agreement on the dashboard (never click or approve the agreement page yourself). Its `reach`
   follows this launch:
   - `deliver yolo`: `reach: "pull_request"`. The agreement stops at the pull request;
   - `deliver yolo … ship`: `reach: "production"`. This single agreement, given before the first
     step, goes up to `finish`. When the runbook already has a YOLO that stops at the pull request,
     the same call widens it after a new agreement.

   Do not call it when `yolo.reach` in `inspect` already goes that far. A refusal stops the rest:
   ask again (`askAgain: true`) only when the person requests it.
6. Run the preflight step checking accesses, browser, and tools, then proceed alone.

## 2. Execution loop, takeover, and isolated journals

Call `manage_runbook(operation: "inspect")`, call `reserve` if unreserved, then follow the
`next` block returned by every `manage_runbook` response without handing back control while
`next.kind === "act"` gives an action that
[the pull request boundary](#the-pull-request-boundary) leaves to you:

- `act`: dispatch each entry in `next.actions` by its `type`, then read the response's `next`:
  - `reserve`: call `manage_runbook(operation: "reserve")`.
  - `close_active`: finish or close the active `stepKey` (`pass`, `fail`, or `wait`).
  - `observe`: inspect reality for uncertain `stepKey` and call `observe` (`happened` with
    required `reference`, `pending` with `wait` carrying `source`/`checkAt`/`decideBy`,
    `not_done` with required `findings` and `reference` on `public`/`binding` steps, or
    `abandoned` after `decideBy` with `findings` and `reference`).
  - `handle_signal`: `humanSignal` arrived on `stepKey` — verify the real effect, then call
    `pass` (or call `wait` again stating what is still missing).
  - `check_wait`: `checkAt` arrived on waiting `stepKey` — inspect `source`, then `resume`,
    `pass`, extend `wait`, or escalate after `decideBy`.
  - `refresh_wait`: backup refreshed for waiting `stepKey` — call `wait` again so the wait
    carries the fresh backup.
  - `retry_after_agreement`: retry the granted call (`grant_yolo` or weakening `amend` when
    `stepKey` is omitted; `resume`, `start`, or `wait` on `stepKey`).
  - `start`: if `amendRequired` is `true`, follow section 4's post-merge `amend` flow;
    otherwise call `start` on `stepKey`, perform, verify, and call `pass` or `fail`.
  - `wait_human`: open `human` `stepKey` with `wait` (`waitingOn: "human"`), passing a
    unique `trace` on any `public` or `binding` `human` step (strictly required by the
    server on `binding` steps and accepted on `public` steps so an interrupted effect can be
    verified).
  - `finish` (no `stepKey`): all active steps are done — call
    `manage_runbook(operation: "finish")` with evidence for every completion criterion, then
    follow section 7.
- `wait`: follow section 5 below.
- `blocked`: explain the blockage and ask one single question.
- `finished` (`done` or `cancelled`): the runbook is already closed — do NOT call `finish`;
  go straight to the closing report in section 7 (mark a linked ordinary Task `completed`
  only when `status === "done"`).

**Resuming an existing runbook execution:** invoking `/nestor-beta:deliver <slug>` never authorizes
taking over the runbook's own execution, even in `yolo`: [hold.md](hold.md) asks the person first.
The same holds for `/nestor-beta:ship <slug>`. After their answer, the previous reservation is over
and its active steps are uncertain: call `reserve`, then observe every open `binding` step at the
third party using its `trace` before repeating it and declare `not_done` ONLY when the request can
no longer succeed (the previous agent or third party may still finish it). If any write is refused
because another execution now holds the runbook, stop every action immediately (browser included).

**Isolated journal (`journal: "isolated"` in `inspect`):**
- Refuse `yolo` immediately (`yolo_unverifiable`) before any action and offer non-YOLO
  execution.
- The server verifies no agreements (`agreement: "none"`), so ask in the conversation:
  - For `merge` or `release` (section 8): call `start`, then let the delegated skill display its
    diagnostic and ask ONE single question (do not ask beforehand; after a no, put the step
    in `wait` for the human).
  - Ask the user yourself before three calls: an `amend` that weakens the runbook (ONLY AFTER
    obtaining a favorable independent audit note and passing its `auditNoteId` per section 4's
    two-step flow), a `start` on a step whose corrections are exhausted, or a `wait` reopening
    an exhausted `human` step. Without a yes (or without a favorable audit for a weakening
    `amend`), do not call the tool and advance independent steps instead.
  - Every `binding` step must be `human`; on `binding_needs_human_kind`, never bypass —
    propose changing it via `amend`, then put it in `wait`.

## 3. Step kinds

- **`delivery`:** follow the code rail of `deliver` ([code-rail.md](code-rail.md)) without merging,
  passing `staging-pending` to `build` from the first PR:
  - **Single PR (autonomous Task or flat root Plan):** read the PR head commit and Git tree
    from GitHub (not Nestor, since code-audit fixes are not stored in Nestor); keep the PR
    in draft with `Staging verification pending` until the `merge` step, also once staging
    passes; its branch is the staging branch.
  - **Own-git grouping root Plan (`kind: "group"` in `manage_build delivery`):** deliver and
    audit every leaf sub-plan with `staging-pending` via [sub-plans.md](sub-plans.md)
    (creating ONLY the empty initial `root.workBranch` on `origin/<root.targetBranch>`
    required by the server to reserve leaves — never push leaf assembly to `root.workBranch`
    and never open the root PR). To produce one staging branch, assemble leaf heads onto
    `origin/<root.targetBranch>` in `delivery.assemblyOrder` inside a clean temporary
    worktree, push ephemeral `staging/<root.workBranch>-try-<n>` (never force-push; delete
    any prior `-try-<n-1>` on retry), and pass `evidence.code` (`{ commit, tree, readFrom }`)
    for that assembled head to `manage_runbook pass` (feeding `referenceCodeTrees`). After a
    staging failure, reopen `delivery`, fix via `fix:` on the affected leaf (or add a new
    leaf sub-plan + Rule 8 propagation), push `-try-<n+1>`, and pass `delivery`.
- **`agent`:** for `binding` steps, call `start` with a `trace` right before acting after
  re-reading target, price, and terms (especially after a wait — stop and `amend` if they
  changed). Rent only total-cost-capped offers (otherwise the user creates the resource). Execute
  staging or non-production deployments (`codeAction: "deploy"` without `"production"` in
  `risks`) directly via the step's `action` on the staging branch/environment — NEVER delegate
  them to `/nestor-beta:deploy`. Section 8 says how to do the steps after the pull request.
- **`verification`:** a fresh agent that did not write the code tests like a user (including
  browser and test-card payment). For code tests, first read the version actually served by
  the environment and compare it to `referenceCodeTrees` from `inspect`.
- **`human` (non-YOLO):** call `wait` (`waitingOn: "human"`) with the exact gesture and URL
  — passing a unique `trace` when opening any `public` or `binding` `human` step (strictly
  required by the server on `binding` steps and accepted on `public` steps) — advance
  independent steps, then re-read `inspect`.
- **`human` (YOLO):** call `start` with `performedBy: "agent"`, execute the gesture, and
  verify the result (creating a resource without a spend ceiling stays `wait` for the human).
- **`cleanup`:** at the moment that [the pull request boundary](#the-pull-request-boundary) fixes,
  destroy the resource, then verify it is gone and billing has stopped.

## 4. Fixes, post-merge defects, and orphan `build` reservations

- **Pre-merge code fix:** reopen `delivery` (`start`) before fixing, apply `fix:`, then
  `pass` with the new commit and tree so the server invalidates downstream steps. Changing a
  check or completion criterion requires `amend`.
- **Post-merge defect (`code_already_released`, `amendRequired: true`):** once a completed
  `public` or `binding` step used a delivery's code, restarting that delivery is refused.
  Have `spec` write a new code item, then add replacement steps (`replaces`) via `amend`:
  delivery, staging deploy, verification, merge, release (if already done or tied to the
  old delivery), production deploy, and production verification (if already attempted). `ship` leads
  them (section 8). Updating an already-released delivery toward an already-validated target
  (approved or completed and trusted, with no security reduction and no new risk) succeeds
  autonomously without human agreement and without blocking on the 100-step ceiling. Keep
  checks, protections, and identical `action` on non-reversible steps so YOLO agreement stays
  valid when no new risk is added. Resolve `replaces` chains before consulting
  `referenceCodeTrees[resolvedDeliveryKey]`.
- **Autonomous hardening steps (`amend` without weakening):** adding a hardening step (for
  example deleting a temporary server to cut billing, or adding a verification) without
  reducing any safeguard and without new spending (`maxAmount: null`, no `spending` or
  `live_payment` risks, no `createsResource.billedOverTime: true`) succeeds autonomously
  without human agreement and without blocking on the 100-step ceiling.
- **Weakening amendments (two-step independent audit flow):** whenever an `amend` weakens or
  removes an approved safeguard or adds new spending:
  1. Probe `manage_runbook(operation: "amend")` WITHOUT `auditNoteId` first so the server
     returns `weakening_audit_required` with the exact `runbookId` (22 characters),
     `workRevision`, `changesFingerprint`, and `changes` without opening any agreement.
  2. Run `audit` with a fresh independent agent, passing `runbookId`, `workRevision`,
     `changesFingerprint`, and `changes` verbatim (NEVER pass the reservation proof).
  3. If the verdict is `unfavorable`: fix the proposal or abandon the weakening — NEVER call
     `amend` with `auditNoteId` and NEVER open a dashboard agreement while the verdict stays
     `unfavorable`.
  4. If the verdict is `favorable`: link the `Audit ...` note to the runbook via
     `update_item` (`operation: "add_link"`, `kind: "related-to"`, passing the reservation
     `ownership`) BEFORE calling `manage_runbook(operation: "amend")` with `auditNoteId`.
  5. NEVER link or edit the audit note after opening the `weaken_runbook` agreement: any
     edit or link increments the note's version and turns the open agreement into `changed`.
- **Orphan `build` reservation:** NEVER take over a `build` reservation on your own
  initiative, even in `yolo`. The hold already settles the reservations of the targets that it
  covers ([hold.md](hold.md)); the rest of this rule is for a target outside the hold. On
  resume, inspect `reservation` via `get_item` on the `delivery` target — and for an own-git
  grouping Plan, call `manage_build(operation: "delivery", id: rootPlanId)` to inspect
  `reservation` on every leaf sub-plan. If any foreign `build` reservation exists: call
  `observe` with `observation: "happened"` and required `reference` citing the foreign `build`
  reservation (affected item id/slug and `executionId`), put the step in `wait` for the human
  (advancing independent steps), display each affected item, its `executionId`, timestamp, and
  session, and ask ONCE in conversation whether to take over and release those reservations
  (the dashboard "Mark as done" signal is NOT a yes).
  After yes: `resume`, call `manage_build takeover` with that `executionId`, then call
  `manage_build release` with the returned proof so a fresh `build` subagent can reserve
  cleanly. After no or silence, stay waiting.

## 5. Following waits

- Nestor alerts the human itself. Finish all independent steps first.
- Poll `manage_runbook(operation: "inspect")` starting at 1-minute intervals and backing off
  using the client's wait mechanism; `inspect` surfaces `humanSignal` ("Mark as done") and
  resolved agreements.
- `humanSignal` is a doorbell, never proof: verify the real effect of the human gesture
  before calling `pass`. If the effect is missing, call `wait` again stating what is still
  missing (re-alerting the human).
- Re-request an agreement expired after 24 hours; never auto-retry a refused agreement —
  explain what the refusal stops and ask how to proceed.
- For `external` or `time` waits, inspect `source` at `checkAt`, then resume, extend, or
  ask for a decision after `decideBy`. If the conversation closes, nothing resumes by
  itself: remind the user of the resume command.
- If the client cannot wait, close the turn with the list of needed human gestures and the resume
  command.
- **Resume command:** `/nestor-beta:ship <slug>` when `pullRequestBoundary` is `reached`
  (`/nestor-beta:ship yolo <slug>` in `yolo`). Otherwise `/nestor-beta:deliver [yolo] <slug> [ship]`,
  with the parameters of this launch, and always with `ship` when `ship` leads the runbook.

## 6. Failures, blockages, and `deploy NO GO`

- **Pre-merge test failure:** call `fail` with observed findings, `start` on `delivery`,
  apply `fix:`, `pass` with the new commit and tree, redeploy, and re-test.
- **Missing variable:** if it is a test or staging value the agent can produce, create and
  log it; otherwise call `wait` naming the variable and where to put it (never in chat).
- **Production secret:** NEVER read, create, or move a production secret, even in `yolo`;
  call `wait` for the human.
- **Blocked browser test:** if a site blocks the agent's browser, call `wait` describing the
  human gesture (never skip or declare passed).
- **Three failed corrections:** `start` (or `wait` for a `human` step) requests agreement
  for three more attempts (alerting the human). Summarize what was tried and ask once.
- **`deploy` returns `NO GO`:** nothing was deployed and the step agreement never overrides
  a `NO GO`:
  - If fixable by the agent: close the attempt via `fail` with `findings`, then (when the
    step enters `uncertain`) `observe not_done` passing both required `findings` and
    `reference` (proof = `deploy` response showing nothing sent). Because code is already
    merged, fix code defects via the post-merge defect flow above, or fix misclassified
    risks via `amend`.
  - If unfixable or the risk may be acceptable: NEVER decide alone, even in `yolo` — call
    `wait` for the human with the findings and ask them to reply `GO` or `NO GO` in the
    conversation ("Mark as done" is NOT a `GO`). After a human `GO`, call `resume` and
    re-run `deploy` with `human-go:<version>` for that exact version only (skipping the
    report audit that already returned `NO GO`). After a human `NO GO`, close the attempt
    with `fail` (`findings`) and, when `uncertain`, `observe not_done` with both required
    `findings` and `reference`.
- **Uncertain `public` or `binding` step:** NEVER repeat blindly. Check reality (for
  `binding`, check the third party using `trace`), then call `observe` (`happened`,
  `pending`, `not_done`, or `abandoned` after `decideBy`). Calling `observe` with
  `observation: "happened"` always requires `reference` citing the observed state or foreign
  reservation. On any `public` or `binding` step, `observe` with `observation: "not_done"`
  requires both `findings` and `reference`. Seeing nothing at the third party is `pending`,
  NOT `not_done`. If it `happened` with a bad result, repair in place and call `fail` only
  if impossible.

## 7. Closing

To log mid-run decisions (such as YOLO reversible choices) in the body of a reserved
runbook, call `update_item` (`operation: "append_body"`) passing
`ownership: { executionId, proof }` alongside `expectedVersion`, `expectedEtag`, and
`fragment`.

After `manage_runbook(operation: "finish")` succeeds — or directly when
`next.kind === "finished"` (do not call `finish` on an already closed runbook) — if the
runbook ended `done` and originated from a linked ordinary Task whose criteria are
satisfied by the runbook's criteria, mark that Task `completed` (with the `ownership` of the
hold when it covers that Task) and say so. Then return the hold. Close in three concise lines:
cited runbook and outcome, key references/links, and any decisions logged during execution.
When a `deploy` step left `openFollowUps`
([the delivery closure](../../nestor-beta/references/delivery-closure.md), section 6), add them
under the user action: each follow-up Task still open, its reason and who can confirm it. They do
not change the outcome of the runbook.

## 8. After the pull request

`ship` opens these steps, and only `ship`: the person launched it on the runbook, or typed the `ship`
parameter of `deliver`. `ship` then leads the runbook to its end: every step that remains, the fixes,
the cleanups and `finish`. Sections 2 to 7 hold for `ship` as they are, and every action of `next` is
now yours, except a cleanup that must still wait.

**Launched by `ship [yolo] <slug>`.** On `reached`, `ship` takes the hold as `deliver` does
([hold.md](hold.md), sections 2 and 3), with `stage: "runbook"`, then calls `reserve`. On `ahead` or
`none`, it writes nothing: [`ship`](../../ship/SKILL.md) ("Runbook") says which command to name. This
choice is made at launch only: a `ship` that already has the hold and the reservation goes on, `ahead`
included.

**Chained by `deliver … ship`.** Run first what comes before the pull request, as without `ship`. Once
`pullRequestBoundary` is `reached`, or at launch when it already is, go on in this conversation with
the runbook mode of [`ship`](../../ship/SKILL.md). Release nothing: `ship` works with the same hold
and the same reservation, and shows no parameter frame. On a runbook in `none`, say in one sentence
that `ship` has no effect, then go on without it (`reach: "pull_request"` in `yolo`).

**Agreements.** The server asks for them, and the conversation adds no question of its own:

- without `yolo`, each step after the pull request asks for its own agreement, by its `start` or its
  `wait` (in an isolated journal, section 2 says who asks);
- with `yolo`, one agreement covers them, except real data and real payments
  ([yolo.md](yolo.md)). When `yolo.reach` already is `production`, ask for nothing. Otherwise call
  `grant_yolo` once with `reach: "production"`, which asks for the agreement or widens the one that
  stops at the pull request. First audit the runbook, when no audit covers its current
  `workRevision` (section 1, points 2 and 3).

**What `ship` does with each step:**

- When `next` gives again a step that comes before the pull request, such as an outdated backup, do
  it first.
- Before calling `start` on a `merge` step: for a single PR, verify on GitHub that `headRefOid`
  equals the tested commit and the branch contains `origin/main`; for an own-git grouping Plan,
  verify every leaf PR matches its expected head and local assembly onto current `origin/main`
  yields `referenceCodeTrees[resolvedDeliveryKey]` (resolving any `replaces` chain first).
  Otherwise redo `delivery` against updated `main`, redeploy, and re-test BEFORE `start`.
  `pullRequestBoundary` then goes back to `ahead`, and `ship` still leads the runbook. When the
  staging environment is gone, recreate it before you redeploy
  ([the pull request boundary](#the-pull-request-boundary), "Environment already gone").
- If a `release` step alters the Git tree (updating `referenceCodeTrees`), redeploy the release
  tree to staging and re-verify every invalidated `verification` step before `deploy`.
- Delegate `merge`, `release`, and production `deploy` (`codeAction: "deploy"` carrying
  `"production"` in `risks`) to `merge` (`<pr> commit:<sha>` or `plan:<slug> tree:<testedTreeSha>`),
  `release`, and `deploy`, passing `runbook:<slug> step:<stepKey>` (and `yolo` to `deploy` in YOLO so
  fresh-agent report audit runs), with the relay of `ship` (its section 2).
- Do any other `deploy` step yourself, such as a public demo without `"production"` in `risks`: follow
  its `action`, after the agreement that the server asks for. Never pass it to `/nestor-beta:deploy`,
  which refuses it.
- Give `merge` the `ownership` of the hold and apply section 5 of
  [the delivery closure](../../nestor-beta/references/delivery-closure.md): a `merge` step passes
  only when its `unconfirmedClosures` is empty. Resume the open closures (section 2 there) before
  you start the first `release` or production `deploy` step after a merge, also after an
  interruption: an unconfirmed closing leaves that step unstarted.
- A pull request that waits for an acceptance is not merged, even in `yolo` and with an agreement on
  its step: `merge` returns it in `leftOutPrs`. Put the step in `wait` for the person, show the Task
  title and the result to accept, and ask. After a "yes", call `resume`, then give that answer to
  `merge` ([single-pr.md](../../merge/references/single-pr.md), "Tasks of the step").
- Lead a defect found after the merge to its end too (section 4): the replacement steps, the new
  pull request included, stay with `ship` until `finish`.
- Do the cleanups when all the other steps are finished, or earlier in the four cases of
  [the pull request boundary](#the-pull-request-boundary).

**Messages.** The `SHIP WORKFLOW` header of `ship` shows the merge, release and deploy steps of the
runbook, in their order. Say the other steps under it. A stop of `ship` becomes the `wait`, the `fail`
or the question that sections 5 and 6 give. The final message is the one of `ship`, with the three
lines of section 7 and `openFollowUps`.

## MCP examples

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"inspect","id":"9RbK"}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"reserve","id":"9RbK","expectedVersion":2,"expectedEtag":"example-runbook-etag","ownership":{"executionId":"zyxwvutsrqponmlkjihgfe","proof":"example-hold-proof"}}}
```

`deliver yolo`, up to the pull request:

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"grant_yolo","id":"9RbK","expectedVersion":3,"expectedEtag":"example-reserved-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"reach":"pull_request"}}
```

With `yolo` and `ship`, up to `finish`:

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"grant_yolo","id":"9RbK","expectedVersion":3,"expectedEtag":"example-reserved-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"reach":"production"}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"start","id":"9RbK","expectedVersion":4,"expectedEtag":"example-yolo-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"stepKey":"deliver-code","performedBy":"agent"}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"pass","id":"9RbK","expectedVersion":5,"expectedEtag":"example-started-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"stepKey":"deliver-code","evidence":{"checks":[{"key":"pr-open","result":"Draft PR #42 open with Staging verification pending","reference":"https://github.com/example/repo/pull/42"}],"code":{"commit":"0123456789abcdef0123456789abcdef01234567","tree":"abcdef0123456789abcdef0123456789abcdef01","readFrom":"repository"}}}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"wait","id":"9RbK","expectedVersion":6,"expectedEtag":"example-passed-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"stepKey":"pay-renewal","trace":"renewal-example-com-2026-attempt-1","wait":{"waitingOn":"human","waitingFor":"Confirm live 25 EUR renewal on registrar billing page","resumeCondition":"Invoice issued and expiration extended by 1 year"}}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"observe","id":"9RbK","expectedVersion":7,"expectedEtag":"example-uncertain-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"stepKey":"deliver-code","observation":"happened","reference":"Foreign build reservation executionId zyxwvutsrqponmlkjihgfe on item 4W1R"}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"observe","id":"9RbK","expectedVersion":7,"expectedEtag":"example-uncertain-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"stepKey":"deploy-prod","observation":"not_done","findings":"Report audit returned NO GO before any deployment command ran","reference":"deploy returned NO GO; production version unchanged"}}
```

At the pull request, without `ship`:

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"release","id":"9RbK","expectedVersion":8,"expectedEtag":"example-tested-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"}}}
```

```json
{"tool":"update_item","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"append_body","id":"9RbK","expectedVersion":7,"expectedEtag":"example-reserved-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"fragment":"YOLO decision: kept default 7-day staging log retention (reversible, matches repository configuration)."}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"amend","id":"9RbK","expectedVersion":7,"expectedEtag":"example-reserved-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"reason":"Raise budget limit after favorable independent audit","auditNoteId":"audit_budget_increase","specification":{"objective":"Deploy release within updated 120 EUR cap","completionCriteria":[{"key":"prod-ok","text":"Production responds 200"}],"limits":[{"key":"budget","kind":"budget","text":"Maximum spend 120 EUR","amount":120,"currency":"EUR"}]}}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"finish","id":"9RbK","expectedVersion":8,"expectedEtag":"example-ready-finish-etag","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-private-proof"},"criteria":[{"key":"prod-ok","result":"Production serves tested tree and checkout succeeds","reference":"https://example.com/health"}]}}
```
