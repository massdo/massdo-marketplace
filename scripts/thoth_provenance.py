#!/usr/bin/env python3

"""Validate Thoth release provenance and enforce the local commit lock."""

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

PROVENANCE_FILE = "thoth-release-provenance.json"
EXPECTED_REPOSITORY = "https://github.com/massdo/thoth"
MARKETPLACE_RAW_BASE = "https://raw.githubusercontent.com/massdo/massdo-marketplace/main"
MANIFEST_NAME_ALIASES = {"thoth-antigravity": "thoth"}
THOTH_PLUGIN_DIRS = ("plugins/thoth", "plugins/thoth-antigravity")
HOST_SPECS = {
    "all": {
        "pluginDir": "plugins/thoth",
        "archivePrefix": "archives/thoth-",
        "httpCatalog": ".claude-plugin/marketplace-http.json",
        "requiredManifest": ".claude-plugin/plugin.json",
    },
    "claude": {
        "pluginDir": "plugins/thoth",
        "archivePrefix": "archives/thoth-",
        "httpCatalog": ".claude-plugin/marketplace-http.json",
        "requiredManifest": ".claude-plugin/plugin.json",
    },
    "antigravity": {
        "pluginDir": "plugins/thoth-antigravity",
        "archivePrefix": "archives/thoth-antigravity-",
        "httpCatalog": "antigravity/marketplace-http.json",
        "requiredManifest": "plugin.json",
    },
}

IGNORED_NAMES = frozenset({".git", ".DS_Store", "Thumbs.db", "desktop.ini"})
ROOT_HIDDEN_KEPT = frozenset({".claude-plugin", ".mcp.json"})
ALLOWED_MANIFESTS = (".claude-plugin/plugin.json", "plugin.json")
EXACT_PROTECTED_FILES = frozenset({
    ".claude-plugin/marketplace-http.json",
    "antigravity/marketplace-http.json",
    PROVENANCE_FILE,
})
TOP_LEVEL_KEYS = frozenset({"schemaVersion", "repository", "version", "sourceCommit", "targets"})
TARGET_KEYS = frozenset({"host", "pluginDir", "fingerprint", "archive", "archiveSha256", "httpCatalog"})
ALLOWED_HOST_SETS = (frozenset({"all"}), frozenset({"claude", "antigravity"}))
HTTP_SOURCE_KEYS = frozenset({"source", "url", "sha256"})

SEMVER_RE = re.compile(r"\d+\.\d+\.\d+")
SHA40_RE = re.compile(r"[0-9a-f]{40}")
SHA64_RE = re.compile(r"[0-9a-f]{64}")
FINGERPRINT_RE = re.compile(r"sha256:[0-9a-f]{64}")
GITHEAD_ENV_RE = re.compile(r"^GITHEAD_([0-9a-f]{40})$")
ARCHIVE_CANONICAL_RE = re.compile(
    r"^archives/thoth(?:-antigravity)?-\d+\.\d+\.\d+-([0-9a-f]{12})\.zip$"
)


def normalize_posix_path(path: str) -> str:
    normalized = re.sub(r"/+", "/", path.replace("\\", "/"))
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/").rstrip("/")


def is_protected_archive_path(path: str) -> bool:
    lower = normalize_posix_path(path).lower()
    return (
        lower.startswith("archives/thoth-")
        and lower.endswith(".zip")
        and lower.count("/") == 1
    )


def is_protected_path(path: str) -> bool:
    lower = normalize_posix_path(path).lower()
    if lower in EXACT_PROTECTED_FILES:
        return True
    for plugin_dir in THOTH_PLUGIN_DIRS:
        if lower == plugin_dir or lower.startswith(plugin_dir + "/"):
            return True
    return is_protected_archive_path(lower)


def has_noncanonical_protected_case(path: str) -> bool:
    if not is_protected_path(path):
        return False
    norm = normalize_posix_path(path)
    lower = norm.lower()
    if lower in EXACT_PROTECTED_FILES:
        return norm != lower
    for plugin_dir in THOTH_PLUGIN_DIRS:
        if lower == plugin_dir:
            return norm != plugin_dir
        if lower.startswith(plugin_dir + "/"):
            return not norm.startswith(plugin_dir + "/")
    if is_protected_archive_path(lower):
        return norm != lower
    return False


