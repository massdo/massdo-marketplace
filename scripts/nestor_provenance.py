#!/usr/bin/env python3

"""Validate Nestor release provenance and enforce the local commit lock."""

import json
import os
import stat
from pathlib import Path

from commit_lock import check_commit_lock as run_commit_lock
from commit_lock import run_git_text, run_lock_cli
from thoth_provenance import (
    FINGERPRINT_RE,
    IGNORED_NAMES,
    SEMVER_RE,
    SHA40_RE,
    collect_baseline_changes,
    is_regular_non_symlink,
    normalize_posix_path,
    parse_semver,
    plugin_fingerprint,
    read_baseline_bytes,
)

PROVENANCE_FILE = "nestor-release-provenance.json"
EXPECTED_REPOSITORY = "https://github.com/massdo/nestor-mcp"
PLUGIN_NAMES = ("nestor", "nestor-beta")
TOP_LEVEL_KEYS = frozenset({"schemaVersion", "repository", "plugins"})
ENTRY_KEYS = frozenset({"version", "sourceCommit", "fingerprint"})
ROOT_HIDDEN_ALLOWED = frozenset({
    ".antigravity-plugin",
    ".claude-plugin",
    ".codex-plugin",
    ".cursor-plugin",
    ".kimi-plugin",
    ".mcp.json",
})
SOURCE_VERSION = "0.0.0"
SOURCE_HASH = "0000000000000000"
SOURCE_CHANGELOG = "Source version. The release command writes the published version."
SOURCE_PLACEHOLDERS = (
    ("source version 0.0.0", SOURCE_VERSION),
    ("source hash 0000000000000000", SOURCE_HASH),
    (f"source changelog {SOURCE_CHANGELOG!r}", SOURCE_CHANGELOG),
)

NESTOR_LOCK_HEADER = "FAIL direct modification of read-only Nestor paths is blocked:"
NESTOR_LOCK_MESSAGES = (
    "The nestor and nestor-beta plugins in massdo-marketplace are read-only published copies. "
    "Change their sources in https://github.com/massdo/nestor-mcp, which publishes them with "
    "`pnpm plugin:release`.",
    "Verbatim merges carrying MERGE_HEAD are allowed automatically; "
    "`git merge --squash`, `git cherry-pick`, and `git revert` are blocked without MERGE_HEAD.",
    "Never bypass this lock with `--no-verify` or by setting NESTOR_PLUGIN_RELEASE=1 manually.",
)


def protected_plugin(path: str) -> str | None:
    lower = normalize_posix_path(path).lower()
    for name in PLUGIN_NAMES:
        if lower == f"plugins/{name}" or lower.startswith(f"plugins/{name}/"):
            return name
    return None


def is_protected_path(path: str) -> bool:
    return (
        normalize_posix_path(path).lower() == PROVENANCE_FILE
        or protected_plugin(path) is not None
    )


def has_noncanonical_protected_case(path: str) -> bool:
    if not is_protected_path(path):
        return False
    norm = normalize_posix_path(path)
    lower = norm.lower()
    if lower == PROVENANCE_FILE:
        return norm != PROVENANCE_FILE
    for name in PLUGIN_NAMES:
        plugin_dir = f"plugins/{name}"
        if lower == plugin_dir:
            return norm != plugin_dir
        if lower.startswith(plugin_dir + "/"):
            return not norm.startswith(plugin_dir + "/")
    return False


def check_commit_lock(repo_dir: Path) -> int:
    return run_commit_lock(
        repo_dir,
        is_protected=is_protected_path,
        release_env_var="NESTOR_PLUGIN_RELEASE",
        header=NESTOR_LOCK_HEADER,
        message_lines=NESTOR_LOCK_MESSAGES,
    )


def parse_object(raw: bytes | None) -> dict:
    if raw is None:
        return {}
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return document if isinstance(document, dict) else {}


def published_version(raw: bytes | None) -> object:
    return parse_object(raw).get("version")


def forbidden_reason(root: Path, name: str, rel: str) -> str | None:
    parts = rel.split("/")
    if not rel.isascii():
        return "non-ASCII path"
    if any(part in IGNORED_NAMES or part.startswith("._") for part in parts):
        return "system or Git file"
    if parts[0].startswith(".") and parts[0] not in ROOT_HIDDEN_ALLOWED:
        return "hidden root entry"
    if not is_regular_non_symlink(root / "plugins" / name / rel):
        return "non-regular entry"
    return None


