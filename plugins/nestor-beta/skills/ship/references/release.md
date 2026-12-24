# Release procedure

## Establish what a merge triggers — before proposing it

Read the agent and contributor files, `README.md`, the scripts of `package.json` and `Makefile`, the
publishing configuration, and `.github/workflows/*.yml` and `*.yaml`, where they will act: on the
remote `main` (`git show REMOTE/main:<path>`) and, for each workflow or release file that a selected
PR adds, edits or deletes, in that PR (`git fetch REMOTE pull/N/head`, then
`git show <headRefOid>:<path>`): once merged, that is what `main` runs.
`gh workflow list --repo OWNER/REPO --all` says which workflows are active.

Follow the chain: trigger, conditions (branch, tag and path filters, `if`, `needs`, version guards,
environments and their approvals), steps, the scripts and reusable workflows they call, real effect.
Name the secrets and approvals, never their values. Conclude with one of: a tag, a GitHub Release, a
package, a version notification, a deployment, nothing. A name with `release` or `publish` in it is a
hint, not a finding. Keep the file and line behind each conclusion for when the user asks. What you
cannot establish stays uncertain: say so, publish nothing on a guess, and never run a publishing
command to find out.

## Act on the procedure found

- **Automatic after a merge:** announce it on the ⚠ line before the agreement, then follow the
  workflow and check what it did.
- **On a tag push:** after the merges and their validation, prepare the version, the exact tag, the
  notes and the documented command. Ask before creating or pushing the tag.
- **Manual workflow (`workflow_dispatch`):** prepare the workflow, the ref and the exact inputs, then
  propose launching it.
- **Documented command or script:** understand its effects and prerequisites, prepare it, then
  propose running it.
- **`release: published`:** this says what follows a release, not who creates it. Find what does;
  until then the procedure is uncertain.
- **None, several that contradict each other, or an unreachable dependency:** report the decision that
  is missing. Do not invent or install a release mechanism.

## Notes never carry the Nestor footer

A procedure that reuses PR descriptions in what it publishes must drop the `nestor tasks:` line and
any trailing agent attribution block after it. When it does not, the proposed action is the
correction of the procedure, never of the PR, whose footer is the only link to its tasks; trigger no
merge or release that would publish the footer before that correction is agreed and in place.
Filtering you cannot establish leaves the procedure uncertain.

## Release, once `main` is checked

1. **Look first** for an existing tag, release or package version, and which commit it points at. One
   that points somewhere unexpected is reported, never moved, deleted or recreated.
2. **Propose** the release as the proposed action block, what it publishes on the ⚠ line; keep the
   commit, the notes, the assets and the exact documented command ready for when the user asks.
   Needed edits first — a version bump, a changelog, a release PR — are prepared here, and opening or
   pushing them needs its own agreement. Never create a tag that disagrees with the versions the
   repository declares. `gh release create <tag> --repo OWNER/REPO` creates a missing tag by itself:
   add `--verify-tag` when it must already exist.
3. **Follow what started**, then confirm the commit, the tag and the URL:
   `gh release view <tag> --repo OWNER/REPO --json url,tagName,targetCommitish,isDraft` for a release,
   `git ls-remote --tags REMOTE <tag> '<tag>^{}'` for a tag (an annotated tag shows its own object,
   then its commit), the registry page for a package. Check that the published notes carry no Nestor
   footer, and report one that got through.
4. **No release expected:** report only the merges and validations you confirmed.
