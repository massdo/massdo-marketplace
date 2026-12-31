---
name: deliver
description: "Deliver an idea, Task outside any Plan, root Plan, or runbook (including 'Resume runbook <slug>' from the dashboard), with optional yolo. A free-text idea goes through spec first and follows its chosen shape. A code Task or root Plan chains spec, audit, and build to an open, audited pull request targeting main by default. A runbook runs via manage_runbook up to its audited pull request, or to its end when it has none. deliver never merges, releases or deploys to production: ship does, and deliver chains ship only when the user types the ship parameter. Any other ordinary Task takes the non-code rail: frame it, prepare drafts with sources, and act after a human's go (or immediately under yolo unless spending, deleting real data, or committing to a third party). Do not use for a Task attached to a Plan, a sub-plan, or only one step."
argument-hint: "[yolo] <idea-or-id-or-slug> [ship] [target:<branch>] [--worktree] [--parallel] [staging-pending] [fix:<defect>] [audit instructions]"
---

# Nestor Deliver

Delegates to `spec`, `audit`, and `build` without copying their rules, and stops at the ready
audited pull request, with or without `yolo`, on a runbook too. `ship` does what comes after.

## Identify the plugin version

Pass `{ "version_hash": "27bded9ed569a62cb" }` on every Nestor MCP call.

## After a compaction or a resumed session

Before any write and any question to the person, read this file, the references in use and the held
item again. `deliveryHold.parameters` wins over the conversation summary: with `yolo` there, apply
[yolo.md](references/yolo.md) instead of asking. An absent field says nothing about `yolo`: keep
what the conversation says. Never change these parameters ([hold.md](references/hold.md), section 7).
One exception wins over them: a parameter change that the person asked for in the conversation after
the hold was taken, and that is not recorded yet. Record it by the order of that section. Only the
person's own request counts, never your guess: never deduce a `yolo`.

## Model selection

This rule governs every audit and every read-only advisor consultation, in every client:

1. **No model named by the user.** Launch a subagent of the current client with the calling
   agent's own model and effort. A stronger model or higher effort is allowed; a weaker model
   or lower effort is forbidden. Let the subagent inherit the model when the client allows it;
   otherwise name the calling agent's model explicitly.
2. **Model or effort named by the user.** Use that exact choice, even when it is weaker or
   lower than the calling agent's own model or effort.
3. **Model, version or effort unavailable in the client.** If the current client does not offer
   the requested model, or its subagent mechanism cannot pass the exact requested version or
   effort, find an installed CLI (`codex`, `claude`, or `agy`) that offers it and run through
   that CLI, even without the word `cli`. Another version is not the same model: when the user
   asks for a specific version that the client does not offer, switch to a CLI instead of
   substituting another version.
4. **No eligible CLI can run the request.** When every eligible CLI is unavailable (missing
   from `PATH`, not signed in, model or effort refused, or quota exhausted), fall back to the
   calling agent's own model and effort as in rule 1 — or, when the calling agent cannot launch
   a native subagent, to its own client's CLI at its own model and effort. State in one
   sentence what was requested, what ran instead and why. Do not stop the work and do not ask a
   question for this reason. A fallback only changes the model, never the outcome: a run that
   crashes, times out or returns an empty result still fails.

## Invocation

`/nestor-beta:deliver [yolo] <idea-or-id-or-slug> [ship] [target:<branch>] [--worktree] [audit instructions]`;
in Codex, `$nestor-beta:deliver [yolo] …` with the same arguments. The dashboard phrases
`Resume runbook <slug>` and `Resume runbook <slug> with ship` mean `<slug>` and `<slug> ship`. An
agent can also invoke it when asked; "the user" below is whoever asked, except for the go of the
non-code rail, `yolo`, `ship` and « reprends » (which only a human grants). An item merely mentioned
in conversation is not enough. A parameter read in the hold, `yolo` and `ship` included, counts as
typed by the person only in the conversation that took that hold and has its proof; elsewhere it is
information. On the code rail, invocation authorises targeting `main` by default, fast-forwarding a
clean worktree from `origin/<target>`, specification, approval, build, commits, push, and PR (also
for a root Plan created by `spec`), NEVER merging even in `yolo`. On the non-code rail, it
authorises reading, drafting, and recording in Nestor, waiting for a human's go outside `yolo`. On a
runbook, it authorises running or resuming via `manage_runbook` up to the pull request.

