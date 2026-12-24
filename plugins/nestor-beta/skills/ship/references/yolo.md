# Yolo

`yolo` is the user's agreement, given in advance, to everything up to the merge. Ask no question,
propose no action and wait for no answer: decide with the rules below, then give one report.

## What it covers

Every ready PR goes into one grouped PR, as `grouped-merge.md` builds it. With a single ready PR, or when
a group is not possible, merge one by one. A grouped PR that ship already opened is merged when it still
holds every original head and its CI did not fail, else closed and replaced. `yolo` covers the title and
footer corrections listed below, conflict-free updates of a branch behind `main`, the group branch and
its PR, launching the CI, the merges, the publication that a merge starts by itself, and closing a failed
or outdated grouped PR that ship opened, with its branch.

It never covers `--admin`, a force-push, solving a conflict, changing a PR's code, a merge through the
GitHub API, or a separate release step: a tag, a manual workflow, a publishing command.

**Method, one by one:** the documented one, else a merge commit, else the only one allowed, else stop.

## Corrections allowed

Only these, and the PR is verified again afterwards: remove a Nestor id or slug from the title,
translate the title into the repository's language, put the footer back in its exact format on the last
line, remove a repeated slug, restore the slugs a grouped delivery lost. Any other defect, such as a slug
that Nestor does not know or that the diff does not serve, leaves the PR out.

## What would have been a question

- **Leave the PR out, and report why:** not ready, draft, review missing, unpushed commits on its head
  branch, a conflict, or a head in a fork (`headRepository` is not `OWNER/REPO`): anyone can open one on
  a public repository.
- **Merge it, and report it:** no footer, a footer that Nestor could not confirm (unreachable, or no
  project of that name), uncommitted local changes, a PR that changes the merge command or the CI
  scripts.
- **Stop, merge nothing more, and report why:** ambiguous repository, contradictory merge instructions, a
  merge reserved for a human, a procedure that would publish the Nestor footer, or `gh pr merge` that
  cannot run here.

## When a PR blocks the group

Leave it out and go on with the others. A conflict found while trying the merges, before the grouped PR
exists, simply leaves the PR out. Once the grouped PR is open, an original that changed or a failed CI,
local or on GitHub, allows **one rebuild**: close that grouped PR, delete its branch, and build a new
group without the PR at fault, on a new branch and a new PR; when a single PR is left, merge it alone
instead. A second failure, or a failure you cannot attribute to one PR, stops ship: nothing is merged,
the last grouped PR stays open, and the report says so. One by one, a PR that fails is left out and the
next one goes on.

## Report

After section 5, or as soon as ship stops, a few lines and no question: the merged PRs with their links,
the grouped PR, the PRs left out with their reason, what was merged with a reservation, what the merge
published and its result, and the release step that remains, if any, without running it.
