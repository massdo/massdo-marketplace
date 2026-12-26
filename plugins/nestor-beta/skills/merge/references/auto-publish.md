# Automatic post-merge inspection

`merge` never runs a separate `release` or `deploy` step. This reference establishes only what a
merge into `main` triggers by itself, so the user sees it before agreeing.

## Establish what a merge triggers — before proposing it

Read the agent and contributor files, `README.md`, the scripts of `package.json` and `Makefile`, the
publishing or deployment configuration, and `.github/workflows/*.yml` and `*.yaml`, where they will
act: on the remote `main` (`git show REMOTE/main:<path>`) and, for each workflow, release or
deployment file that a selected PR adds, edits or deletes, in that PR
(`git fetch REMOTE pull/N/head`, then `git show <headRefOid>:<path>`): once merged, that is what
`main` runs. `gh workflow list --repo OWNER/REPO --all` says which workflows are active.

Follow the chain: trigger, conditions (branch, tag and path filters, `if`, `needs`, version guards,
environments and their approvals), steps, the scripts and reusable workflows they call, real effect.
Name the secrets and approvals, never their values. Conclude with one of: a tag, a GitHub Release, a
package, a version notification, a deployment, nothing. A name with `release`, `publish` or `deploy`
in it is a hint, not a finding. Keep the file and line behind each conclusion for when the user
asks. What you cannot establish stays uncertain: say so, never guess, and never run a publishing or
deployment command to find out.

## How `merge` acts on what it finds

- **Automatic after a merge:** announce it on the `⚠` line before the agreement, then watch the
  triggered workflow in section 5 and record it in `autoTriggeredRuns` tagged with its real `effect`
  (`deploy` vs `release`) and target `component` (when the repository distinguishes components) —
  never classify plain post-merge CI test runs as production deployments.
- **Automatic deployment and blocking gates:** when a merge triggers a deployment automatically,
  inspect the PR diff for the four blocking gates — data changes or database migrations, payment
  changes, server configuration changes, or steps reserved for a human. Outside `yolo`, highlight
  them before agreement; in `yolo`, leave any such PR out of the batch without asking and report the
  exact gate (see `references/yolo.md`).
- **Manual steps after merge (tag push, `workflow_dispatch`, release or deployment command):** never
  launch or prepare them in `merge`. When called alone, mention only that `release` or `deploy`
  remains afterwards. When `called by ship`, leave them to `ship`.
- **Uncertain automatic effect:** report what is unclear before merging; never treat an unknown
  post-merge workflow as harmless.

## Notes never carry the Nestor footer

An automatic post-merge procedure that reuses PR descriptions in published notes must drop the
`nestor tasks:` line and any trailing agent attribution block after it. When it does not, the
proposed action is the correction of the procedure, never of the PR, whose footer is the only link
to its tasks; block the merge before any footer leaks. Filtering you cannot establish leaves the
procedure uncertain and blocks the merge.