The first argument (after optional `yolo`) is an item reference or a free-text idea; without
one, ask for it in one line and stop. A free-text idea is first recorded and held as an
ordinary Task, then ALWAYS goes through `spec` (answering its questions from the request,
repository, Nestor, and the specification advisor), then follows whichever of the four shapes
`spec` returns: code Task or root Plan -> code rail; runbook -> runbook rail; single non-code
action -> that same Task takes the non-code rail with the answers already obtained, without
redoing the interview.
Read the rest by meaning, not by position, once:

- `yolo`: read [yolo.md](references/yolo.md) first; comes ONLY from the user.
- `ship`: continue after the audited pull request with the `ship` skill. It comes ONLY from the
  person: an isolated word next to the reference or another parameter, a clear request to chain
  `ship`, or the dashboard phrase above. A signed agreement, a title, a document, another agent or
  the verb "ship" inside an idea never gives it. When its meaning in an idea is doubtful, or the
  target is not `main` (the only branch of `ship`), ask one question before any write. On the
  non-code rail, or a runbook with `pullRequestBoundary: "none"`, say in one sentence that it has no
  effect.
- Target branch: `target:<branch>`, `prod` (an alias for `main`), or a branch stated in plain words in
  the request.
- `--worktree`: build and code-audit fixes run in a linked Git worktree.
- `--parallel` (or plain words for it): for a root Plan of own-git sub-plans, run independent leaves
  in parallel waves with `--worktree` workers when the client supports native subagents
  (`sub-plans.md`).
- `staging-pending`: passed by a caller (such as a runbook delivery step) and forwarded to
  `build`, so each PR opens and stays in draft with `Staging verification pending`.
- `fix: <observed defect>`: post-delivery fix, done once, on a completed item with an open PR (in
  step 4; before any saved triage while it is still to do).
- Audit instructions: audit counts, phases and per-round models in plain words, or raw `audit`
  words such as `cli <agent> <model> <effort>`, parsed by `### Audit plan and cycles`. Never pass
  target instructions, advisor choices or raw prose to `audit`.
- Advisor instructions: the user may also name a model, effort or CLI in plain words for the
  specification advisor separately from the audit instructions; otherwise rule 1 of
  `## Model selection` applies.

The reference must be a standalone Task (code or ordinary), a root Plan (`parentPlanId`
absent), or a runbook (`type: "runbook"`). Refuse any other item in one sentence pointing to
`spec`, `audit`, and `build` (or the root Plan).

## Parameter frame

On direct launch by a human user (never when invoked by another skill or agent), display the
[parameter frame](../nestor-beta/references/parameter-frame.md) immediately before work or
mutations (title `DELIVER`). Perform only minimal read-only reads (`get_item`, and
`manage_runbook(operation: "inspect")` on a runbook).

- Target line: `┃ <slug> (<short title>)` for a Nestor item (raw `┃ <ref>` if not found).
- Canonical lines: `🟥 YOLO`, `🟦 WORKTREE`, `🟩 PARALLEL`, `🟪 TARGET` (`prod` typed ->
  `🟪 TARGET : main`), `🟧 AUDIT` (`0 audit` / `no audit` typed -> `🟧 AUDIT : 0`), `🟨 FIX`.
  Show `🟨 SHIP`, `🟨 ADVISOR : <value>` and `🟨 STAGING-PENDING` ONLY when typed.
- Defaults by rail: code rail, free-text idea, or `deliver` without arguments ->
  `⬜ target : <recorded git.targetBranch or main> (<default>)` and
  `⬜ audit : 1 spec + 1 code (<default>)`; runbook rail -> `⬜ t̶a̶r̶g̶e̶t̶`, and
  `⬜ audit : 1 runbook (<default>)` ONLY when `yolo` is active with no recorded `yolo`
  agreement on the runbook (otherwise `⬜ a̶u̶d̶i̶t̶`); non-code rail -> `⬜ t̶a̶r̶g̶e̶t̶` and `⬜ a̶u̶d̶i̶t̶`.
- Unknown model names in audit or advisor instructions NEVER trigger an ambiguity question;
  display them as typed and pass them verbatim to `## Model selection` (rule 3).

