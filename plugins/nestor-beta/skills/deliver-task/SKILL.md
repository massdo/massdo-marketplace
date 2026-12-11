---
name: deliver-task
description: "Deliver one existing Nestor Task outside any Plan or one root Plan. A code Task, a root Plan or an ordinary Task whose deliverable is a pull request goes from its specification (conducted with an advisor, escalating to the user only on a major blockage) to an open, audited pull request targeting main by default, by chaining the spec, audit, build and audit skills; if specification reorganises a standalone Task into a root Plan, the chain continues on that Plan. Any other ordinary Task takes the non-code rail: frame it, prepare drafts with a source for each element, show the result and act only after a human's go. Use when the user or an agent asks to deliver a Task or root Plan given by its id or slug, or to take it through spec, build and audits in one go; an agent invokes it on its own with the same arguments, and only major blockages go to whoever asked. Do not use for a Task attached to a Plan, a sub-plan, only one of these steps, or to merge a pull request."
argument-hint: "<plan-or-task-id-or-slug> [target:<branch>] [--worktree] [audit words]"
---

# Nestor Deliver Task

Take one Task outside any Plan or one root Plan to an open, audited pull request by running
the `spec`, `audit` and `build` skills of this plugin. Each keeps its own rules; this file
only chains them.

## Identify the plugin version

Pass `{ "version_hash": "25a8ceeebb7a7a3f2" }` on every Nestor MCP call.

## Invocation

`/nestor-beta:deliver-task <id-or-slug> [target:<branch>] [--worktree] [audit words]`;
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
Read the rest by meaning, not by position: `target:<branch>`,
`prod` (an alias for `main`), or a target branch stated in plain words in the request (for
example asking to target another branch instead of `main`) sets the target branch;
`--worktree` is for the build; audit words such as `cli codex astra high` go unchanged to
both audits (never pass plain-language target instructions to `audit`). Without audit words,
`audit` applies its own default.

The reference must be a Task, code or ordinary, outside any Plan, or a root Plan (a Plan with
no `parentPlanId`). Before any write, refuse a Task attached to a Plan, a sub-plan or any other
item, in one sentence that points to `spec`, `audit` and `build` (or to the root Plan).

## Choose the rail

Read the item in Nestor with `get_item`, then choose its rail by one criterion: Is the
final deliverable a change in a Git repository, delivered by a pull request? If so, the item
takes the code rail, the rest of this file; otherwise, it takes the non-code rail.

A code Task or a root Plan takes the code rail without a question. Classify an ordinary Task
from its title and body; `target:<branch>`, `prod`, `--worktree` or a target branch named in
the request signal the code rail. Below 95% certainty, ask the user a single question before
any write, since the conversion to a code Task cannot be undone.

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
- Completed, with its pull request open: step 4.
- Any other state, such as building, blocked, in review or cancelled: say so and stop.

For a root Plan:

- Not reserved, with no work branch or pull request recorded, and no member started, completed,
  blocked, in review, cancelled, archived or trashed: step 1 if the Plan or any member is not
  approved, or if it has no code Tasks yet, else step 2, even if already audited.
- With at least one code Task, all of its code Tasks completed, not reserved, and its pull
  request open: step 4.
- Any other state, such as partially completed, building, blocked, in review, cancelled or
  reserved: say so and stop.

Never take over another execution's reservation.

Before the first step, resolve what the chain needs and proceed directly without asking the
user unless blocked:

- Target branch, unless starting at step 4: `main` by default — never ask to confirm `main`.
  Use an explicit target from the user (`target:<branch>`, `prod` for `main`, or a branch
  stated in plain words in the request), else the recorded `git.targetBranch`, else `main`.
  Only if an explicit target differs from a different recorded `git.targetBranch` that the
  request did not explicitly override, ask which to keep before any work.
