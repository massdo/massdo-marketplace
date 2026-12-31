# Code rail execution details

Read this reference when running steps 1–4 of the code rail in `SKILL.md`. It holds the
procedural detail for starting-point routing, specification handoff, build subagent
invocation, code-audit fixes, post-delivery corrections, and the chain to `ship`.

## Starting-point details

- **Acceptance that counts as completed:** a Task that is `need_review` with
  `completionEvidence.reviewRequest.kind: "acceptance"`, without a reservation and with an open
  PR, counts as `completed` in every rule below when the three conditions of the
  [review requests](../../build/references/execution-details.md#review-requests) of `build`
  hold: nothing remains to build in the reference, the delivery ends in `main`, and the PR has no
  `Staging verification pending` line. A relaunch then follows step 4: the code audit, or `fix:`
  then the code audit, without writing the Task. `fix:` is not an acceptance: the Task stays in
  review until the merge.
- **Suspended build:** any other approved Task that is `need_review` or carries a `blockage`,
  alone or in a Plan, follows this rule before any other. After a takeover ([hold.md](hold.md),
  section 3), it restarts at step 3 on its recorded branch, as an interrupted build, as soon as
  the person has accepted the review or asked for corrections, or the `resumeCondition` is met.
  Until then, ask the person that question and keep the hold. Without a takeover, say so and
  stop.
- **Standalone Task:** not started, not reserved, no branch or PR -> step 1 if ordinary or
  unapproved, else step 2 (even if already audited). Completed, not reserved, open PR
  (including `Staging verification pending` draft without `**Open question:**`) -> step 4
  (with a `fix: <defect>` still to do, fix first then audit; if `MERGED`, create a new code item via
  `spec`; for a behavior change on a standalone Task, create a new code Task via `spec`).
  Approved and unfinished with a work branch or an open PR, not reserved -> step 3 on that
  branch (interrupted build, below). Other states, such as `cancelled`, -> stop.
- **Flat or legacy root Plan:** not reserved, no branch or PR, no member started/closed ->
  step 1 if unapproved or empty, else step 2. Partially completed with open PR (not
  reserved, at least one `completed`, rest `todo` or `ready_to_build`) -> step 1 if Plan or
  any remaining Task is `todo`, else step 2 (`build` constructs only remaining Tasks into
  the same PR). All Tasks `completed`, not reserved, open PR -> step 4 (or `spec` if
  `MERGED`). Approved and unfinished with a work branch or an open PR, not reserved -> step 3
  on that branch, always after « reprends » / "take over", and otherwise when the partially
  completed case above does not match. Other states, such as `cancelled`, -> stop.
- **Interrupted build:** a takeover or a release gives the unfinished Tasks back to
  `ready_to_build` and keeps the completed ones, the recorded branch and the PR. Go straight to
  step 3: `build` finds the recorded `git.workBranch` and PR, and builds only what remains.
  Do not redo the specification or its audit. When the work is no longer approved, go to
  step 1.
- **Reservation:** a reservation of another execution never reaches these cases, because
  [hold.md](hold.md) settles it before the starting point.
- **Target & checkout pre-check:** outside step 4, default target is `main` (never ask to
  confirm `main`); ask only on conflict between an explicit target and a different recorded
  `git.targetBranch`. In a linked worktree or on the target branch without `--worktree`,
  fetch `origin/<target>` and fast-forward (`git merge --ff-only`) when clean; stop only on
  a dirty tree, diverged branch, or fetch failure. An interrupted build gets the fetch
  without the fast-forward: its recorded branch stays as it is, even when the target has
  advanced, and only a dirty tree or a fetch failure stops it.

## Step 1: Specification handoff

Check the item's business intent against the repository (its docs, glossary, ADRs, and
code), then run `spec` on the reference, with the `ownership` of the hold, and answer its
interview questions yourself using the repository and the specification advisor (`SKILL.md`).
Escalate to the user only on a major blockage (an unsettled business, product, risk, or cost
decision that neither the item, the repository, nor the advisor can settle).

If `spec` reorganises a standalone Task into a new root Plan, replace the reference with
that new root Plan's slug (returned when creating it) for all following steps. Continue
only if the current reference is now an approved code Task outside any Plan or an approved
root Plan, ready to build; otherwise (requested draft or later approval, refusal,
unapproved or incomplete work), state where it stands and stop.

## Step 2: Specification audit corrections

After each spec audit round with retained defects that need correction, run `spec` again
on the same reference to fix only the defects retained from that round (do not reopen
points already set aside in an earlier round); it saves and approves. Answer its questions
yourself from that round's report, the repository, and the advisor when needed; ask the
user only on a major blockage. If a correction `spec` reorganises a standalone Task into a
new root Plan, switch the reference to that new root Plan's slug and ensure its
`git.targetBranch` matches the resolved target.

