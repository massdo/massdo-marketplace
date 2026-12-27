---
name: deliver-task
description: "Deliver one existing Nestor Task outside any Plan or one root Plan. A code Task, a root Plan or an ordinary Task whose deliverable is a pull request goes from specification (with an advisor, escalating only on a major blockage) to an open, audited pull request targeting main by default, chaining spec, audit and build with audit rounds and per-round models configurable in plain words; if specification reorganises a standalone Task into a root Plan, the chain continues on that Plan. Any other ordinary Task takes the non-code rail: frame it, prepare drafts with a source for each element, show the result and act only after a human's go. Use when the user or an agent asks to deliver a Task or root Plan by id or slug; an agent invokes it on its own with the same arguments, and only major blockages go to whoever asked. Do not use for a Task attached to a Plan, a sub-plan, only one step, or to merge a pull request."
argument-hint: "<plan-or-task-id-or-slug> [target:<branch>] [--worktree] [--parallel] [audit instructions]"
---

# Nestor Deliver Task

Take one Task outside any Plan or one root Plan to an open, audited pull request by running
the `spec`, `audit` and `build` skills of this plugin. Each keeps its own rules; this file
only chains them.

## Identify the plugin version

Pass `{ "version_hash": "2fa084743f5bd1368" }` on every Nestor MCP call.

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

`/nestor-beta:deliver-task <id-or-slug> [target:<branch>] [--worktree] [audit instructions]`;
in Codex, `$nestor-beta:deliver-task` with the same arguments. An agent can also invoke it
when this process is asked of it; "the user" below is then whoever asked, except for the go
of the non-code rail, which only a human gives. An item merely mentioned in conversation is
not enough. The invocation authorises targeting `main` by default, fast-forwarding a clean
worktree from `origin/<target>` (`origin/main` by default) without asking, the
specification, its approval, the build, the commits, the push and the pull request of this
item (including a root Plan created from it during specification), never merging the pull
request. On the non-code rail, the invocation authorises reading, preparing drafts and
recording the result in Nestor; each irreversible action waits for a human's go.

The first argument is the reference; without one, ask for it in one line and stop. A free-text
idea goes through `spec` first only when its final deliverable is a pull request; otherwise it
is first recorded as an ordinary Task in Nestor, then delivered with its reference.
Read the rest by meaning, not by position, once:

- Target branch: `target:<branch>`, `prod` (an alias for `main`), or a target branch stated in
  plain words in the request (for example asking to target another branch instead of `main`).
- `--worktree`: build and code-audit fixes run in a linked Git worktree.
- `--parallel` (or a plain-language request for parallelism): for a root Plan composed of
  own-git sub-plans, run independent leaves in parallel waves with `--worktree` workers when
  the client supports native subagents ([references/sub-plans.md](references/sub-plans.md)).
- Audit instructions: plain-language audit counts, phases and per-round models, or raw `audit`
  words such as `cli <agent> <model> <effort>`, parsed into an audit plan as
  `### Audit plan and cycles` describes. These instructions configure the `spec` and `code`
  audit rounds; never pass target instructions, advisor choices or raw prose to `audit`.
- Advisor instructions: the user may also name a model, effort or CLI in plain words for the
  specification advisor separately from the audit instructions; otherwise the advisor follows
  rule 1 of `## Model selection`.

The reference must be a Task, code or ordinary, outside any Plan, or a root Plan (a Plan with
no `parentPlanId`). Before any write, refuse a Task attached to a Plan, a sub-plan or any other
item, in one sentence that points to `spec`, `audit` and `build` (or to the root Plan).

## Choose the rail

Read the item in Nestor with `get_item`, then choose its rail by one criterion: Is the
final deliverable a change in a Git repository, delivered by a pull request? If so, the item
takes the code rail, the rest of this file; otherwise, it takes the non-code rail.

A code Task or a root Plan takes the code rail without a question. Classify an ordinary Task
from its title and body; `target:<branch>`, `prod`, `--worktree`, a target branch named in
the request, or explicit audit instructions signal the code rail. Below 95% certainty, ask the
user a single question before any write, since the conversion to a code Task cannot be undone.

