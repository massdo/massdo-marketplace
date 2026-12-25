# The Nestor plugins are published copies

Dorian decided on 2026-12-25 that this repository is only the marketplace and must not hold the logic of the Nestor plugins. A change that touched both the journal server and a plugin needed two repositories, two agent contexts and a captured copy of the server's tool catalogue. The sources of `nestor` and `nestor-beta` now live in `https://github.com/massdo/nestor-mcp`, next to the server, on the model already used for Thoth ([0046](0046-thoth-artifacts-are-release-only.md)). `plugins/nestor/**`, `plugins/nestor-beta/**` and `nestor-release-provenance.json` are read-only here.

A release is made on Dorian's request with `pnpm plugin:release`, run from `massdo/nestor-mcp`. A merge there publishes nothing. The sources carry no version: the command writes the version, the hash and the changelog in the published copy.

`nestor-release-provenance.json` records, for each of the two plugins, the published `version`, the `sourceCommit` of `massdo/nestor-mcp` and the `fingerprint` of the published directory. It sits at the repository root because a file inside the plugin would change its own fingerprint. The initial provenance was written by the command, without a new version.

`scripts/validate.py` refuses a provenance that is missing, malformed or different from the published copy. The fingerprint uses the algorithm of Thoth on every file that Git sees in the directory. Unlike for Thoth, the manifests of the other ecosystems (`.antigravity-plugin`, `.codex-plugin`, `.cursor-plugin`, `.kimi-plugin`) are part of it; any other hidden root entry, a symlink, a non-ASCII path or a system file is refused rather than ignored. Against a baseline, changed files need a new version and a new source commit, and an unchanged version needs an unchanged entry. A copy that still holds the fixed version or hash of the sources is refused.

`scripts/check-commit.sh` runs one lock for Thoth and one for Nestor, from the staged index. Both use `check_commit_lock`, which receives the protected paths, the release variable and the message. That function stays in `scripts/thoth_provenance.py`: an existing Thoth test commits from a repository that holds a fixed list of scripts, and a separate module would be missing there. `NESTOR_PLUGIN_RELEASE=1` opens the Nestor lock only, and `THOTH_PLUGIN_RELEASE=1` the Thoth lock only.

The tests of the content of the plugins left with the sources (see the notes in [0005](0005-journal-plugins-declare-a-prefixed-hash.md), [0016](0016-nestor-examples-are-executable-shapes.md), [0017](0017-antipatterns-live-in-the-skill-body.md) and [0043](0043-contract-tests-check-documented-shapes.md)). What serves distribution stays here: the catalogs, the installers and their setup pages, the generic checks of the manifests and releases, `plugin-release-history.json`, the notification to the journal server and the tags.

Code:

- `AGENTS.md`
- `scripts/nestor_provenance.py`
- `scripts/thoth_provenance.py`: `CommitLock`, `check_commit_lock`
- `scripts/check-commit.sh`
- `scripts/validate.py`
- `tests/test_validation.py`