- Audit words: check them with the mode file of the `audit` skill. An agent that cannot launch
  a subagent needs the word `cli`: ask for it when it is missing.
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
2. **Specification audit**, in this conversation. First, if `git.targetBranch` is missing or
   differs from the resolved target, record that target with `update_item`, resending the other
   `git` fields, since the patch replaces them all; the approval stands. Then run `audit` with
   the reference and the audit words. Correct the retained defects by running `spec` again on
   the same reference: it reads the linked audit note, saves and approves. Answer its questions
   yourself from the report, the repository and, when needed, the advisor; ask the user only on
   a major blockage. If a correction `spec` reorganises a standalone Task into a new root Plan,
   replace the reference with that new root Plan's slug and ensure its `git.targetBranch`
   matches the resolved target.
3. **Build**, in a new subagent of the client, which starts from the approved specification
   alone. Its prompt explicitly asks it to run `build` with the reference, the resolved
   `target:<branch>` (`target:main` by default) and `--worktree` if given, and to return the
   pull request and the worktree path. Add nothing else: what the build lacks belongs in the
   specification. If it returns anything but a delivery (refusal, blockage, requested review,
   question), relay it to the user and stop there. After the answer, continue that same
   subagent, the only holder of its reservation's proof; never launch a second build. If it can
   no longer be continued, say so.
4. **Code audit**, in this conversation: run `audit` with the same reference and words; it reads
   the code by itself, since the pull request is delivered. Sort its points here, then have a
   new subagent correct only the retained defects, given the reference, the pull request link,
   those defects, `--worktree` if given, the worktree path if known, and these rules:
   - Do not run `build`, which stops on a completed Task or Plan, and write nothing in Nestor.
   - Work on the pull request's branch, where `git worktree list` shows it; else check it out,
     in a linked worktree with `--worktree`, in the checkout without. A dirty tree stops the work.
   - Make ordinary commits within the specification, rerun its checks and the repository's, push
     without force, keep the description and its `nestor tasks:` footer true, and report changes.

An agent that cannot launch a subagent, because its client has none or it is one itself, does
the build and the corrections in this conversation.

### Specification advisor

Use the client's native advisor capability first; never require a CLI when a native advisor
works:

- If the client exposes a native `advisor` tool (such as Claude Code), use it directly.
- In Antigravity, this skill explicitly authorises calling `swarm` for the specification
  advisor: inspect available models with `swarm` (`action: "models"`, `all: true`), then add
  one read-only advisor worker (`workspace: "inherit"`, no file edits, no Nestor writes). Pin
  it to a Claude Fable model if the account's Antigravity models include one; otherwise pin it
  to `claude-opus-5-5-high`. Kill the worker once specification and its audit corrections
  finish, or on stop.
- In another client with native subagents, consult a read-only subagent of that client.
- **Second opinion or inconclusive answer**: if the primary advisor is unavailable, gives an
  inconclusive answer, or a second opinion is needed before deciding or escalating, consult
  Codex CLI with `gpt-6.2-astra` at `high` (read-only and isolated, using the Codex command in
  the CLI mode file of the `audit` skill, when `codex` is on `PATH`). If that still leaves a
  major blockage unsettled, ask the user that single decision and stop for their answer.

For both audits, check every point against the repository. Retain the real defects of normal
operation (wrong result, loss, inconsistent state, regression, unmet criterion, decision left to
the build) and set the others aside with their reason. Repeat the audit only once, and only if
the corrections changed the approach or the behavior, not for a local touch-up. A real defect
left after this second audit is corrected if a local touch-up is enough; otherwise, give it to
the user and stop. A failed audit stops the chain: it never counts as an audit without defects.

## Finish

In a few sentences, say what the delivery changes, cite the delivered Task or Plan by Nestor's
item citation rule and give the pull request link, any audit points set aside and any
corrections pushed after the last audit. End with the next step: review and merge, with `ship`
when the target is `main`, the only branch it handles. Never merge, wait for CI, publish or
deploy.

On the non-code rail, finish as [references/non-code.md](references/non-code.md) says.
