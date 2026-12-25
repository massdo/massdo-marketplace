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

## Nestor plugins are read-only here

The source of truth for the `nestor` and `nestor-beta` plugins is `https://github.com/massdo/nestor-mcp`, in its `plugins/nestor/` and `plugins/nestor-beta/` directories. The following paths in `massdo-marketplace` are published copies and must never be edited directly:

- `plugins/nestor/`
- `plugins/nestor-beta/`
- `nestor-release-provenance.json`

Refuse any request to modify these plugins directly in `massdo-marketplace`. Make the change in `https://github.com/massdo/nestor-mcp`, where `pnpm test:plugins` checks it. Once it is merged there, and only when Dorian asks for a release, publish it from a clean `nestor-mcp` checkout on `main` with:

```bash
pnpm plugin:release <nestor|nestor-beta> <patch|minor|major> --changelog "<text>" --marketplace <massdo-marketplace checkout>
```

The command writes the version, the hash and the changelog, updates the installers, the release history and the provenance, and commits on a `publish-<name>-<version>` branch. It never pushes: open the pull request here afterwards.

## Hooks, merges, and bypass rules

- Never bypass commit hooks with `git commit --no-verify`.
- Never pass `THOTH_PLUGIN_RELEASE=1` manually; that environment variable is reserved for `npm run plugin:release -- --commit` run from `massdo/thoth`.
- Never pass `NESTOR_PLUGIN_RELEASE=1` manually; that environment variable is reserved for `pnpm plugin:release` run from `massdo/nestor-mcp`. Neither variable unlocks the paths of the other product.
- Merging `main` into a working branch (`git merge`) remains allowed without either variable as long as every modified protected Thoth or Nestor path in the index matches one of the `MERGE_HEAD` commits verbatim (same mode and object ID). Any merge that edits a protected path, as well as `git merge --squash`, `git cherry-pick`, and `git revert` touching protected paths, is blocked.
- Because CI executes the validation scripts from the pull request itself, branch protection and `CODEOWNERS` over `scripts/`, `.githooks/`, `.github/`, and the protected Thoth and Nestor paths complement these local and CI checks against tampering.