def is_fingerprint_ignored(rel_path: str) -> bool:
    norm = normalize_posix_path(rel_path)
    if not norm:
        return True
    parts = norm.split("/")
    for part in parts:
        if part in IGNORED_NAMES or part.startswith("._"):
            return True
    first = parts[0]
    if first.startswith(".") and first not in ROOT_HIDDEN_KEPT:
        return True
    return False


def plugin_fingerprint(plugin_root: Path, rel_files: list[str]) -> str:
    digest = hashlib.sha256()
    for rel in sorted(rel_files):
        content = (plugin_root / rel).read_bytes()
        digest.update(f"{rel}\0{len(content)}\0".encode("utf-8"))
        digest.update(content)
    return f"sha256:{digest.hexdigest()}"


def parse_semver(version: str) -> tuple[int, int, int]:
    parts = version.split(".")
    return (int(parts[0]), int(parts[1]), int(parts[2]))


def run_git_text(args: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=check,
    )


def run_git_bytes(args: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        check=check,
    )


def read_baseline_bytes(root: Path, baseline: str, rel_path: str) -> bytes | None:
    listed = run_git_text(["ls-tree", "--name-only", baseline, "--", rel_path], cwd=root)
    if not listed.stdout.strip():
        return None
    shown = run_git_bytes(["show", f"{baseline}:{rel_path}"], cwd=root, check=False)
    if shown.returncode != 0:
        return None
    return shown.stdout


def collect_baseline_changes(root: Path, baseline: str) -> list[tuple[str, str]]:
    changes: dict[str, str] = {}
    diff = run_git_text(
        ["diff", "--name-status", "--no-renames", "-z", baseline],
        cwd=root,
    )
    tokens = diff.stdout.split("\0")
    if tokens and tokens[-1] == "":
        tokens.pop()
    index = 0
    while index + 1 < len(tokens):
        status = tokens[index]
        path = tokens[index + 1]
        index += 2
        if status.startswith(("R", "C")) and index < len(tokens):
            path = tokens[index]
            index += 1
        changes[path] = status
    untracked = run_git_text(
        ["ls-files", "--others", "--exclude-standard", "-z"],
        cwd=root,
    )
    for path in untracked.stdout.split("\0"):
        if path and path not in changes:
            changes[path] = "A"
    return sorted((status, path) for path, status in changes.items())


def is_regular_non_symlink(path: Path) -> bool:
    if not os.path.lexists(path):
        return False
    return stat.S_ISREG(os.lstat(path).st_mode)


def validate_zip_archive(
    archive_path: Path,
    plugin_root: Path,
    rel_files: list[str],
    label: str,
) -> list[str]:
    errors: list[str] = []
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            zip_names: set[str] = set()
            invalid_entry = False
            for info in archive.infolist():
                name = info.filename
                if info.is_dir() or name.endswith("/"):
                    errors.append(f"{label}: archive contains directory entry {name!r}")
                    invalid_entry = True
                    continue
                if name in zip_names:
                    errors.append(f"{label}: archive contains duplicate entry {name!r}")
                    invalid_entry = True
                    continue
                if (
                    not name
                    or not name.isascii()
                    or name.startswith("/")
                    or "\\" in name
                    or name.startswith("./")
                    or "//" in name
                    or ".." in name.split("/")
                ):
                    errors.append(f"{label}: archive contains unsafe entry path {name!r}")
                    invalid_entry = True
                    continue
                if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                    errors.append(f"{label}: archive contains symlink entry {name!r}")
                    invalid_entry = True
                    continue
                zip_names.add(name)
            expected_names = set(rel_files)
            missing = sorted(expected_names - zip_names)
            extra = sorted(zip_names - expected_names)
            if missing:
                errors.append(f"{label}: archive is missing plugin files: {', '.join(missing)}")
            if extra:
                errors.append(f"{label}: archive has unexpected entries: {', '.join(extra)}")
            if not invalid_entry:
                for rel in sorted(expected_names & zip_names):
                    expected_bytes = (plugin_root / rel).read_bytes()
                    actual_bytes = archive.read(rel)
                    if actual_bytes != expected_bytes:
                        errors.append(f"{label}: archive entry {rel!r} differs from plugin file")
    except (zipfile.BadZipFile, OSError, zlib.error) as error:
        errors.append(f"{label}: invalid ZIP archive: {error}")
    return errors