def check_source_placeholders(plugin_root: Path, prefix: str, rel_files: list[str]) -> list[str]:
    errors: list[str] = []
    for rel in rel_files:
        raw = (plugin_root / rel).read_bytes()
        if rel == "plugin-release.json":
            doc = parse_object(raw)
            if doc.get("version") == SOURCE_VERSION:
                errors.append(f"source version {SOURCE_VERSION} remains in {prefix + rel!r}")
            if doc.get("version_hash") == SOURCE_HASH:
                errors.append(f"source hash {SOURCE_HASH} remains in {prefix + rel!r}")
            if doc.get("changelog") == SOURCE_CHANGELOG:
                errors.append(
                    f"source changelog {SOURCE_CHANGELOG!r} remains in {prefix + rel!r}"
                )
            continue
        if b"\x00" in raw:
            continue
        text = raw.decode("utf-8", errors="replace")
        for label, needle in SOURCE_PLACEHOLDERS:
            if needle in text:
                errors.append(f"{label} remains in the published copy: {prefix + rel!r}")
    return errors


def published_fingerprint(root: Path, name: str) -> tuple[str | None, list[str]]:
    plugin_dir = f"plugins/{name}"
    plugin_root = root / plugin_dir
    if not os.path.lexists(plugin_root) or not stat.S_ISDIR(os.lstat(plugin_root).st_mode):
        return None, [f"{plugin_dir} must exist as a non-symlink directory"]

    prefix = f"{plugin_dir}/"
    listed = run_git_text(
        ["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", plugin_dir],
        cwd=root,
    )
    visible_paths = sorted({
        path for path in listed.stdout.split("\0") if path and os.path.lexists(root / path)
    })

    rel_files: list[str] = []
    errors: list[str] = []
    for rel_repo_path in visible_paths:
        if not rel_repo_path.startswith(prefix):
            errors.append(f"unexpected entry {rel_repo_path!r} for {plugin_dir}")
            continue
        rel = rel_repo_path[len(prefix):]
        reason = forbidden_reason(root, name, rel)
        if reason is not None:
            errors.append(f"{reason} is forbidden in a published copy: {rel_repo_path!r}")
            continue
        rel_files.append(rel)

    if not rel_files and not errors:
        return None, [f"{plugin_dir} contains no published file"]
    if errors:
        return None, errors

    errors.extend(check_source_placeholders(plugin_root, prefix, rel_files))
    return plugin_fingerprint(plugin_root, rel_files), errors


def validate_entry(root: Path, name: str, entry: object) -> list[str]:
    if not isinstance(entry, dict) or set(entry) != ENTRY_KEYS:
        keys = sorted(entry) if isinstance(entry, dict) else entry
        return [f"keys={keys!r}, expected exactly {sorted(ENTRY_KEYS)}"]

    errors: list[str] = []
    version, source_commit, fingerprint = (
        entry["version"], entry["sourceCommit"], entry["fingerprint"]
    )
    if not isinstance(version, str) or SEMVER_RE.fullmatch(version) is None:
        errors.append(f"version={version!r} must be semver X.Y.Z")
    release_path = root / "plugins" / name / "plugin-release.json"
    release_version = published_version(
        release_path.read_bytes() if is_regular_non_symlink(release_path) else None
    )
    if version != release_version:
        errors.append(
            f"version={version!r} does not match plugin-release.json version={release_version!r}"
        )
    if not isinstance(source_commit, str) or SHA40_RE.fullmatch(source_commit) is None:
        errors.append(f"sourceCommit={source_commit!r} must be 40 lowercase hex chars")

    actual, copy_errors = published_fingerprint(root, name)
    errors.extend(copy_errors)
    if not isinstance(fingerprint, str) or FINGERPRINT_RE.fullmatch(fingerprint) is None:
        errors.append(f"invalid fingerprint format {fingerprint!r}")
    elif actual is not None and actual != fingerprint:
        errors.append(
            f"fingerprint mismatch: provenance declares {fingerprint}, actual is {actual}"
        )
    return errors