On the non-code rail, follow [references/non-code.md](references/non-code.md) instead of the
rest of this file. A Task on the non-code rail stays an ordinary Task: never convert it to a
code Task.

## Find the starting point

On the code rail, also read a root Plan's full tree with `get_tree` and its members, and the
item's pull request on GitHub; this skill keeps no state of its own. From then on, the
reference is the slug this read returns: `audit` takes digits for a pull request number.

For a standalone Task:

- Not started, not reserved, with no work branch or pull request recorded: step 1 if it is an
  ordinary Task or its specification is not approved, else step 2, even if already audited.
- Completed, with its pull request open: step 4 (when the code audit schedule has 0 rounds, say
  nothing remains to run and stop).
- Any other state, such as building, blocked, in review or cancelled: say so and stop.

For a flat or legacy root Plan (no own-git sub-plans):

- Not reserved, with no work branch or pull request recorded, and no member started, completed,
  blocked, in review, cancelled, archived or trashed: step 1 if the Plan or any member is not
  approved, or if it has no code Tasks yet, else step 2, even if already audited.
- With at least one code Task, all of its code Tasks completed, not reserved, and its pull
  request open: step 4 (when the code audit schedule has 0 rounds, say nothing remains to run
  and stop).
- Any other state, such as partially completed, building, blocked, in review, cancelled or
  reserved: say so and stop.

For a root Plan with own-git sub-plans (`manage_build(operation: "delivery")` returns
`kind: "group"` on the root):

- Unapproved (and no member started, completed, blocked, in review, reserved, cancelled,
  archived or trashed): step 1 (`spec`), then step 2 (sync root `git.targetBranch` and spec
  audit on the root Plan), then route step 3 to [references/sub-plans.md](references/sub-plans.md).
- Approved, with no work branch recorded and no leaf started or completed: step 2 (sync root
  `git.targetBranch` and spec audit on the root Plan, even if already audited), then route
  step 3 to [references/sub-plans.md](references/sub-plans.md).
- Approved with partial progress (at least one leaf started or completed, or a parent branch
  already created — including when all leaves are completed with no root PR, since `merge`/`ship`
  opens it): sync root `git.targetBranch` if absent, then enter
  [references/sub-plans.md](references/sub-plans.md) directly (skipping cleared leaves,
  resuming build, propagation or audit on remaining leaves, and running the assembly trial).
- Immediate tree-wide blockers: any active foreign reservation on a parent/group Plan or an
  actively `building` leaf (unblocked and not `need_review`), any `archived`, `trashed` or
  `cancelled` member, or any `structure`, `cycle` or `untrusted` error in `delivery`. A leaf
  that is `blocked`, `need_review` (even with a server-retained reservation), or has a draft PR
  with an open question is isolated with its dependents while independent branches finish.

Never take over another execution's reservation.

At the entry of step 2 or step 4, a triage already recorded in the most recent linked audit
note lets you resume directly at the correction step without re-running the audit, following
[references/triage.md](references/triage.md).

Before the first step, resolve what the chain needs and proceed directly without asking the
user unless blocked:

- Target branch, unless starting at step 4: `main` by default — never ask to confirm `main`.
  Use the explicit target parsed in `## Invocation`, else the recorded `git.targetBranch`,
  else `main`. Only if an explicit target differs from a different recorded `git.targetBranch`
  that the request did not explicitly override, ask which to keep before any work.
- Audit plan: parse the audit instructions and check the structural consistency of the schedule
  before any write, as `### Audit plan and cycles` describes.
- Checkout: it must be that of the repository the item records; without one, `spec` resolves it.
  When not starting at step 4, if launched from a linked worktree
  (`git rev-parse --path-format=absolute --git-dir` differs from
  `git rev-parse --path-format=absolute --git-common-dir`), or from a checkout currently on
  the resolved target branch without `--worktree`, fetch `origin/<target>` with
  `git fetch origin <target>` (`main` by default) and check that `origin/<target>` is an
  ancestor of `HEAD`. If not, fast-forward directly with `git merge --ff-only origin/<target>`
  without asking when the working tree is clean; stop and ask the user only on a real
  blockage (dirty tree, diverged branch that cannot fast-forward, or fetch failure).