def validate_http_catalog(
    root: Path,
    catalog_rel: str,
    archive_rel: str,
    archive_sha256: str,
    label: str,
) -> list[str]:
    errors: list[str] = []
    catalog_path = root / catalog_rel
    if not is_regular_non_symlink(catalog_path):
        return [f"{label}: {catalog_rel} must exist as a regular file"]
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        return [f"{label}: {catalog_rel} is not valid JSON: {error}"]
    if not isinstance(catalog, dict):
        return [f"{label}: {catalog_rel} must be a JSON object"]
    plugins = catalog.get("plugins")
    if not isinstance(plugins, list) or len(plugins) != 1:
        return [f"{label}: {catalog_rel} must list exactly one plugin"]
    entry = plugins[0]
    if not isinstance(entry, dict) or entry.get("name") != "thoth":
        errors.append(f"{label}: {catalog_rel} entry must declare name 'thoth'")
        return errors
    source = entry.get("source")
    if not isinstance(source, dict) or set(source.keys()) != HTTP_SOURCE_KEYS:
        errors.append(
            f"{label}: {catalog_rel} source must have exact keys {sorted(HTTP_SOURCE_KEYS)}"
        )
        return errors
    if source.get("source") != "archive":
        errors.append(f"{label}: {catalog_rel} source.source must be 'archive'")
    if source.get("sha256") != archive_sha256:
        errors.append(
            f"{label}: {catalog_rel} source.sha256={source.get('sha256')!r} "
            f"does not match provenance archiveSha256={archive_sha256!r}"
        )
    expected_url = f"{MARKETPLACE_RAW_BASE}/{archive_rel}"
    if source.get("url") != expected_url:
        errors.append(
            f"{label}: {catalog_rel} source.url={source.get('url')!r}, expected {expected_url!r}"
        )
    return errors


