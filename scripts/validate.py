#!/usr/bin/env python3

"""Validate the marketplace.

Each plugin under plugins/ is an independent world: it declares itself to
whichever ecosystems it supports, and is validated on its own terms. Nothing
here is indexed by position or hardcoded to a plugin name, so adding a plugin
or reordering a catalog does not break the script.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from nestor_provenance import validate_nestor_provenance
from plugin_release_history import load_history
from thoth_provenance import MANIFEST_NAME_ALIASES, validate_thoth_provenance


ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"

SEMVER = re.compile(r"\d+\.\d+\.\d+")
VERSION_HASH = re.compile(r"[0-9a-f]{16}")

CATALOGS = {
    "codex": (ROOT / ".agents" / "plugins" / "marketplace.json",
              lambda entry: entry["name"], lambda entry: entry["source"]["path"]),
    "claude": (ROOT / ".claude-plugin" / "marketplace.json",
               lambda entry: entry["name"], lambda entry: entry["source"]),
    "cursor": (ROOT / ".cursor-plugin" / "marketplace.json",
               lambda entry: entry["name"], lambda entry: entry["source"]),
    "kimi": (ROOT / ".kimi-plugin" / "marketplace.json",
             lambda entry: entry["id"], lambda entry: entry["source"]),
}

MANIFESTS = {
    "codex": ".codex-plugin/plugin.json",
    "claude": ".claude-plugin/plugin.json",
    "cursor": ".cursor-plugin/plugin.json",
    "kimi": ".kimi-plugin/plugin.json",
    "antigravity": ".antigravity-plugin/plugin.json",
}

CODEX_POLICY = {
    "installation": {"AVAILABLE", "NOT_AVAILABLE"},
    "authentication": {"ON_INSTALL", "ON_USE"},
}

NO_HASH_RELEASES = {"massdo-skills", "pstack-agy"}
NO_HASH_SKILLS = {("nestor", "dashboard")}

errors: list[str] = []


def check(condition: object, message: str) -> None:
    if not condition:
        errors.append(message)


def read_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def read_json_at(ref: str, path: Path) -> dict | None:
    relative = path.relative_to(ROOT).as_posix()
    listed = subprocess.run(
        ["git", "ls-tree", "--name-only", ref, "--", relative],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    if not listed.stdout.strip():
        return None
    result = subprocess.run(
        ["git", "show", f"{ref}:{relative}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise SystemExit(f"FAIL cannot read baseline release {ref}:{relative}")
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise SystemExit(f"FAIL invalid baseline release {ref}:{relative}: {error}")
    if not isinstance(document, dict):
        raise SystemExit(f"FAIL baseline release {ref}:{relative} must be an object")
    return document


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--baseline", metavar="git-ref")
parser.add_argument("--require-release", action="store_true",
                    help="require a version increase for each changed plugin")
args = parser.parse_args()
BASELINE: str | None = args.baseline
if args.require_release and BASELINE is None:
    parser.error("--require-release requires --baseline")

if BASELINE is not None:
    resolved = subprocess.run(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{BASELINE}^{{commit}}"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if resolved.returncode != 0:
        raise SystemExit(f"FAIL baseline {BASELINE!r} is not an available commit")
    BASELINE = resolved.stdout.strip()


changed_plugins: set[str] = set()
if args.require_release:
    for command in (
        ["git", "diff", "--name-only", "--no-renames", "-z", BASELINE, "--", "plugins/"],
        ["git", "ls-files", "--others", "--exclude-standard", "-z", "--", "plugins/"],
    ):
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
        for filename in result.stdout.split("\0"):
            parts = Path(filename).parts
            if len(parts) >= 3 and parts[0] == "plugins":
                changed_plugins.add(parts[1])


plugin_dirs = sorted(p for p in PLUGINS.iterdir() if p.is_dir())
check(plugin_dirs, "plugins/ holds no plugin")

for ecosystem, (catalog_path, name_of, source_of) in CATALOGS.items():
    catalog = read_json(catalog_path)
    rel = catalog_path.relative_to(ROOT)
    seen: set[str] = set()

    for entry in catalog["plugins"]:
        name = name_of(entry)
        check(name not in seen, f"{rel}: {name} listed twice")
        seen.add(name)

        source = source_of(entry)
        check(
            source == f"./plugins/{name}",
            f"{rel}: {name} points at {source}, expected ./plugins/{name}",
        )

        plugin = PLUGINS / name
        check(plugin.is_dir(), f"{rel}: {name} has no directory under plugins/")
        if not plugin.is_dir():
            continue

        manifest = plugin / MANIFESTS[ecosystem]
        check(
            manifest.is_file(),
            f"{rel}: {name} is listed but ships no {MANIFESTS[ecosystem]}",
        )

        if ecosystem == "codex":
            for key, allowed in CODEX_POLICY.items():
                value = entry.get("policy", {}).get(key)
                check(
                    value is None or value in allowed,
                    f"{rel}: {name} policy.{key}={value!r}, expected one of "
                    f"{sorted(allowed)} — an unknown value rejects the catalog",
                )

published_hashes: dict[str, str] = {}
plugin_skills: dict[str, set[str]] = {}

for plugin in plugin_dirs:
    name = plugin.name
    manifests = {
        ecosystem: read_json(plugin / relative)
        for ecosystem, relative in MANIFESTS.items()
        if (plugin / relative).is_file()
    }
    if "antigravity" not in manifests and (plugin / "plugin.json").is_file():
        manifests["antigravity"] = read_json(plugin / "plugin.json")
    check(manifests, f"{name}: no ecosystem manifest, the plugin is unreachable")

    versions: dict[str, object] = {}
    for ecosystem, manifest in manifests.items():
        expected_manifest_name = MANIFEST_NAME_ALIASES.get(name, name)
        check(
            manifest.get("name") == expected_manifest_name,
            f"{name}: {ecosystem} manifest declares {manifest.get('name')!r}",
        )
        version = manifest.get("version")
        check(
            isinstance(version, str) and SEMVER.fullmatch(version) is not None,
            f"{name}: {ecosystem} manifest declares version={version!r}, expected semver",
        )
        versions[ecosystem] = version

    check(
        len(set(versions.values())) <= 1,
        f"{name}: manifests disagree on the version: {versions}",
    )

    agreed = next(iter(set(versions.values())), None)
    namesake_skill = plugin / "skills" / name / "SKILL.md"
    release_path = plugin / "plugin-release.json"
    release: dict | None = None
    check(
        release_path.is_file() or (name not in NO_HASH_RELEASES and not namesake_skill.is_file()),
        f"{name}: missing plugin-release.json",
    )
    if release_path.is_file():
        check(
            release_path.stat().st_size <= 4096,
            f"{name}: plugin-release.json exceeds 4096 bytes",
        )
        try:
            release = read_json(release_path)
        except json.JSONDecodeError as error:
            errors.append(f"{name}: plugin-release.json is not JSON: {error}")
            release = None
        if isinstance(release, dict):
            release_keys = {"version", "changelog"}
            if name not in NO_HASH_RELEASES:
                release_keys.add("version_hash")
            check(
                set(release) == release_keys,
                f"{name}: plugin-release.json keys={sorted(release)}, "
                f"expected exactly {', '.join(sorted(release_keys))}",
            )
            check(
                release.get("version") == agreed,
                f"{name}: plugin-release.json version={release.get('version')!r}, "
                f"expected {agreed!r}",
            )
            if name not in NO_HASH_RELEASES:
                version_hash = release.get("version_hash")
                check(
                    isinstance(version_hash, str)
                    and VERSION_HASH.fullmatch(version_hash) is not None,
                    f"{name}: plugin-release.json version_hash={version_hash!r}, "
                    "expected 16 lowercase hex characters",
                )
                if isinstance(version_hash, str):
                    published_hashes[name] = version_hash
            changelog = release.get("changelog")
            check(
                isinstance(changelog, str) and changelog.strip() != "",
                f"{name}: plugin-release.json changelog must be a non-empty string",
            )
            if isinstance(changelog, str):
                changelog_lines = [
                    line for line in changelog.splitlines() if line.strip() != ""
                ]
                check(
                    1 <= len(changelog_lines) <= 3,
                    f"{name}: plugin-release.json changelog has "
                    f"{len(changelog_lines)} non-empty lines, expected 1 to 3",
                )

            published = (
                read_json_at(BASELINE, release_path)
                if BASELINE is not None
                else None
            )
            if isinstance(published, dict):
                if name in changed_plugins:
                    previous_version = published.get("version")
                    current_version = release.get("version")
                    valid_versions = all(
                        isinstance(version, str) and SEMVER.fullmatch(version)
                        for version in (previous_version, current_version)
                    )
                    check(
                        valid_versions
                        and tuple(map(int, current_version.split(".")))
                        > tuple(map(int, previous_version.split("."))),
                        f"{name}: plugin files changed but version must increase "
                        f"from {previous_version!r} (found {current_version!r}); "
                        "update the manifests and release document",
                    )
                check(
                    published.get("version") == release.get("version")
                    or published.get("changelog") != release.get("changelog"),
                    f"{name}: version {published.get('version')!r} becomes "
                    f"{release.get('version')!r} but the changelog is unchanged",
                )
                check(
                    name in NO_HASH_RELEASES
                    or published.get("version") == release.get("version")
                    or published.get("version_hash") != release.get("version_hash"),
                    f"{name}: version {published.get('version')!r} becomes "
                    f"{release.get('version')!r} but version_hash is unchanged "
                    "— regenerate it (openssl rand -hex 8)",
                )


    if namesake_skill.is_file():
        skill_text = namesake_skill.read_text(encoding="utf-8")
        frontmatter = re.match(r"^---\n(?P<body>.*?)\n---\n", skill_text, re.DOTALL)
        plugin_version = None
        if frontmatter is not None:
            check(
                re.search(
                    r"^(?:pluginVersion|antipattern):",
                    frontmatter.group("body"),
                    re.MULTILINE,
                )
                is None,
                f"{name}: namesake skill declares a repository field outside metadata",
            )
            metadata = re.search(
                r"^metadata:[ \t]*\n(?P<entries>(?:[ \t]+\S.*(?:\n|\Z))+)",
                frontmatter.group("body"),
                re.MULTILINE,
            )
            if metadata is not None:
                match = re.search(
                    r'^[ \t]+pluginVersion: *"(\d+\.\d+\.\d+)"[ \t]*$',
                    metadata.group("entries"),
                    re.MULTILINE,
                )
                if match is not None:
                    plugin_version = match.group(1)
        check(
            plugin_version == agreed,
            f"{name}: namesake skill metadata.pluginVersion={plugin_version!r}, "
            f'expected "{agreed}" as a quoted string',
        )


    for ecosystem, manifest in manifests.items():
        for key in ("skills", "commands", "mcpServers", "hooks", "agents", "rules"):
            value = manifest.get(key)
            if isinstance(value, dict):
                continue
            for declared in [value] if isinstance(value, str) else (value or []):
                if not isinstance(declared, str):
                    continue
                check(
                    (plugin / declared).exists(),
                    f"{name}: {ecosystem} manifest declares {key}={declared}, missing",
                )

    for ecosystem, manifest in manifests.items():
        check(
            manifest.get("commands") is None,
            f"{name}: {ecosystem} manifest declares commands — a skill is "
            "invoked by its own name, so the wrapper surface is gone",
        )
    check(
        not (plugin / "commands").exists(),
        f"{name}: ships a commands/ directory — a wrapper duplicates the skill "
        "it inlines instead of adding a surface",
    )

    dotted, plain = plugin / ".mcp.json", plugin / "mcp.json"
    if dotted.is_file() and plain.is_file():
        check(
            read_json(dotted) == read_json(plain),
            f"{name}: .mcp.json and mcp.json have diverged",
        )

    kimi_manifest = manifests.get("kimi")
    if kimi_manifest is not None and plain.is_file():
        declared = kimi_manifest.get("mcpServers") or {}
        for server, config in (read_json(plain).get("mcpServers") or {}).items():
            check(
                declared.get(server, {}).get("url") == config.get("url"),
                f"{name}: kimi manifest mcpServers.{server} declares "
                f"url={declared.get(server, {}).get('url')!r}, "
                f"mcp.json has {config.get('url')!r}",
            )

    antigravity_mcp = plugin / "mcp_config.json"
    if antigravity_mcp.is_file() and plain.is_file():
        declared = read_json(antigravity_mcp).get("mcpServers") or {}
        expected = read_json(plain).get("mcpServers") or {}
        check(
            set(declared) == set(expected),
            f"{name}: mcp_config.json declares servers {sorted(declared)}, "
            f"mcp.json has {sorted(expected)}",
        )
        for server, config in expected.items():
            check(
                declared.get(server, {}).get("url") == config.get("url"),
                f"{name}: mcp_config.json mcpServers.{server} declares "
                f"url={declared.get(server, {}).get('url')!r}, "
                f"mcp.json has {config.get('url')!r}",
            )

    by_name: dict[str, list[str]] = {}
    for skill in sorted(plugin.rglob("SKILL.md")):
        text = skill.read_text(encoding="utf-8")
        frontmatter = re.match(r"^---\n(?P<body>.*?)\n---\n", text, re.DOTALL)
        where = skill.relative_to(ROOT)
        check(frontmatter is not None, f"{where}: frontmatter is missing")
        if frontmatter is None:
            continue

        metadata = frontmatter.group("body")
        declared = re.search(r"^name: *(?P<name>\S+)$", metadata, re.MULTILINE)
        check(declared is not None, f"{where}: frontmatter declares no name")
        check(
            re.search(r"^description: .+", metadata, re.MULTILINE) is not None,
            f"{where}: frontmatter declares no description",
        )
        if declared is not None:
            by_name.setdefault(declared.group("name"), []).append(str(where))
            check(
                declared.group("name") == skill.parent.name,
                f"{where}: declares name={declared.group('name')!r} inside "
                f"{skill.parent.name}/ — the two must be the same",
            )

        check(
            re.search(r"^user-invocable:", metadata, re.MULTILINE) is None,
            f"{where}: declares user-invocable — with disable-model-invocation "
            "it leaves the skill unreachable, so the repository never sets it",
        )

    for skill_name, paths in by_name.items():
        check(
            len(paths) == 1,
            f"{name}: skill {skill_name!r} is defined {len(paths)} times: {paths}",
        )
    plugin_skills[name] = set(by_name)

installers = (ROOT / "install.sh", ROOT / "install.ps1")
if any(path.is_file() for path in installers):
    mcp_path = PLUGINS / "nestor" / "mcp.json"
    nestor_release_path = PLUGINS / "nestor" / "plugin-release.json"
    check(mcp_path.is_file(), "installers: Nestor MCP configuration is missing")
    expected_endpoint = read_json(mcp_path)["mcpServers"]["nestor"]["url"] if mcp_path.is_file() else None
    expected_version = read_json(nestor_release_path).get("version") if nestor_release_path.is_file() else None
    parsed = urlsplit(expected_endpoint or "")
    expected_origin = f"{parsed.scheme}://{parsed.netloc}"
    for path in installers:
        check(path.is_file(), f"installers: {path.name} is missing")
        if not path.is_file():
            continue
        source = path.read_text(encoding="utf-8-sig")
        if path.suffix == ".sh":
            patterns = {"endpoint": r"^endpoint=(\S+)$", "origin": r"^origin=(\S+)$",
                        "skills": r"^required_skills='([^']+)'$", "version": r"^plugin_version=(\S+)$"}
        else:
            patterns = {"endpoint": r"^\$endpoint = '([^']+)'$", "origin": r"^\$origin = '([^']+)'$",
                        "skills": r"^\$requiredSkills = '([^']+)' \| ConvertFrom-Json$",
                        "version": r"^\$pluginVersion = '([^']+)'$"}
        constants = {key: re.findall(pattern, source, re.MULTILINE) for key, pattern in patterns.items()}
        check(constants["endpoint"] == [expected_endpoint],
              f"{path.name}: endpoint must match plugins/nestor/mcp.json")
        check(constants["origin"] == [expected_origin],
              f"{path.name}: origin must match plugins/nestor/mcp.json")
        check(constants["version"] == [expected_version],
              f"{path.name}: plugin version must match plugins/nestor/plugin-release.json")
        required = None
        if len(constants["skills"]) == 1:
            try:
                required = json.loads(constants["skills"][0])
            except json.JSONDecodeError:
                pass
        check(isinstance(required, list) and all(isinstance(value, str) for value in required)
              and len(required) == len(set(required))
              and set(required) == plugin_skills.get("nestor", set()),
              f"{path.name}: required skills must match plugins/nestor/skills")
    uninstaller = ROOT / "uninstall.sh"
    check(uninstaller.is_file(), "installers: uninstall.sh is missing")
    if uninstaller.is_file():
        source = uninstaller.read_text(encoding="utf-8")
        check(re.findall(r"^endpoint=(\S+)$", source, re.MULTILINE) == [expected_endpoint],
              "uninstall.sh: endpoint must match plugins/nestor/mcp.json")

plugin_hash_prefixes = {"nestor": "1", "nestor-beta": "2"}
for plugin in plugin_dirs:
    name = plugin.name
    if name in ("massdo-skills", "pstack-agy", "thoth", "thoth-antigravity"):
        for resource in sorted(plugin.rglob("*")):
            if resource.is_file():
                content = resource.read_text(encoding="utf-8", errors="ignore")
                check(
                    re.search(r"nestor|version_hash|journal\.mcp-marketplace\.org",
                              str(resource.relative_to(plugin)) + "\n" + content, re.I) is None,
                    f"{resource.relative_to(ROOT)}: standalone plugin must not "
                    "reference Nestor or version_hash",
                )
        continue
    for skill in sorted(plugin.rglob("SKILL.md")):
        text = skill.read_text(encoding="utf-8")
        where = skill.relative_to(ROOT)
        declared = re.search(r'"version_hash": *"([12]?[0-9a-f]{16})"', text)
        if declared is None:
            if (name, skill.parent.name) in NO_HASH_SKILLS:
                continue
            errors.append(
                f"{where}: declares no version_hash — no skill is accepted "
                f"without the hash of {name}/plugin-release.json"
            )
            continue
        if name not in published_hashes:
            errors.append(
                f"{where}: {name} publishes no plugin-release.json, so its "
                "version_hash matches no release"
            )
            continue
        check(
            declared.group(1) == plugin_hash_prefixes.get(name, "") + published_hashes[name],
            f"{where}: version_hash does not match {name}/plugin-release.json",
        )
    for module in sorted((plugin / "hooks").glob("*.tsx")):
        for declared in re.findall(r"^const VERSION_HASH = '([^']*)'$",
                                   module.read_text(encoding="utf-8"), re.MULTILINE):
            check(
                declared == plugin_hash_prefixes.get(name, "") + published_hashes.get(name, ""),
                f"{module.relative_to(ROOT)}: VERSION_HASH does not match "
                f"{name}/plugin-release.json",
            )

try:
    releases = [{"name": plugin.name, **read_json(plugin / "plugin-release.json")}
                for plugin in plugin_dirs if (plugin / "plugin-release.json").is_file()]
    load_history(ROOT, releases, BASELINE)
except (OSError, ValueError, TypeError, KeyError) as error:
    errors.append(f"release history: {error}")

bearer_header = "Authorization:" + " Bearer"
for path in ROOT.rglob("*"):
    if not path.is_file() or ".git" in path.parts:
        continue
    content = path.read_text(encoding="utf-8", errors="ignore")
    check(bearer_header not in content, f"Secret-like header in {path}")

errors.extend(validate_thoth_provenance(ROOT, BASELINE))
errors.extend(validate_nestor_provenance(ROOT, BASELINE))

if errors:
    for error in errors:
        print(f"FAIL {error}", file=sys.stderr)
    raise SystemExit(1)

print(f"Validation passed for {len(plugin_dirs)} plugins.")
