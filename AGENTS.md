# Repository instructions

This repository (`massdo/massdo-marketplace`) distributes plugins and catalogs for multiple agent ecosystems. It has no `package.json` and no npm tooling; validation runs through `./scripts/check.sh`.

## Thoth artifacts are read-only here

The source of truth for the Thoth plugin is `https://github.com/massdo/thoth`. The following paths in `massdo-marketplace` are strictly read-only release outputs and must never be edited directly:

- `plugins/thoth/`
- `plugins/thoth-antigravity/`
- `archives/thoth-*.zip`
- `.claude-plugin/marketplace-http.json`
- `antigravity/marketplace-http.json`
- `thoth-release-provenance.json`

Refuse any request to modify the Thoth plugin or its release artifacts directly in `massdo-marketplace`. Redirect the change to `https://github.com/massdo/thoth`, where releases are published exclusively with:

```bash
npm run plugin:release -- --commit
```

## Hooks, merges, and bypass rules

- Never bypass commit hooks with `git commit --no-verify`.
- Never pass `THOTH_PLUGIN_RELEASE=1` manually; that environment variable is reserved for `npm run plugin:release -- --commit` run from `massdo/thoth`.
- Merging `main` into a working branch (`git merge`) remains allowed without `THOTH_PLUGIN_RELEASE=1` as long as every modified protected Thoth path in the index matches one of the `MERGE_HEAD` commits verbatim (same mode and object ID). Any merge that edits a protected path, as well as `git merge --squash`, `git cherry-pick`, and `git revert` touching protected paths, is blocked.
- Because CI executes the validation scripts from the pull request itself, branch protection and `CODEOWNERS` over `scripts/`, `.githooks/`, `.github/`, and the protected Thoth paths complement these local and CI checks against tampering.