def validate_target(root: Path, version: str, target: dict[str, str]) -> list[str]:
    errors: list[str] = []
    host = target["host"]
    spec = HOST_SPECS[host]
    plugin_dir = target["pluginDir"]
    label = f"{PROVENANCE_FILE} target[{host}]"
    plugin_root = root / plugin_dir

    if not os.path.lexists(plugin_root) or not stat.S_ISDIR(os.lstat(plugin_root).st_mode):
        return [f"{label}: {plugin_dir} must exist as a non-symlink directory"]

    listed = run_git_text(
        ["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", plugin_dir],
        cwd=root,
    )
    visible_paths = sorted({p for p in listed.stdout.split("\0") if p and os.path.lexists(root / p)})

    rel_files: list[str] = []
    prefix = plugin_dir + "/"
    all_regular = True
    for rel_repo_path in visible_paths:
        if not rel_repo_path.startswith(prefix):
            errors.append(f"{label}: unexpected entry {rel_repo_path!r} for {plugin_dir}")
            all_regular = False
            continue
        rel = rel_repo_path[len(prefix):]
        if not rel.isascii():
            errors.append(f"{label}: non-ASCII path inside plugin directory: {rel_repo_path!r}")
            all_regular = False
            continue
        mode = os.lstat(root / rel_repo_path).st_mode
        if not stat.S_ISREG(mode):
            errors.append(f"{label}: non-regular entry inside plugin directory: {rel_repo_path!r}")
            all_regular = False
            continue
        if is_fingerprint_ignored(rel):
            errors.append(
                f"{label}: fingerprint-ignored entry is forbidden in plugin directory: "
                f"{rel_repo_path!r}"
            )
            all_regular = False
            continue
        rel_files.append(rel)

    if not rel_files:
        errors.append(f"{label}: {plugin_dir} contains no valid plugin files")

    if os.path.lexists(plugin_root / ".antigravity-plugin"):
        errors.append(
            f"{label}: {plugin_dir}/.antigravity-plugin/plugin.json is forbidden "
            "(outside ROOT_HIDDEN_KEPT); use root plugin.json instead"
        )

    rel_set = set(rel_files)
    required_manifest = spec["requiredManifest"]
    if required_manifest not in rel_set:
        errors.append(f"{label}: missing required manifest {plugin_dir}/{required_manifest}")

    for manifest_rel in ALLOWED_MANIFESTS:
        if manifest_rel not in rel_set:
            continue
        manifest_path = plugin_root / manifest_rel
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            errors.append(f"{label}: {plugin_dir}/{manifest_rel} is not valid JSON: {error}")
            continue
        if not isinstance(manifest, dict):
            errors.append(f"{label}: {plugin_dir}/{manifest_rel} must be a JSON object")
            continue
        if manifest.get("name") != "thoth":
            errors.append(
                f"{label}: {plugin_dir}/{manifest_rel} declares name={manifest.get('name')!r}, "
                "expected 'thoth'"
            )
        if manifest.get("version") != version:
            errors.append(
                f"{label}: {plugin_dir}/{manifest_rel} declares version={manifest.get('version')!r}, "
                f"expected {version!r}"
            )

    fingerprint = target["fingerprint"]
    if FINGERPRINT_RE.fullmatch(fingerprint) is None:
        errors.append(f"{label}: invalid fingerprint format {fingerprint!r}")
    elif all_regular and rel_files:
        actual_fp = plugin_fingerprint(plugin_root, rel_files)
        if actual_fp != fingerprint:
            errors.append(
                f"{label}: fingerprint mismatch: provenance declares {fingerprint}, "
                f"actual is {actual_fp}"
            )

    archive_sha256 = target["archiveSha256"]
    archive_rel = target["archive"]
    sha_valid = SHA64_RE.fullmatch(archive_sha256) is not None
    if not sha_valid:
        errors.append(f"{label}: invalid archiveSha256 {archive_sha256!r}")
    else:
        expected_archive = f"{spec['archivePrefix']}{version}-{archive_sha256[:12]}.zip"
        if archive_rel != expected_archive:
            errors.append(
                f"{label}: archive={archive_rel!r}, expected {expected_archive!r}"
            )

    archive_safe = (
        bool(archive_rel)
        and not archive_rel.startswith("/")
        and "\\" not in archive_rel
        and ".." not in archive_rel.split("/")
    )
    archive_path = root / archive_rel if archive_safe else None
    if archive_path is None or not is_regular_non_symlink(archive_path):
        errors.append(f"{label}: archive {archive_rel!r} must exist as a regular file")
    else:
        actual_sha = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        if sha_valid and actual_sha != archive_sha256:
            errors.append(
                f"{label}: archive {archive_rel!r} SHA-256 mismatch: "
                f"provenance declares {archive_sha256}, actual is {actual_sha}"
            )
        if all_regular:
            errors.extend(validate_zip_archive(archive_path, plugin_root, rel_files, label))

    errors.extend(
        validate_http_catalog(root, target["httpCatalog"], archive_rel, archive_sha256, label)
    )
    return errors


