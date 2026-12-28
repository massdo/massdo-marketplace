# Code rail execution details

Read this reference when running steps 1–4 of the code rail in `SKILL.md`. It holds the
procedural detail for starting-point routing, specification handoff, build subagent
invocation, code-audit fixes, and post-delivery corrections.

## Starting-point details

- **Standalone Task:** not started, not reserved, no branch or PR -> step 1 if ordinary or
  unapproved, else step 2 (even if already audited). Completed, not reserved, open PR
  (including `Staging verification pending` draft without `**Open question:**`) -> step 4
  (with `fix: <defect>`, fix first then audit; if `MERGED`, create a new code item via
  `spec`; for a behavior change on a standalone Task, create a new code Task via `spec`).
  Other states (`building`, `blocked`, `need_review`, reserved, `cancelled`) -> stop.
- **Flat or legacy root Plan:** not reserved, no branch or PR, no member started/closed ->
  step 1 if unapproved or empty, else step 2. Partially completed with open PR (not
  reserved, at least one `completed`, rest `todo` or `ready_to_build`) -> step 1 if Plan or
  any remaining Task is `todo`, else step 2 (`build` constructs only remaining Tasks into
  the same PR). All Tasks `completed`, not reserved, open PR -> step 4 (or `spec` if
  `MERGED`). Other states -> stop.
- **Target & checkout pre-check:** outside step 4, default target is `main` (never ask to
  confirm `main`); ask only on conflict between an explicit target and a different recorded
  `git.targetBranch`. In a linked worktree or on the target branch without `--worktree`,
  fetch `origin/<target>` and fast-forward (`git merge --ff-only`) when clean; stop only on
  a dirty tree, diverged branch, or fetch failure.

## Step 1: Specification handoff

Check the item's business intent against the repository (its docs, glossary, ADRs, and
code), then run `spec` on the reference and answer its interview questions yourself using
the repository and the specification advisor (`SKILL.md`). Escalate to the user only on a
major blockage (an unsettled business, product, risk, or cost decision that neither the
item, the repository, nor the advisor can settle).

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
worktree path. Add nothing else: what the build lacks belongs in the specification. Because
the subagent is invoked by `deliver` (not directly by the user), it MUST NOT display a
parameter frame.

If the build subagent returns anything other than a delivery (refusal, blockage, requested
review, or question), relay it to the user and stop there. After the user's answer,
continue that same subagent — the only holder of its reservation's proof — and never
launch a second build. If it can no longer be continued, say so.

## Step 4: Code-audit and post-delivery correction subagent

When code-audit defects are retained, or when delivering a `fix: <observed defect>`
correction on a completed item with an open PR, launch a fresh subagent given the
reference, the pull request link, the defects to fix, `--worktree` if given, the worktree
path if known, and these rules:

- Do not run `build` (which stops on a completed Task or Plan), write nothing in Nestor,
  and never display a parameter frame (chained `audit` runs and subagents launched by
  `deliver` suppress their parameter frame).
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