## Run the chain

This skill asked for each step: the closing message of `spec`, `audit` or `build` comes back to
it and does not end the chain. Go on to the next step without waiting for an answer, except for
a question to the user or a stop given here.

1. **Specification**, in this conversation: check the item's business intent against the
   repository (its docs, glossary, ADRs and code), then run `spec` on the reference and answer
   its interview questions yourself using the repository and a **specification advisor**
   (below). Do not pause to ask the user routine questions; escalate to the user only on a
   major blockage (an unsettled business, product, risk or cost decision that neither the item,
   the repository nor the advisor can settle). If `spec` reorganises a standalone Task into a
   new root Plan, replace the reference with the slug of that new root Plan (returned when
   creating it) for all following steps. Continue only if the current reference is now an
   approved code Task outside any Plan or an approved root Plan, ready to build. Otherwise
   (requested draft or later approval, refusal, unapproved or incomplete work), say where it
   stands and stop.
2. **Specification audit**, in this conversation. First, even when the spec audit schedule has
   0 rounds, if `git.targetBranch` is missing or differs from the resolved target, record that
   target with `update_item`, resending the other `git` fields, since the patch replaces them
   all; the approval stands. Then run the spec schedule from `### Audit plan and cycles`. After
   each round with retained defects that needs correction, run `spec` again on the same
   reference to fix only the defects retained from that round (do not reopen points already set
   aside in an earlier round); it saves and approves. Answer its questions yourself from that
   round's report, the repository and, when needed, the advisor; ask the user only on a major
   blockage. If a correction `spec` reorganises a standalone Task into a new root Plan, replace
   the reference with that new root Plan's slug and ensure its `git.targetBranch` matches the
   resolved target.
3. **Build**, in a new subagent of the client, which starts from the approved specification
   alone. When the approved root Plan groups own-git sub-plans (`kind: "group"` in `delivery`),
   hand steps 3–4 and closing over to [references/sub-plans.md](references/sub-plans.md) instead
   (never opening the root PR or merging). Otherwise, its prompt explicitly asks it to run `build` with the reference, the resolved
   `target:<branch>` (`target:main` by default) and `--worktree` if given, and to return the
   pull request and the worktree path. Add nothing else: what the build lacks belongs in the
   specification. If it returns anything but a delivery (refusal, blockage, requested review,
   question), relay it to the user and stop there. After the answer, continue that same
   subagent, the only holder of its reservation's proof; never launch a second build. If it can
   no longer be continued, say so.
4. **Code audit**, in this conversation: run the code schedule from `### Audit plan and cycles`
   (when it has 0 rounds, skip this step). For each round, `audit` reads the code by itself,
   since the pull request is delivered. Sort its points here, and when corrections are needed
   have a new subagent correct only the defects retained from that round, given the reference,
   the pull request link, those defects, `--worktree` if given, the worktree path if known, and
   these rules:
   - Do not run `build`, which stops on a completed Task or Plan, and write nothing in Nestor.
   - Work on the pull request's branch, where `git worktree list` shows it; else check it out,
     in a linked worktree with `--worktree`, in the checkout without. A dirty tree stops the work.
   - Make ordinary commits within the specification, rerun its checks and the repository's, push
     without force, keep the description and its `nestor tasks:` footer true, and report changes.
     The footer follows the `nestor-beta` skill's rule: a
     trailing agent attribution block that the environment adds under it is tolerated, never
     rewritten away.
   - Keep the `**Open question:**` lines and the draft state, unless you are given the user's
     answer: then apply it and mark the pull request ready by the same skill's open-question rule.

An agent that cannot launch a subagent, because its client has none or it is one itself, does
the build and the corrections in this conversation.

### Audit plan and cycles

Parse the request's audit instructions once into two ordered schedules, `spec` and `code` (pull
request). Each schedule is either the default schedule (1 round, plus at most 1 repeat when
corrections changed the approach or behavior) or an explicit list of 0 to N rounds. Each round
holds only the clean `audit` words for that run, or nothing for `audit`'s default.