## Step 3: Build subagent handoff

Launch a new subagent of the client starting from the approved specification alone. Its
prompt explicitly asks it to run `build` with the reference, the resolved `target:<branch>`
(`target:main` by default), `--worktree` if given, and `staging-pending` when requested by
the caller (such as a runbook delivery step), and to return the pull request and the
worktree path. Also give it the `ownership` of the hold, for `reserve`; the build then writes
with its own proof and never returns the hold. For a suspended build, also give it the answer
of the person or the observation that the `resumeCondition` is met. Add nothing else: what the
build lacks belongs in the specification. Because the subagent is invoked by `deliver` (not
directly by the user), it MUST NOT display a parameter frame.

An acceptance review that counts as completed ("Starting-point details") is a delivery: go on to
step 4, then return the hold. The final message says that `ship` will show the result to accept,
and that `deliver <reference> fix: <correction>` applies a correction.

If the build subagent returns anything other than a delivery (refusal, blockage, any other
requested review, or question), relay it to the user and stop there, keeping the hold. After the
user's answer, continue that same subagent — the only holder of its reservation's proof — and never
launch a second build beside it. If it can no longer be continued, settle its reservation first
([hold.md](hold.md), section 3, "Reserved under your own hold"), then run this step again on the
same branch with that answer. A requested review leaves no reservation to settle: `build` reserves
again to apply the answer.

## Step 4: Code-audit and post-delivery correction subagent

A `fix:` is done once: when a pushed commit of the pull request already corrects its defect, go on as
without `fix:`, with the recorded triage or the code audit ([hold.md](hold.md), section 7).

When code-audit defects are retained, or when delivering a `fix: <observed defect>`
correction still to do on a completed item with an open PR, launch a fresh subagent given the
reference, the pull request link, the defects to fix, `--worktree` if given, the worktree
path if known, the `executionId` of the hold, and these rules:

- Do not run `build` (which stops on a completed Task or Plan), write nothing in Nestor
  (this subagent never receives the proof of the hold), and never display a parameter frame
  (chained `audit` runs and subagents launched by `deliver` suppress their parameter frame).
- The hold that shows this `executionId` belongs to the delivery that launched this subagent:
  it does not stop the work on the branch. A hold with another `executionId` stops it.
- Work on the pull request's branch where `git worktree list` shows it; otherwise check it
  out (in a linked worktree with `--worktree`, or in the current checkout without). A dirty
  working tree stops the work.
- Make ordinary commits within the specification, rerun its checks and the repository's
  checks, push without force, keep the PR description and its `nestor tasks:` footer true,
  and report changes. Tolerate any `trailing agent attribution block` added under the footer
  by the environment; never rewrite the description only to remove it.
- Keep `**Open question:**` lines and draft state unless given the user's answer (then
  apply it and mark the PR ready by the `nestor-beta` skill's open-question rule, except
  never mark the PR ready while `Staging verification pending` remains present).

An agent that cannot launch a subagent (because its client has none or it is already a
subagent) performs the build and corrections in this conversation.

## Chain `ship`

Only when the person typed the `ship` parameter (`SKILL.md`, `## Invocation`). Wait until every pull
request of this delivery is ready and audited as asked, and return the hold. Then launch `ship`, or
`ship yolo` in `yolo`, in this conversation and without its parameter frame. Give it the designation
of this delivery alone, because `ship` must not merge the other ready pull requests of the
repository:

- one pull request (standalone Task, flat or legacy root Plan): `<pr> commit:<sha>`, with the
  current head of the pull request (`headRefOid`). Read it on GitHub once the audits and the
  corrections of this delivery are finished, because a correction can follow the last audit;
- several pull requests (own-git sub-plans): `plan:<slug> tree:<treeSha>`, with the root Plan and the
  tree that the last assembly trial recorded ([sub-plans.md](sub-plans.md), section 5).

**`main` moved.** When `merge` answers that `main` moved since that designation, `ship` retries once:

- one pull request: update its branch with `main`, without force, run the repository's checks again
  and designate its new head;
- several pull requests: touch no branch. Redo the assembly trial of
  [sub-plans.md](sub-plans.md) (section 5) on the new `main`, in a temporary worktree and without its
  conflict handling, run the repository's checks there and designate the new `HEAD^{tree}`.

A conflict, a failed check or a second move of `main` stops: say it to the person.

An open question, a remaining defect, a failed audit, an isolated leaf or a
`Staging verification pending` draft stops the chain before `ship`: finish as without the
parameter, and say why `ship` did not start.

An acceptance that counts as completed ("Starting-point details") does not stop it. `ship` shows the
person the result to accept. `ship yolo` leaves that pull request out
([the delivery closure](../../nestor-beta/references/delivery-closure.md), section 3). It stops there,
before `release` and `deploy`, and says so.
