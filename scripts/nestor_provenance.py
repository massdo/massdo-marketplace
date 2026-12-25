#!/usr/bin/env python3

"""Validate Nestor release provenance and enforce the local commit lock."""

import json
import os
import re
from pathlib import Path

from thoth_provenance import (
    FINGERPRINT_RE,
    IGNORED_NAMES,
    SEMVER_RE,
    SHA40_RE,
    CommitLock,
    collect_baseline_changes,
    is_regular_non_symlink,
    normalize_posix_path,
    plugin_fingerprint,
    read_baseline_bytes,
    run_git_text,
    run_lock_command,
)

PROVENANCE_FILE = "nestor-release-provenance.json"
EXPECTED_REPOSITORY = "https://github.com/massdo/nestor-mcp"
PLUGIN_NAMES = ("nestor", "nestor-beta")
TOP_LEVEL_KEYS = {"schemaVersion", "repository", "plugins"}
ENTRY_KEYS = {"version", "sourceCommit", "fingerprint"}
ROOT_HIDDEN_ALLOWED = frozenset({
    ".antigravity-plugin",
    ".claude-plugin",
    ".codex-plugin",
    ".cursor-plugin",
    ".kimi-plugin",
    ".mcp.json",
})
SOURCE_VALUES = (
    ("source version 0.0.0", re.compile(rb"(?<![\d.])0\.0\.0(?!\.?\d)")),
    ("source hash 0000000000000000", re.compile(rb"(?<![0-9a-f])[12]?0{16}(?![0-9a-f])")),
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


NESTOR_LOCK = CommitLock(
    product="Nestor",
    release_variable="NESTOR_PLUGIN_RELEASE",
    is_protected=is_protected_path,
    redirect=(
        "The nestor and nestor-beta plugins in massdo-marketplace are read-only published copies. "
        "Change their sources in https://github.com/massdo/nestor-mcp, which publishes them with "
        "`pnpm plugin:release`."
    ),
)


def forbidden_reason(root: Path, name: str, rel: str) -> str | None:
    parts = rel.split("/")
    if not rel.isascii():
        return "non-ASCII path"
    if any(part in IGNORED_NAMES or part.startswith("._") for part in parts):
        return "system file"
    if parts[0].startswith(".") and parts[0] not in ROOT_HIDDEN_ALLOWED:
        return "hidden root entry"
    if not is_regular_non_symlink(root / "plugins" / name / rel):
        return "non-regular entry"
    return None


def published_fingerprint(root: Path, name: str) -> tuple[str | None, list[str]]:
    prefix = f"plugins/{name}/"
    listed = run_git_text(
        ["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", prefix],
        cwd=root,
    )
    rel_files = sorted({
        path.removeprefix(prefix) for path in listed.stdout.split("\0")
        if path and os.path.lexists(root / path)
    })
    if not rel_files:
        return None, [f"{prefix} contains no published file"]

    errors: list[str] = []
    for rel in rel_files:
        reason = forbidden_reason(root, name, rel)
        if reason is not None:
            errors.append(f"{reason} is forbidden in a published copy: {prefix + rel!r}")
    if errors:
        return None, errors

    plugin_root = root / "plugins" / name
    for rel in rel_files:
        content = (plugin_root / rel).read_bytes()
        for label, pattern in SOURCE_VALUES:
            if pattern.search(content) is not None:
                errors.append(f"{label} remains in the published copy: {prefix + rel!r}")
    return plugin_fingerprint(plugin_root, rel_files), errors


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


def compare_with_baseline(
    root: Path, baseline: str, name: str, entry: dict, changed: bool, previous: object
) -> list[str]:
    errors: list[str] = []
    previous_entry = previous if isinstance(previous, dict) else {}
    previous_version = previous_entry.get("version") or published_version(
        read_baseline_bytes(root, baseline, f"plugins/{name}/plugin-release.json")
    )
    if changed and entry["version"] == previous_version:
        errors.append(f"files changed without a new version (still {previous_version})")
    if changed and entry["sourceCommit"] == previous_entry.get("sourceCommit"):
        errors.append("files changed without a new sourceCommit")
    if previous_entry and entry != previous_entry and entry["version"] == previous_version:
        errors.append(f"entry changed while version {previous_version} did not")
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
        if all((root / "plugins" / name).is_dir() for name in PLUGIN_NAMES):
            errors.append(f"{PROVENANCE_FILE}: provenance of the published copies is missing")
        if changed_paths:
            errors.append(
                f"{PROVENANCE_FILE}: published Nestor paths changed without provenance: "
                f"{', '.join(sorted(changed_paths))}"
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
    if document["repository"] != EXPECTED_REPOSITORY:
        errors.append(
            f"{PROVENANCE_FILE}: repository={document['repository']!r}, "
            f"expected {EXPECTED_REPOSITORY!r}"
        )
    plugins = document["plugins"]
    if not isinstance(plugins, dict) or set(plugins) != set(PLUGIN_NAMES):
        errors.append(f"{PROVENANCE_FILE}: plugins must list exactly {list(PLUGIN_NAMES)}")
        return errors

    previous_plugins = parse_object(baseline_bytes).get("plugins")
    if not isinstance(previous_plugins, dict):
        previous_plugins = {}
    changed_plugins = {protected_plugin(path) for path in changed_paths}
    for name in PLUGIN_NAMES:
        entry = plugins[name]
        entry_errors = validate_entry(root, name, entry)
        if baseline is not None and isinstance(entry, dict) and set(entry) == ENTRY_KEYS:
            entry_errors += compare_with_baseline(
                root, baseline, name, entry, name in changed_plugins, previous_plugins.get(name)
            )
        errors.extend(f"{PROVENANCE_FILE}: {name}: {error}" for error in entry_errors)
    return errors


if __name__ == "__main__":
    raise SystemExit(run_lock_command(__doc__, NESTOR_LOCK))