- **Default versus explicit.** Raw `audit` words or a single model given without a round count
  or sequence keep the default schedule. Only an explicit count (`0`, `1`, `2 audits`, `up to 3
  audits`) or a sequence of models (`<model A> then <model B>`) creates an explicit schedule.
- **Scope.** Instructions naming a phase (`spec` or specification versus `PR`, code, or pull
  request) configure only that phase. The unmentioned phase keeps the default schedule, using
  any global audit words given alongside. Instructions naming no phase, such as raw `audit`
  words (`cli <agent> <model> <effort>`), a count (`2 audits`, `0 audit`, `no audit`), or a
  model sequence (`2 audits: <model A> then <model B>`), apply to both phases.
- **Structural validation.** Before any write, check only that the audit schedule is
  structurally consistent. If a count contradicts the listed models (such as `2 audits` with 3
  models), if two models appear without showing whether they are sequential rounds, or if one
  round states two conflicting agents, models or efforts, ask one short question before any
  write and stop. Never ask a question because a model name is unknown in the current client,
  never check `PATH`, never rewrite a round's words and never stop for an absent CLI: pass
  each round's own clean words as-is to the `audit` skill, which resolves the client, CLI and
  rule 4 fallback itself.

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
  - If no defect was retained, skip any immediately following round that uses the same auditor,
    model, and effort (stopping early when no remaining round uses a different one), and run
    the next round that uses a different auditor, model, or effort.

In both schedules, when the code audit leaves a decision to the user, including any real defect
given to them, however large, first put the pull request back in draft with the question at the
top of its description, by the `nestor-beta` skill's open-question rule; then give it to the
user and stop.

### Specification advisor

When in doubt during specification or specification audit corrections, consult an independent
read-only agent (no file edits, no mutating commands, no Nestor writes) following
`## Model selection`:

- **Default (no advisor model, effort or CLI named).** Consult a native read-only subagent of
  the current client with the calling agent's own model and effort (or stronger model / higher
  effort, never weaker or lower), letting it inherit the model when the client allows it or
  naming the calling agent's model explicitly otherwise.
- **Explicit advisor model, effort or CLI.** Use that exact choice (rule 2): through a native
  read-only subagent when the current client offers the requested model (or no model was named)
  and its subagent mechanism can pass the exact requested version and exact requested effort;
  otherwise delegate to [references/advisor.md](references/advisor.md) (rule 3).
- **CLI consultation or agent without native subagents.** Read
  [references/advisor.md](references/advisor.md) only when a consultation runs through a CLI —
  under rule 3 (when the current client does not offer the requested model, or when its
  subagent mechanism cannot pass the exact requested version or exact requested effort), when
  `cli` or another client is named for the advisor, or when the calling agent cannot launch a
  native subagent (the client has none or the calling agent is already a subagent).
- **Rule 4 fallback and escalation.** If no eligible CLI can run the advisor consultation,
  fall back to a native read-only subagent at the calling agent's own model and effort (or,
  when the calling agent cannot launch a native subagent, to its own client's CLI at its own
  model and effort) and state in one sentence what was requested, what ran instead and why. If
  an agent that cannot launch a native subagent also lacks its own client's CLI, continue the
  specification without an advisor, state so in one sentence, and escalate to the user only on
  a major blockage. If a major blockage still remains unsettled after consulting the advisor,
  ask the user that single decision and stop for their answer.

## Finish

In a few sentences, say what the delivery changes, cite the delivered Task or Plan by Nestor's
item citation rule and give the pull request link, which audit rounds ran (or were skipped)
when customized, any audit points set aside (including those from a triage resumed from an
audit note) and any corrections pushed after the last audit.
End with the next step: review and merge, with `ship` when the target is `main`, the only
branch it handles. For a root Plan with own-git sub-plans, list every sub-plan in
`delivery.assemblyOrder` per [references/sub-plans.md](references/sub-plans.md) without opening
the root PR. If the pull request is in draft for an open question, the next step is the answer
to that question, not the merge. Never merge, wait for CI, publish or deploy.

On the non-code rail, finish as [references/non-code.md](references/non-code.md) says.
