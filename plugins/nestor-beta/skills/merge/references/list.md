# List mode

`merge list` answers with the block of every open PR, in the format, order and risk scale of
`details.md`, then the open closures, and nothing else: no workflow header, end of report, proposed
action, question or progress narration. On a direct user launch of `merge list` only, emit the
launch parameter frame alone (with no workflow header) before the PR blocks; suppress the frame
whenever `merge list` is called by `ship list` or another skill or agent. No open PR: say only that,
then the open closures. If the repository, the authentication or `main` cannot be resolved, or the
target is ambiguous, give one concise error and stop, without asking.

Put unknown data in the PR's State or Risk in plain words: local coverage limits, an unverified
footer, a non-conforming title or footer, a check that was not run.

## Read-only substitutions

Only GitHub queries, Nestor reads and local inspection. Never fetch, check out, create or remove a
worktree, write a file, run a build, a test or a local CI, launch a workflow, or change anything
remote.

- **Baseline:** GitHub's own SHA of `main`; no local remote-tracking ref is needed.
- **Files:** `gh api --method GET "repos/OWNER/REPO/contents/PATH?ref=SHA"`, decoding the content,
  or `git show SHA:PATH` when the object is already local. Do not fetch a missing object.
- **Checks:** existing CI results and logs. A validation nobody ran is a coverage limit.
- **Local work:** only the worktrees on a PR's head branch, with
  `GIT_OPTIONAL_LOCKS=0 git -C <path> status --porcelain=v1 --branch`, so that the index is not
  refreshed. Compare with the live head from
  `git ls-remote <head-repository-url> refs/heads/BRANCH`, a fork's own repository included, and
  only when that object is local. Cached remote refs prove nothing: otherwise the push state is
  unknown, in State.
- **Post-merge effects:** look only at a workflow, release or deployment file that a PR changes, for
  its risk.
- **Open closures:** Read the open closures and write nothing
  ([the delivery closure](../../nestor-beta/references/delivery-closure.md), section 2). After the
  blocks, or alone when no PR is open, add one line per Task that still waits for its closing, with
  its PR.
- **Own-git plan trees:** discover trees targeting `main` through Nestor (`get_project`,
  `get_item`, `manage_build(operation: "delivery")`, and `get_relations` + `get_item` for
  `## deliver audit cleared` or legacy `## deliver-task audit cleared`). Check prerequisite ancestry via the GitHub Compare API
  (`gh api "repos/OWNER/REPO/compare/<P_head>...<S_head>"`) or already-local Git objects without
  fetching; report unknown in State when objects are missing. Never run a temporary worktree
  assembly trial in `list`: note that assembly mergeability with `main` is untested in read-only
  mode.