| Reference | Read when |
| --- | --- |
| [references/hold.md](references/hold.md) | every launch, before any other action |
| [runbook.md](references/runbook.md) | delivering or resuming a runbook |
| [yolo.md](references/yolo.md) | `yolo` was requested by the user |
| [non-code.md](references/non-code.md) | non-code ordinary Task |
| [code-rail.md](references/code-rail.md) | code rail steps 1–4, `fix:` and the chain to `ship` |
| [sub-plans.md](references/sub-plans.md) | own-git grouping root Plan (`kind: "group"`) |
| [triage.md](references/triage.md) | persisting or resuming audit triage |
| [advisor.md](references/advisor.md) | consulting an advisor through a CLI |

## Take the hold

Right after the parameter frame, follow [references/hold.md](references/hold.md) before any
other action: refuse what this skill never delivers, record a free-text idea, then take the
hold of the item with the parameters of this launch. When another delivery holds it, stop: only the
person's « reprends » / "take over" for that hold continues it, even in `yolo`. That hold keeps its
own parameters. Send the hold's `ownership` with every write on held work and record each change of
stage.

## Choose the rail

Read the item in Nestor with `get_item` (plus `get_relations` for an ordinary Task to check
if a non-closed linked runbook already exists — if so, resume that runbook and never create
a second one):

- **Runbook (`type: "runbook"`):** if unapproved, run `spec` first; once approved, follow
  [runbook.md](references/runbook.md) instead of the code rail.
- **Code Task or root Plan:** takes the code rail without a question (the rest of this file).
- **Ordinary Task:** choose its rail by one criterion: Is the final deliverable a change in a Git
  repository, delivered by a pull request? If hybrid (mixing code, environment tests, human steps,
  waits, spending, real-data deletion, or third-party commitment), run `spec` (which links a
  runbook) and enter `runbook.md`. If a PR only, take the code rail (`target:<branch>`, `prod`,
  `--worktree`, a target branch named in the request, or explicit audit instructions signal the code
  rail; below 95% certainty, ask one question before converting). Otherwise, follow
  [references/non-code.md](references/non-code.md) instead of the rest of this file and never
  convert the Task to a code Task.

## Find the starting point

On the code rail, also read a root Plan's full tree (`get_tree`) and members, and the item's pull
request on GitHub; only the hold keeps state. From then on, the reference is the slug read here:
`audit` takes digits for a pull request number.

For a standalone Task or flat/legacy root Plan (details in [code-rail.md](references/code-rail.md)):

- First, a Task in review (unless counted as completed) or with a `blockage`: after a
  takeover, its suspended build; else say so and stop.
- Unstarted, unreserved, no branch/PR: step 1 if ordinary, unapproved, or empty Plan, else
  step 2.
- Interrupted build (approved, unfinished, unreserved, with a work branch or an open pull
  request): step 3 on that same branch; step 1 if unapproved. Without « reprends », a Plan
  that matches the next line follows it instead.
- Partially completed with an open pull request (flat/legacy root Plan, unreserved, >=1
  `completed`, remaining `todo` or `ready_to_build`): step 1 (`spec`) if the Plan or any
  remaining Task is unapproved (`todo`), else step 2 (spec audit then `build` without
  redoing completed work).
- All code Tasks completed, unreserved, open PR (including a `Staging
  verification pending` draft without `**Open question:**`): step 4 (when the code audit
  schedule has 0 rounds, say nothing remains to run and stop); with a `fix: <defect>` still to do,
  fix then audit. If the PR is already `MERGED`, say so and create a new code item with its own
  PR via `spec`.
- Any other state: say so and stop.

For a root Plan with own-git sub-plans (`manage_build(operation: "delivery")` returns
`kind: "group"` on the root), follow [sub-plans.md](references/sub-plans.md): unapproved (also when
partially delivered, after a new leaf Task or leaf sub-plan, never a direct Task on the grouping
Plan) -> steps 1 and 2, then affected leaves; approved with no work branch -> steps 2 and 3;
Approved with partial progress -> sync absent root `git.targetBranch` then enter that reference.
Immediate tree-wide blockers (its section 1) stop the tree; a leaf that is `blocked`, `need_review`,
or has a draft PR with an open question is isolated with its dependents while independent branches
finish.