def compare_with_baseline(entry: dict, changed: bool, previous: object) -> list[str]:
    if not isinstance(previous, dict):
        return []
    errors: list[str] = []
    previous_version = previous.get("version")
    current_version = entry.get("version")
    if (
        isinstance(current_version, str)
        and SEMVER_RE.fullmatch(current_version) is not None
        and isinstance(previous_version, str)
        and SEMVER_RE.fullmatch(previous_version) is not None
        and parse_semver(current_version) < parse_semver(previous_version)
    ):
        errors.append(
            f"version {current_version!r} must not downgrade baseline version {previous_version!r}"
        )
    if changed and current_version == previous_version:
        errors.append(f"files changed without a new version (still {previous_version!r})")
    if changed and entry.get("sourceCommit") == previous.get("sourceCommit"):
        errors.append("files changed without a new sourceCommit")
    if current_version == previous_version and entry != previous:
        errors.append(f"entry changed while version {previous_version!r} did not")
    return errors


def validate_nestor_provenance(root: Path, baseline: str | None) -> list[str]:
    changed_paths: list[str] = []
    baseline_bytes: bytes | None = None
    if baseline is not None:
        changed_paths = [
            path for _, path in collect_baseline_changes(root, baseline) if is_protected_path(path)
        ]
        baseline_bytes = read_baseline_bytes(root, baseline, PROVENANCE_FILE)

    provenance_path = root / PROVENANCE_FILE
    if not os.path.lexists(provenance_path):
        errors = []
        if baseline_bytes is not None:
            errors.append(f"{PROVENANCE_FILE}: provenance cannot be deleted once introduced")
        existing_plugins = [
            f"plugins/{name}" for name in PLUGIN_NAMES if os.path.lexists(root / "plugins" / name)
        ]
        if existing_plugins:
            errors.append(
                f"{PROVENANCE_FILE}: provenance of the published copies is missing "
                f"({', '.join(existing_plugins)})"
            )
        for path in changed_paths:
            if has_noncanonical_protected_case(path):
                errors.append(
                    f"{PROVENANCE_FILE}: protected path has non-canonical casing: {path!r}"
                )
        if changed_paths:
            errors.append(
                f"{PROVENANCE_FILE}: published Nestor paths changed without provenance: "
                f"{', '.join(sorted(set(changed_paths)))}"
            )
        return errors

    if not is_regular_non_symlink(provenance_path):
        return [f"{PROVENANCE_FILE}: must be a regular non-symlink file"]
    try:
        document = json.loads(provenance_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        return [f"{PROVENANCE_FILE}: invalid JSON: {error}"]
    if not isinstance(document, dict):
        return [f"{PROVENANCE_FILE}: must be a JSON object"]
    if set(document) != TOP_LEVEL_KEYS:
        return [
            f"{PROVENANCE_FILE}: keys={sorted(document)}, expected exactly {sorted(TOP_LEVEL_KEYS)}"
        ]

    errors = []
    if type(document["schemaVersion"]) is not int or document["schemaVersion"] != 1:
        errors.append(f"{PROVENANCE_FILE}: schemaVersion must be integer 1")
    if not isinstance(document["repository"], str) or document["repository"] != EXPECTED_REPOSITORY:
        errors.append(
            f"{PROVENANCE_FILE}: repository={document['repository']!r}, "
            f"expected {EXPECTED_REPOSITORY!r}"
        )
    plugins = document["plugins"]
    if not isinstance(plugins, dict) or set(plugins) != set(PLUGIN_NAMES):
        errors.append(f"{PROVENANCE_FILE}: plugins must list exactly {list(PLUGIN_NAMES)}")
        return errors

    if baseline is not None:
        for path in changed_paths:
            if has_noncanonical_protected_case(path):
                errors.append(
                    f"{PROVENANCE_FILE}: protected path has non-canonical casing: {path!r}"
                )

    previous_plugins = parse_object(baseline_bytes).get("plugins")
    if not isinstance(previous_plugins, dict):
        previous_plugins = {}
    changed_plugins = {protected_plugin(path) for path in changed_paths}
    for name in PLUGIN_NAMES:
        entry = plugins[name]
        entry_errors = validate_entry(root, name, entry)
        if baseline is not None and isinstance(entry, dict) and set(entry) == ENTRY_KEYS:
            entry_errors += compare_with_baseline(
                entry, name in changed_plugins, previous_plugins.get(name)
            )
        errors.extend(f"{PROVENANCE_FILE}: {name}: {error}" for error in entry_errors)
    return errors


def main() -> int:
    return run_lock_cli(
        __doc__,
        is_protected=is_protected_path,
        release_env_var="NESTOR_PLUGIN_RELEASE",
        header=NESTOR_LOCK_HEADER,
        message_lines=NESTOR_LOCK_MESSAGES,
    )


if __name__ == "__main__":
    raise SystemExit(main())
