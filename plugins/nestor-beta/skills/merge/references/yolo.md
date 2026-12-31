# Yolo

`yolo` is the user's agreement, given in advance, to everything up to the merge. Ask no question,
propose no action and wait for no answer: decide with the rules below, then give one report. On a
direct user launch of `merge yolo` (never when `called by ship` or invoked by another skill or
agent), emit the launch parameter frame immediately above the `MERGE WORKFLOW` title line alone in
the first message, then proceed without asking or waiting.

`yolo` changes nothing in the choice of [the pull request selection](../../nestor-beta/references/pull-request-selection.md).
Except for an exact designation, send one message with the `Chosen` and `Added` lines of its section 7
before the first remote change, then go on.

## What it covers

Every ready PR of the choice, needed ones included, goes into one grouped PR, as `grouped-merge.md`
builds it. With a single ready PR, or when a group is not possible, merge one by one. An existing
grouped PR (`merge/group-…` or legacy `ship/group-…`, verified by branch prefix, `#N` references and
Git ancestry) is merged when it still holds every original head and its CI did not fail, else closed
and replaced; one that holds a PR neither chosen nor needed follows section 6 of the selection.
`yolo` covers the title and footer corrections listed below, conflict-free updates of a branch
behind `main`, the announced change of base of a stacked PR, bottom-up assembly of ready own-git
plan trees (`references/plan-assembly.md`), the group branch and its PR, launching the CI, the
merges, the closing of the Tasks that they deliver, with their follow-up Tasks ([the delivery
closure](../../nestor-beta/references/delivery-closure.md)), post-merge cleanup of eligible merged
branches and linked worktrees (`references/cleanup.md`), the publication or code-only deployment
that a merge starts by itself, and closing a failed or outdated grouped PR, with its branch.

It never covers `--admin`, a force-push, solving a conflict, changing a PR's code, a merge through
the GitHub API, a separate `release` or `deploy` step (a tag, a manual workflow, a publishing or
deployment command), or an auto-deployed change touching the four blocking gates. Nor does it free a
reserved review (section 3 of the delivery closure).

**Method, one by one:** the documented one, else a merge commit, else the only one allowed, else
stop.

## Corrections allowed

Only these, and the PR is verified again afterwards: remove a Nestor id or slug from the title,
translate the title into the repository's language, put the footer back in its exact format on the
last line, remove a repeated slug, restore the slugs a grouped delivery lost. Any other defect, such
as a slug that Nestor does not know or that the diff does not serve, leaves the PR out.

## What would have been a question

- **Leave the PR out, and report why:** not ready, doubtful, draft, review missing, unpushed commits
  on its head branch, a conflict, a head in a fork (`headRepository` is not `OWNER/REPO`: anyone can
  open one on a public repository), a PR that section 3 of
  [the delivery closure](../../nestor-beta/references/delivery-closure.md) holds (a Task that waits
  for an acceptance or a decision, missing code, an obstacle), a PR whose footer Nestor could not
  confirm (unreachable, or no project of that name), an own-git plan tree where any sub-plan fails
  a readiness check of `references/plan-assembly.md` (leave the **entire** tree out of the batch
  without asking a question and continue with unrelated ready PRs), or a PR whose merge would
  automatically trigger a deployment touching any of the four blocking gates — data changes or
  database migrations, payment changes, server configuration changes, or a step reserved for a
  human. Leave any such PR or plan tree out of the batch without asking a question, proceed with
  the remaining ready PRs outside the gates that do not depend on it, and name the exact gate, tree
  blocker, Task or obstacle, and the review expected from the person, in `leftOutPrs` and the
  final report.
- **Merge it, and report it:** no footer, uncommitted local changes, a PR that changes the merge
  command or the CI scripts. Record each in `mergedWithReservation`.
- **Stop, merge nothing more, and report why:** ambiguous repository, contradictory merge
  instructions, a merge reserved for a human, a procedure that would publish the Nestor footer, a
  merge still pending in a queue, or `gh pr merge` that cannot run here. When `called by ship`, any
  stop condition here halts the chain too.

## When a PR blocks the group

Leave it out, with the ones that section 4 of the selection then keeps open, and go on with the
others. A conflict found while trying the merges, before the grouped PR exists, simply leaves the PR
out. Once the grouped PR is open, an original that changed or a failed CI, local or on GitHub,
allows **one rebuild**: close that grouped PR, delete its branch, and build a new group without the
PR at fault, on a new branch and a new PR; when a single PR is left, merge it alone instead. A
second failure, or a failure you cannot attribute to one PR, stops merge: nothing is merged, the
last grouped PR stays open, and the report says so. One by one, a PR that fails is left out and the
next one goes on.

## Report

After section 5, or as soon as merge stops, a few lines and no question: the merged PRs with their
links, the grouped PR, the PRs or plan trees left out with their reason (including the exact
blocking gate when an auto-deploy gate excluded a PR), the open PRs that were not chosen, what was
merged with a reservation, cleaned and kept worktrees or branches (`references/cleanup.md`), what
the merge triggered automatically
and its result, the closed Tasks, follow-up Tasks and unconfirmed closures as section 5 of `SKILL.md`
says, and any `release` or `deploy` step that remains without running it.
When `called by ship`, return `{ baselineMainSha, mergedPrs, mergedWithReservation, leftOutPrs, autoTriggeredRuns, closedTasks, followUpTasks, unconfirmedClosures }`
unless a stop condition halted merge; `ship` then decides by its own rules whether it goes on.