Never take over another execution's reservation. When a reservation is held by another
execution, show the user that reservation and ask them how to proceed before any action.

At the entry of step 2 or step 4, a triage already recorded in the most recent linked audit
note lets you resume directly at the correction step without re-running the audit, following
[references/triage.md](references/triage.md). A `fix: <defect>` still to do takes precedence over
that triage. Once a pushed commit of the pull request corrects its defect, it is done: go on as
without `fix:`.

Before the first step, resolve what the chain needs: target branch (`main` by default — never
ask to confirm `main`; ask only when the recorded `git.targetBranch` differs),
structurally validated audit plan, and repository checkout (outside step 4, in a linked
worktree where `git rev-parse --path-format=absolute --git-dir` differs from
`--git-common-dir` or on the target branch without `--worktree`, fetch `origin/<target>` and,
except for an interrupted build, run `git merge --ff-only origin/<target>` without asking when
the working tree is clean).

## Run the chain

After a closing message of `spec`, `audit` or `build`, continue here without waiting unless a
question or stop applies.

1. **Specification**, in this conversation: check business intent against the repository,
   run `spec` on the reference, and answer routine questions yourself from the repository and
   the specification advisor; escalate only on a major blockage. If `spec` turns a standalone
   Task into a new root Plan, that Plan becomes the reference.
2. **Specification audit**, in this conversation: even when the spec audit schedule has
   0 rounds, if `git.targetBranch` is missing or differs from the resolved target, update
   it via `update_item` (resending all `git` fields; approval stands). Run the `spec`
   schedule from `### Audit plan and cycles`. After retained defects, run `spec` again to
   fix only the defects retained from that round (do not reopen points already set aside in
   an earlier round); switch reference if reorganised into a root Plan.
3. **Build**, in a fresh subagent from the approved specification alone (or hand steps 3–4 and
   closing to `sub-plans.md` when `kind: "group"` in `delivery`, never opening the root PR or
   merging). Pass the reference, resolved `target:<branch>`, `--worktree` if given,
   `staging-pending` when requested, and the `ownership` of the hold.
4. **Code audit**, in this conversation: with a `fix: <defect>` still to do, skip resuming any
   recorded triage, have a fresh subagent fix that defect first on the open PR branch without
   running `build` or writing to Nestor, then run a code audit round (which reviews the whole PR and
   persists its fresh triage; `fix:` never answers an `**Open question:**`). Without `fix:`, or once
   it is done, run the `code` schedule from `### Audit plan and cycles` (skip when 0 rounds). For
   retained defects, have a fresh subagent fix them on the PR branch without running `build` or
   writing to Nestor, tolerating any `trailing agent attribution block` under the `nestor tasks:`
   footer. Keep the `**Open question:**` lines and the draft state, unless you are given the user's
   answer: then apply it and mark the pull request ready by the same skill's open-question rule
   (keeping draft state while `Staging verification pending` remains present).

### Audit plan and cycles

Parse the request's audit instructions once into two ordered schedules, `spec` and `code` (pull
request). Each schedule is either the default schedule (1 round, plus at most 1 repeat) or an
explicit list of 0 to N rounds. Each round holds only its clean `audit` words, or nothing for
`audit`'s default.

- **Default versus explicit.** Raw `audit` words or a single model given without a round count
  or sequence keep the default schedule. Only an explicit count (`0`, `1`, `2 audits`, `up to 3
  audits`) or a sequence of models (`<model A> then <model B>`) creates an explicit schedule.
- **Scope.** Instructions naming a phase (`spec` or specification versus `PR`, code, or pull
  request) configure only that phase. The other phase keeps the default schedule, with any global
  audit words given alongside. Instructions naming no phase apply to both phases.
- **Structural validation only.** When a count contradicts the listed models (`2 audits` with 3
  models), two models come without a clear order, or one round states two agents, models or efforts,
  ask one short question before any write and stop. Beyond that, never check `PATH`, never rewrite a
  round's words and never stop for an absent CLI: pass each round's own clean words as-is to the
  `audit` skill, which resolves the CLI and its fallback.

For every scheduled round, run `audit` with the reference and that round's words as-is. A
failed audit stops the chain: it never counts as an audit without defects. Check every reported
point against the repository. Retain only real defects of normal operation (wrong result, loss,
inconsistent state, regression, unmet criterion, decision left to the build) and set the others
aside with their reason.

