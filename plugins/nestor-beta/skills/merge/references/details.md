# Details of the pull requests

1. **Header.** One line: the repository and the number of PRs in each state.
2. **One block per PR or own-git plan tree**, ready ones first, then blocked, then out of
   selection. An own-git plan tree targeting `main` (`references/plan-assembly.md`) renders as one
   candidate block showing the root Plan, its assembly order, and each leaf sub-plan PR's status,
   audit clearance, and any blocker (which blocks the entire tree); a non-`main` PR that belongs
   to such a tree is listed inside its tree rather than as out of selection. The title carries
   the link and says what the PR does in plain words, drawn from the diff and the Nestor items, not
   a translation of its title. Then four lines:
   - **What it changes:** the effect for the user or the product, in one sentence.
   - **State:** with the cause and the action needed when it is not ready.
   - **Risk:** with its reason in one sentence.
   - **Task:** the items of its footer, cited with Nestor's item citation rule, with the review to
     accept or the obstacle of each one, or the missing footer and the decision it needs.
3. **End.** **If I merge**: what the merges start automatically — CI, a release, a deployment, or
   nothing published — plus eligible merged branches and linked worktrees scheduled for cleanup
   (`references/cleanup.md`). **Next**: any remaining manual step such as `release` or `deploy`,
   named without running it. Local work — name the worktrees that hold some, count the clean
   ones — in one sentence when it matters. Then the same proposed action block.

SHAs, check names, GitHub states, protections, refusals and sources (file and line) appear only when
the user asks again or when they block a PR, and then in plain words.

## Risk

What an error in this change would cost, in words, never a number. A PR that is not ready still
gets one.

- **Low:** complete, favorable evidence on a targeted change.
- **Medium:** evidence missing or inconclusive, such as no CI, thin coverage, unknown rules on `main`
  or unknown mergeability. Checks you observed yourself, local or optional, can supply it.
- **High:** a broad or sensitive change — a workflow, a release, authentication, payments, server
  configuration, a data migration — with weak coverage, or a diff that contradicts its description.

These are anchors, not a formula. No CI is a coverage limit, not a failed check. A low risk replaces
no check, protection or agreement.

## Example

```text
REPO: 1 PR ready to merge, 2 blocked, 1 out of selection

**[#12](https://github.com/OWNER/REPO/pull/12) — Export the journal as a CSV file**
- What it changes: users can download all their entries as a spreadsheet.
- State: ready. The tests pass and nothing conflicts with main.
- Risk: low. A targeted change: 120 lines of code and 300 lines of tests.
- Task: `brown_turtle (CSV export)`

**[#18](https://github.com/OWNER/REPO/pull/18) — Retry failed uploads automatically**
- What it changes: an upload cut off by the network resumes by itself instead of failing.
- State: blocked. The code is ready, but its footer names `gray_xerinae`, which Nestor does not know: remove it before merging.
- Risk: low. Tests cover the retry, and the change stays inside the upload module.
- Task: `copper_manatee (upload retry)`; `gray_xerinae` is unknown.

**[#17](https://github.com/OWNER/REPO/pull/17) — Refresh stale search results**
- What it changes: search results update as soon as an entry changes.
- State: blocked. GitHub refuses to show this account the rules that protect main: a repository admin has to share them or grant read access.
- Risk: medium. The rules for merging into main are unknown.
- Task: `amber_lynx (search cache)`

**[#15](https://github.com/OWNER/REPO/pull/15) — Document the CSV export**
- What it changes: the user guide explains the export that #12 adds.
- State: out of selection. It targets the `feature/export` branch, not main, and needs #12 first.
- Risk: medium. Its diff was made against another branch, so how it would land on main is unknown.
- Task: `brown_turtle (CSV export)`

If I merge: the tests run again on main; nothing is published or deployed.

Next: run `release` or `deploy` afterwards if the repository documents them.

Local work: two commits in the `docs-draft` worktree are on no remote branch yet.
```