def validate_thoth_provenance(root: Path, baseline: str | None) -> list[str]:
    errors: list[str] = []
    protected_changes: list[tuple[str, str]] = []
    baseline_provenance_bytes: bytes | None = None

    if baseline is not None:
        all_changes = collect_baseline_changes(root, baseline)
        protected_changes = [
            (status, path) for status, path in all_changes if is_protected_path(path)
        ]
        baseline_provenance_bytes = read_baseline_bytes(root, baseline, PROVENANCE_FILE)

    provenance_path = root / PROVENANCE_FILE
    if not os.path.lexists(provenance_path):
        if baseline_provenance_bytes is not None:
            errors.append(
                f"{PROVENANCE_FILE}: provenance attestation cannot be deleted once introduced"
            )
        if protected_changes:
            changed_list = ", ".join(sorted({path for _, path in protected_changes}))
            errors.append(
                f"{PROVENANCE_FILE}: protected Thoth paths changed without provenance attestation: "
                f"{changed_list}"
            )
        return errors

    if not is_regular_non_symlink(provenance_path):
        return [f"{PROVENANCE_FILE}: must be a regular non-symlink file"]

    current_provenance_bytes = provenance_path.read_bytes()
    try:
        doc = json.loads(current_provenance_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        return [f"{PROVENANCE_FILE}: invalid JSON: {error}"]
    if not isinstance(doc, dict):
        return [f"{PROVENANCE_FILE}: must be a JSON object"]

    if set(doc.keys()) != TOP_LEVEL_KEYS:
        errors.append(
            f"{PROVENANCE_FILE}: keys={sorted(doc.keys())}, "
            f"expected exactly {sorted(TOP_LEVEL_KEYS)}"
        )
        return errors

    schema_version = doc["schemaVersion"]
    if type(schema_version) is not int or schema_version != 1:
        errors.append(f"{PROVENANCE_FILE}: schemaVersion must be integer 1")

    if not isinstance(doc["repository"], str) or doc["repository"] != EXPECTED_REPOSITORY:
        errors.append(
            f"{PROVENANCE_FILE}: repository={doc['repository']!r}, "
            f"expected {EXPECTED_REPOSITORY!r}"
        )

    version = doc["version"]
    version_valid = isinstance(version, str) and SEMVER_RE.fullmatch(version) is not None
    if not version_valid:
        errors.append(f"{PROVENANCE_FILE}: version={version!r} must be semver X.Y.Z")

    source_commit = doc["sourceCommit"]
    if not isinstance(source_commit, str) or SHA40_RE.fullmatch(source_commit) is None:
        errors.append(
            f"{PROVENANCE_FILE}: sourceCommit={source_commit!r} must be 40 lowercase hex chars"
        )

    targets = doc["targets"]
    if not isinstance(targets, list) or not targets:
        errors.append(f"{PROVENANCE_FILE}: targets must be a non-empty list")
        return errors

    valid_targets: list[dict[str, str]] = []
    hosts_seen: list[str] = []
    for idx, entry in enumerate(targets):
        if not isinstance(entry, dict) or set(entry.keys()) != TARGET_KEYS:
            errors.append(
                f"{PROVENANCE_FILE}: targets[{idx}] must have exact keys {sorted(TARGET_KEYS)}"
            )
            continue
        if not all(isinstance(entry[key], str) for key in TARGET_KEYS):
            errors.append(f"{PROVENANCE_FILE}: targets[{idx}] values must all be strings")
            continue
        host = entry["host"]
        if host not in HOST_SPECS:
            errors.append(f"{PROVENANCE_FILE}: targets[{idx}] has unknown host {host!r}")
            continue
        hosts_seen.append(host)
        spec = HOST_SPECS[host]
        target_ok = True
        if entry["pluginDir"] != spec["pluginDir"]:
            errors.append(
                f"{PROVENANCE_FILE}: targets[{idx}] pluginDir={entry['pluginDir']!r}, "
                f"expected {spec['pluginDir']!r}"
            )
            target_ok = False
        if entry["httpCatalog"] != spec["httpCatalog"]:
            errors.append(
                f"{PROVENANCE_FILE}: targets[{idx}] httpCatalog={entry['httpCatalog']!r}, "
                f"expected {spec['httpCatalog']!r}"
            )
            target_ok = False
        if target_ok:
            valid_targets.append(entry)

    host_set = frozenset(hosts_seen)
    if len(hosts_seen) != len(host_set):
        errors.append(f"{PROVENANCE_FILE}: duplicate target hosts in {hosts_seen!r}")
    if host_set not in ALLOWED_HOST_SETS:
        errors.append(
            f"{PROVENANCE_FILE}: target hosts {sorted(host_set)} must be exactly "
            "['all'] or ['antigravity', 'claude']"
        )

    existing_plugin_dirs = {
        plugin_dir for plugin_dir in THOTH_PLUGIN_DIRS if os.path.lexists(root / plugin_dir)
    }
    declared_plugin_dirs = {target["pluginDir"] for target in valid_targets}
    if declared_plugin_dirs != existing_plugin_dirs:
        errors.append(
            f"{PROVENANCE_FILE}: declared pluginDirs {sorted(declared_plugin_dirs)} "
            f"must match existing Thoth plugin directories {sorted(existing_plugin_dirs)}"
        )

    if host_set == frozenset({"all"}) and os.path.lexists(root / "antigravity/marketplace-http.json"):
        errors.append(
            f"{PROVENANCE_FILE}: host 'all' forbids antigravity/marketplace-http.json"
        )

    if version_valid and len(valid_targets) == len(targets) and host_set in ALLOWED_HOST_SETS:
        for target in valid_targets:
            errors.extend(validate_target(root, version, target))

    if baseline is not None and protected_changes:
        for status, path in protected_changes:
            if has_noncanonical_protected_case(path):
                errors.append(
                    f"{PROVENANCE_FILE}: protected path has non-canonical casing: {path!r}"
                )
        if baseline_provenance_bytes is not None:
            if current_provenance_bytes == baseline_provenance_bytes:
                errors.append(
                    f"{PROVENANCE_FILE}: protected Thoth paths changed without updating "
                    f"{PROVENANCE_FILE}"
                )
            elif version_valid:
                try:
                    baseline_doc = json.loads(baseline_provenance_bytes.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    baseline_doc = None
                if isinstance(baseline_doc, dict):
                    baseline_version = baseline_doc.get("version")
                    if (
                        isinstance(baseline_version, str)
                        and SEMVER_RE.fullmatch(baseline_version) is not None
                        and parse_semver(version) < parse_semver(baseline_version)
                    ):
                        errors.append(
                            f"{PROVENANCE_FILE}: version {version!r} must not downgrade "
                            f"baseline version {baseline_version!r}"
                        )
        for status, path in protected_changes:
            if not is_protected_archive_path(path):
                continue
            if status != "A":
                errors.append(
                    f"{PROVENANCE_FILE}: historical archive {path!r} cannot be modified or "
                    f"deleted (status={status})"
                )
                continue
            match = ARCHIVE_CANONICAL_RE.fullmatch(path)
            if match is None:
                errors.append(
                    f"{PROVENANCE_FILE}: added archive {path!r} does not match canonical name"
                )
                continue
            archive_path = root / path
            if not is_regular_non_symlink(archive_path):
                errors.append(
                    f"{PROVENANCE_FILE}: added archive {path!r} must be a regular non-symlink file"
                )
                continue
            actual_sha12 = hashlib.sha256(archive_path.read_bytes()).hexdigest()[:12]
            if actual_sha12 != match.group(1):
                errors.append(
                    f"{PROVENANCE_FILE}: added archive {path!r} sha12 mismatch: "
                    f"filename has {match.group(1)}, actual is {actual_sha12}"
                )

    return errors


def read_index_entries(
    repo_dir: Path, paths: list[str]
) -> tuple[dict[str, tuple[str, str] | None], set[str]]:
    listed = run_git_text(["ls-files", "--stage", "-z", "--", *paths], cwd=repo_dir)
    entries: dict[str, tuple[str, str] | None] = {path: None for path in paths}
    unmerged: set[str] = set()
    for record in listed.stdout.split("\0"):
        if not record:
            continue
        meta, path = record.split("\t", 1)
        mode, oid, stage = meta.split(" ", 2)
        if stage != "0":
            unmerged.add(path)
            continue
        entries[path] = (mode, oid)
    return entries, unmerged


def read_tree_entries(
    repo_dir: Path, commit: str, paths: list[str]
) -> dict[str, tuple[str, str] | None]:
    listed = run_git_text(["ls-tree", "-r", "-z", commit, "--", *paths], cwd=repo_dir)
    entries: dict[str, tuple[str, str] | None] = {path: None for path in paths}
    for record in listed.stdout.split("\0"):
        if not record:
            continue
        meta, path = record.split("\t", 1)
        mode, _obj_type, oid = meta.split(" ", 2)
        entries[path] = (mode, oid)
    return entries


def collect_merge_commits(repo_dir: Path) -> list[str]:
    merge_head_raw = run_git_text(["rev-parse", "--git-path", "MERGE_HEAD"], cwd=repo_dir).stdout.strip()
    merge_head_path = Path(merge_head_raw)
    if not merge_head_path.is_absolute():
        merge_head_path = repo_dir / merge_head_path
    if merge_head_path.is_file():
        return [
            line.strip()
            for line in merge_head_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    commits: list[str] = []
    for key in sorted(os.environ):
        match = GITHEAD_ENV_RE.fullmatch(key)
        if match is None:
            continue
        sha = match.group(1)
        verified = run_git_text(
            ["rev-parse", "--verify", "--end-of-options", f"{sha}^{{commit}}"],
            cwd=repo_dir,
            check=False,
        )
        if verified.returncode == 0:
            commits.append(verified.stdout.strip())
    return commits


@dataclass(frozen=True)
class CommitLock:
    product: str
    release_variable: str
    is_protected: Callable[[str], bool]
    redirect: str


THOTH_LOCK = CommitLock(
    product="Thoth",
    release_variable="THOTH_PLUGIN_RELEASE",
    is_protected=is_protected_path,
    redirect=(
        "Thoth files in massdo-marketplace are read-only release artifacts. "
        "Publish changes from https://github.com/massdo/thoth with "
        "`npm run plugin:release -- --commit`."
    ),
)


def check_commit_lock(repo_dir: Path, lock: CommitLock) -> int:
    if os.environ.get(lock.release_variable) == "1":
        return 0

    head = run_git_text(["rev-parse", "--verify", "HEAD"], cwd=repo_dir, check=False)
    if head.returncode == 0:
        base = head.stdout.strip()
    else:
        base = run_git_text(["hash-object", "-t", "tree", "/dev/null"], cwd=repo_dir).stdout.strip()

    diff = run_git_text(
        ["diff", "--cached", "--name-only", "--no-renames", "-z", base],
        cwd=repo_dir,
    )
    protected = sorted({
        path for path in diff.stdout.split("\0") if path and lock.is_protected(path)
    })
    if not protected:
        return 0

    merge_commits = collect_merge_commits(repo_dir)
    if merge_commits:
        index_entries, unmerged = read_index_entries(repo_dir, protected)
        tree_maps = [read_tree_entries(repo_dir, commit, protected) for commit in merge_commits]
        if not unmerged and all(
            any(tree_map.get(path) == index_entries.get(path) for tree_map in tree_maps)
            for path in protected
        ):
            return 0

    print(f"FAIL direct modification of read-only {lock.product} paths is blocked:", file=sys.stderr)
    for path in protected:
        print(f"  - {path}", file=sys.stderr)
    print(lock.redirect, file=sys.stderr)
    print(
        "Verbatim merges carrying MERGE_HEAD are allowed automatically; "
        "`git merge --squash`, `git cherry-pick`, and `git revert` are blocked without MERGE_HEAD.",
        file=sys.stderr,
    )
    print(
        "Never bypass this lock with `--no-verify` or by setting "
        f"{lock.release_variable}=1 manually.",
        file=sys.stderr,
    )
    return 1


def run_lock_command(description: str | None, lock: CommitLock) -> int:
    parser = argparse.ArgumentParser(description=description)
    subparsers = parser.add_subparsers(dest="command", required=True)
    lock_parser = subparsers.add_parser("lock")
    lock_parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    if args.command == "lock":
        return check_commit_lock(args.repo, lock)
    return 1


if __name__ == "__main__":
    raise SystemExit(run_lock_command(__doc__, THOTH_LOCK))