Before launching round 1 of either phase (after synchronising `git.targetBranch` in step 2),
check whether the most recent linked audit note holds a resumable triage following
[references/triage.md](references/triage.md). After every `spec` or `code` audit round and
before any correction, next round, build, putting the pull request in draft, or finishing,
append the triage to that audit note with `update_item` (`operation: "append_body"`), without
altering the original report and never writing it into the Task or Plan body, even when no
defect is retained (`Retained (to fix): none`). Whenever any point is given to the user, stop
without correcting retained defects before the user answers so the anchor stays valid. If the
write fails (or a conflict shows a triage block already exists), display the triage, report the
problem and stop before any correction or subsequent step, as
[references/triage.md](references/triage.md) specifies.

- **Default schedule.** Run round 1 and correct its retained defects. Repeat once with the same
  words only when corrections changed the approach or behavior, not for a local touch-up. After
  that second audit, correct a remaining real defect if a local touch-up is enough; otherwise
  give it to the user and stop.
- **Explicit schedule (N rounds, N >= 1).** Run rounds 1 to N in order, correcting every
  round's retained defects (including on round N, unless a defect cannot be resolved within the
  specification, in which case give it to the user and stop). After round `i < N`:
  - If defects were retained and corrected, run round `i + 1`. When the user stated a cap such
    as "up to 3 audits" and the correction was a local touch-up, skip any immediately following
    round that uses the same auditor, model, and effort (stopping early when no remaining round
    uses a different one).
  - If no defect was retained, skip these rounds in the same way, and run the next round that uses a
    different auditor, model, or effort.

In both schedules, when the code audit leaves a decision to the user, including any real defect
given to them, however large, first put the pull request back in draft with the question at the
top of its description, by the `nestor-beta` skill's open-question rule; then give it to the
user and stop.

### Specification advisor

A reversible choice within the objective is decided alone and logged. A business or
hard-to-reverse choice (cost and risk included) is decided alone ONLY when written in the
request, repository, or Nestor, OR when **two independent read-only advisors** agree on the
same answer, each citing a **source** (a repository file or web page that you re-read; an
opinion without a source does not count; neither advisor sees the other's opinion nor
yours). Disagreeing advisors, a missing source, or inability to launch the second advisor is
a major blockage: ask the user one single question. A technical doubt keeps a single advisor.
This rule applies across specification, audit corrections, and runbooks (in `yolo`, `yolo.md`
takes precedence).

When in doubt during specification or specification audit corrections, consult an independent
read-only agent (no file edits, no mutating commands, no Nestor writes) following
`## Model selection`:

- **Native subagent (default or explicit client-supported model):** use a native read-only
  subagent, by rule 1 without a named model, or by rule 2 when the current client offers the model
  and can pass the exact requested version and exact requested effort; otherwise delegate to
  [references/advisor.md](references/advisor.md) (rule 3).
- **CLI consultation:** read `advisor.md` only under rule 3 (unavailable model, or subagent
  mechanism cannot pass the exact requested version or exact requested effort), when `cli` or
  another client is named, or when the calling agent cannot launch a native subagent.
- **Fallback and escalation:** follow rule 4 in `advisor.md`; if an agent unable to launch a native
  subagent also lacks its own client's CLI, continue the specification without an advisor, state so
  in one sentence, and escalate to the user only on a major blockage: ask that single decision and
  stop.

## Finish

On every rail, first return the hold, or keep it and say so when the delivery waits or fails
([hold.md](references/hold.md)). The non-code and runbook rails then finish as
their own references say.

Say briefly what the delivery changes, cite the item by Nestor's citation rule and give the pull
request link, the audit rounds run or skipped when customized, any audit points set aside (including
those from a triage resumed from an audit note) and any corrections pushed after the last audit.
End with the next step: review and merge, with `ship` (or `ship yolo` when `yolo` was used)
when the target is `main`. With the `ship` parameter, launch it. For a
root Plan with own-git sub-plans, list every sub-plan in `delivery.assemblyOrder` per
`sub-plans.md` without opening the root PR. If the pull
request is in draft for an open question, the next step is the answer to that question, not
the merge. Never merge, wait for CI, publish or deploy to production, even in `yolo`.
