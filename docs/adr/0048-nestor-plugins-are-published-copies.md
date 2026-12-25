# The Nestor plugins are published copies

Dorian decided on 2026-12-25 that this repository is only the marketplace and must not hold the logic of the Nestor plugins. A change that touched both the journal server and a plugin needed two repositories, two agent contexts and a captured copy of the server's tool catalogue. The sources of `nestor` and `nestor-beta` now live in `https://github.com/massdo/nestor-mcp`, next to the server, on the model already used for Thoth ([0046](0046-thoth-artifacts-are-release-only.md)). `plugins/nestor/**`, `plugins/nestor-beta/**` and `nestor-release-provenance.json` are read-only here.

A release is made on Dorian's request with `pnpm plugin:release`, run from `massdo/nestor-mcp`. A merge there publishes nothing. The sources carry no version: the command writes the version, the hash and the changelog in the published copy.

`nestor-release-provenance.json` records, for each of the two plugins, the published `version`, the `sourceCommit` of `massdo/nestor-mcp` and the `fingerprint` of the published directory. It sits at the repository root because a file inside the plugin would change its own fingerprint. The initial provenance was written by the command, without a new version.

`scripts/validate.py` refuses a provenance that is missing (whenever either `plugins/nestor` or `plugins/nestor-beta` exists on disk, even without `--baseline`, or if deleted after existing in the baseline), malformed or different from the published copy. The fingerprint uses the algorithm of Thoth on every file that Git sees in the directory (`git ls-files --cached --others --exclude-standard`), so gitignored type declarations (`plugins/*/.claude-plugin/types/`) written locally by Claude Code remain tolerated. Unlike for Thoth, the manifests of the other ecosystems (`.antigravity-plugin`, `.codex-plugin`, `.cursor-plugin`, `.kimi-plugin`) are part of the fingerprint; any other hidden root entry, a symlink or non-regular file, a non-ASCII path or a system/Git file (`.git`, `.DS_Store`, `Thumbs.db`, `desktop.ini`, `._*`) is refused rather than ignored. Against a baseline, non-canonical casing on protected paths is refused, versions cannot downgrade, changed files need both a new version and a new `sourceCommit`, and an unchanged version needs an unchanged entry. A published copy that still holds the fixed source placeholders (`0.0.0`, `0000000000000000`, or the source changelog string — checked by exact field equality in `plugin-release.json` so prose mentioning `0.0.0` in a changelog stays allowed, and by substring match in all other non-binary files) is refused.

The commit lock logic (`check_commit_lock`, `collect_merge_commits`, `read_index_entries`, `read_tree_entries`, `run_lock_cli`) is extracted into `scripts/commit_lock.py`, parameterized by the protected-path predicate, the release environment variable and the refusal message lines. Both `scripts/thoth_provenance.py` and `scripts/nestor_provenance.py` call it: `NESTOR_PLUGIN_RELEASE=1` opens only the Nestor lock, and `THOTH_PLUGIN_RELEASE=1` opens only the Thoth lock. `scripts/check-commit.sh` runs both locks from the staged index before running `scripts/check.sh`, and exposes a `--lock-only` mode that extracts only `scripts/commit_lock.py`, `scripts/thoth_provenance.py` and `scripts/nestor_provenance.py` from the index (failing if any is absent) and runs only the two locks without re-running `scripts/check.sh`.

`.githooks/prepare-commit-msg` calls `scripts/check-commit.sh --lock-only`. Git skips `pre-commit` and `pre-merge-commit` on clean `git cherry-pick`, clean `git revert --no-edit` and replayed release commits during `git rebase`, whereas `prepare-commit-msg` runs on those operations and still sees `MERGE_HEAD` on verbatim merges without doubling the cost of `scripts/check.sh` on ordinary commits. Both Thoth and Nestor benefit from this hardening. Operations that bypass local hooks altogether — such as `git am`, `git commit-tree`, or `--no-verify` — remain covered by CI validation (`scripts/validate.py --baseline`), branch protection and `CODEOWNERS`.

The tests of the content of the plugins left with the sources (see the notes in [0005](0005-journal-plugins-declare-a-prefixed-hash.md), [0016](0016-nestor-examples-are-executable-shapes.md), [0017](0017-antipatterns-live-in-the-skill-body.md) and [0043](0043-contract-tests-check-documented-shapes.md)). What serves distribution stays here: the catalogs, the installers and their setup pages, the generic checks of the manifests and releases, `plugin-release-history.json`, the notification to the journal server and the tags.

Code:

- `AGENTS.md`
- `.githooks/prepare-commit-msg`
- `scripts/commit_lock.py`
- `scripts/nestor_provenance.py`
- `scripts/thoth_provenance.py`
- `scripts/check-commit.sh`
- `scripts/validate.py`
- `tests/test_validation.py`
