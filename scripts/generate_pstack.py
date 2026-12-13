#!/usr/bin/env python3

import argparse
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "scripts" / "pstack" / "upstream.json"
DEFAULT_OVERLAY = ROOT / "scripts" / "pstack" / "overlay"
DEFAULT_PATCHES = ROOT / "scripts" / "pstack" / "patches"
DEFAULT_OUTPUT = ROOT / "plugins" / "pstack-agy"

ADAPTER_REL = "docs/harness/antigravity.md"
ADAPTER_LINE = (
    "In Antigravity, read [the Antigravity adapter](../../docs/harness/antigravity.md) "
    "once per session before you follow this skill. "
    "It maps the Cursor names in pstack skills to Antigravity."
)
ROUTE_KEY = "Run another pstack skill"
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_RE = re.compile(r"(!?)\[[^\]]*\]\(([^)\s]+)\)")
URL_RE = re.compile(r"https?://[^\s)>\"']+")

TERMS = (
    ("`Task`", re.compile(r"`Task`|\bTask (?:tool|subagent|call)")),
    ("`AskQuestion`", re.compile(r"AskQuestion")),
    ("todolist", re.compile(r"\btodo ?list\b", re.IGNORECASE)),
    ("generalPurpose", re.compile(r"generalPurpose")),
    ("poteto-agent", re.compile(r"poteto-agent")),
    ("comment-sicko", re.compile(r"comment-sicko")),
    ("`readonly: true`", re.compile(r"readonly: (?:true|false)|readonly/Ask")),
    ('`environment: "cloud"`', re.compile(r'environment: "(?:cloud|local)"')),
    ("cloud_base_branch", re.compile(r"cloud_base_branch")),
    ("`run_in_background: true`", re.compile(r"run_in_background")),
    ("`resume`", re.compile(r"`resume`")),
    ("`file_attachments`", re.compile(r"file_attachments")),
    ("claude-", re.compile(r"\bclaude-[a-z]+-\d")),
    ("grok-", re.compile(r"\bgrok-\d")),
    ("gpt-", re.compile(r"\bgpt-\d")),
    ("inherit-parent", re.compile(r"inherit-parent")),
    ("`/loop`", re.compile(r"`/loop`")),
    ("`create-skill`", re.compile(r"`create-skill`")),
    ("`Plan Mode`", re.compile(r"\bPlan Mode\b")),
    ("`visual-parity`", re.compile(r"visual-parity")),
    ("`image-generation`", re.compile(r"image-generation")),
    (
        "Cursor-only features",
        re.compile(
            r"Bugbot|Cursor [Aa]utomation|cursor\.(?:sh|com)/automations|"
            r"[Cc]loud [Aa]gent|built-in PR tool|cursor-team-kit"
        ),
    ),
)

PATH_REWRITES = (
    ("~/.cursor/rules/pstack-models.mdc", "~/.gemini/config/rules/pstack-models.md"),
    ("pstack-models.mdc", "pstack-models.md"),
    ("~/.cursor/plugins/", "~/.gemini/config/plugins/"),
    (".cursor-plugin/plugin.json", ".antigravity-plugin/plugin.json"),
    (".cursor-plugin", ".antigravity-plugin"),
    (
        "~/.cursor/projects/<slug>/agent-transcripts/<uuid>/<uuid>.jsonl",
        "<appDataDir>/brain/<conversation-id>/.system_generated/logs/transcript.jsonl",
    ),
    ("~/.cursor/projects/*/", "<appDataDir>/brain/*/"),
    ("~/.cursor/projects/", "<appDataDir>/brain/"),
    (".cursor/projects", "<appDataDir>/brain"),
    (
        "`agent-transcripts/`",
        "`<appDataDir>/brain/`",
    ),
    ("agent-transcripts/", "<appDataDir>/brain/"),
    ("agent-transcripts", "transcript.jsonl"),
    ("~/.cursor/skills/", "~/.gemini/config/skills/"),
    (".cursor/skills/", ".agents/skills/"),
    (".cursor/rules/", ".agents/rules/"),
    (".cursor/worktrees/", ".agents/worktrees/"),
    ("~/.cursor/", "~/.gemini/config/"),
    (".cursor/", ".agents/"),
)

TEXT_SUFFIXES = {
    ".md", ".json", ".sh", ".py", ".ts", ".js", ".mjs", ".txt", ".yml", ".yaml",
    ".toml", ".tla", ".cfg", ".lean", ".css", ".html", ".svg", "",
}


def is_text_path(rel_path: str, raw: bytes) -> bool:
    if b"\x00" in raw:
        return False
    suffix = Path(rel_path).suffix.lower()
    if suffix in TEXT_SUFFIXES:
        return True
    try:
        raw.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def normalize_bytes(rel_path: str, raw: bytes) -> bytes:
    if is_text_path(rel_path, raw):
        return raw.replace(b"\r\n", b"\n")
    return raw


def walk_files(base: Path) -> list[Path]:
    result: list[Path] = []
    if not base.is_dir():
        return result
    for entry in sorted(base.iterdir()):
        if entry.name in (".DS_Store", "node_modules", ".git", "__pycache__"):
            continue
        if entry.is_dir():
            result.extend(walk_files(entry))
        elif entry.is_file():
            result.append(entry)
    return result


def is_excluded(rel: str, excludes: list[str]) -> bool:
    for prefix in excludes:
        clean = prefix.strip("/")
        if rel == clean or rel.startswith(clean + "/"):
            return True
    return False


def verify_source(source: Path, config: dict, allow_unverified: bool) -> Path:
    if not allow_unverified:
        result = subprocess.run(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise SystemExit(f"FAIL cannot verify git HEAD in {source}: {result.stderr.strip()}")
        actual = result.stdout.strip()
        expected = config["commit"]
        if actual != expected:
            raise SystemExit(
                f"FAIL source HEAD {actual} does not match pinned commit {expected}"
            )
        dirty = subprocess.run(
            ["git", "-C", str(source), "status", "--porcelain"],
            capture_output=True,
            text=True,
        )
        if dirty.returncode != 0 or dirty.stdout.strip():
            raise SystemExit(
                f"FAIL source repository {source} has uncommitted changes"
            )
    subpath = config.get("subpath", "")
    candidate = source / subpath if subpath else source
    if candidate.is_dir():
        return candidate
    if allow_unverified and source.is_dir():
        return source
    raise SystemExit(f"FAIL upstream directory not found: {candidate}")


def rewrite_outside_urls(text: str, transform) -> str:
    parts: list[str] = []
    last = 0
    for match in URL_RE.finditer(text):
        parts.append(transform(text[last:match.start()]))
        parts.append(match.group(0))
        last = match.end()
    parts.append(transform(text[last:]))
    return "".join(parts)


def apply_cursor_path_rewrites(text: str) -> str:
    def replace_chunk(chunk: str) -> str:
        for old, new in PATH_REWRITES:
            chunk = chunk.replace(old, new)
        return chunk

    return rewrite_outside_urls(text, replace_chunk)


def apply_skill_renames_text(text: str, renames: dict[str, str]) -> str:
    for old, new in renames.items():
        text = text.replace(f"../{old}/", f"../{new}/")
        text = text.replace(f"../../skills/{old}/", f"../../skills/{new}/")
        text = text.replace(f"`/{old}`", f"`/{new}`")
        text = text.replace(f"`/{old} ", f"`/{new} ")
        text = text.replace(f"**{old}**", f"**{new}**")
        text = text.replace(f"Use for /{old},", f"Use for /{new},")
        text = re.sub(rf"(?m)^/{re.escape(old)}(?=\s|$)", f"/{new}", text)
    return text


def apply_patches(staging: Path, patches_dir: Path, patch_names: list[str]) -> None:
    for name in patch_names:
        patch_path = patches_dir / name
        if not patch_path.is_file():
            raise SystemExit(f"FAIL missing patch file: {patch_path}")
        result = subprocess.run(
            ["git", "apply", "--whitespace=nowarn", str(patch_path)],
            cwd=staging,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise SystemExit(f"FAIL patch {name} failed to apply:\n{result.stderr.strip()}")


def has_rendered_path(files: dict[str, tuple[bytes, bool]], target: str) -> bool:
    if target in files:
        return True
    prefix = target + "/"
    return any(key.startswith(prefix) for key in files)


def resolve_relative_link(from_path: str, href: str) -> str | None:
    target = re.split(r"[#?]", href, maxsplit=1)[0]
    if not target or target.startswith("/") or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE):
        return None
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(from_path), target)).rstrip("/")
    if joined == ".":
        return None
    return joined


def classify_skills(files: dict[str, tuple[bytes, bool]]) -> dict[str, set[str]]:
    skills = sorted(
        key.split("/")[1]
        for key in files
        if key.startswith("skills/") and key.endswith("/SKILL.md") and len(key.split("/")) == 3
    )
    detected: dict[str, set[str]] = {}
    for skill in skills:
        others = [name for name in skills if name != skill]
        route_re = (
            re.compile(
                r"the \*\*(?P<bold>" + "|".join(re.escape(n) for n in others) + r")\*\* skill"
                r"|`/(?P<command>" + "|".join(re.escape(n) for n in others) + r")`"
            )
            if others
            else None
        )
        prefix = f"skills/{skill}/"
        used: set[str] = set()
        for rel, (raw, _) in files.items():
            if not rel.startswith(prefix) or not rel.endswith(".md"):
                continue
            text = raw.decode("utf-8")
            for key, pattern in TERMS:
                if pattern.search(text):
                    used.add(key)
            if route_re is not None:
                for line in text.splitlines():
                    for match in route_re.finditer(line):
                        named = match.group("bold") or match.group("command")
                        if f"(../{named}/" not in line:
                            used.add(ROUTE_KEY)
                            break
        detected[skill] = used
    return detected


def render_tree(
    upstream_root: Path,
    config: dict,
    overlay_dir: Path,
    patches_dir: Path,
) -> dict[str, tuple[bytes, bool]]:
    excludes = list(config.get("exclude", []))
    renames = dict(config.get("skillRenames", {}))
    patch_names = list(config.get("patches", []))

    with tempfile.TemporaryDirectory(prefix="pstack-stage-") as td:
        staging = Path(td)
        for src in walk_files(upstream_root):
            rel = src.relative_to(upstream_root).as_posix()
            if is_excluded(rel, excludes):
                continue
            raw = normalize_bytes(rel, src.read_bytes())
            executable = (src.stat().st_mode & 0o111) != 0
            dest = staging / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            os.chmod(dest, 0o755 if executable else 0o644)

        apply_patches(staging, patches_dir, patch_names)

        for old_skill, new_skill in renames.items():
            old_dir = staging / "skills" / old_skill
            new_dir = staging / "skills" / new_skill
            if old_dir.is_dir():
                if new_dir.exists():
                    shutil.rmtree(new_dir)
                old_dir.rename(new_dir)
                skill_md = new_dir / "SKILL.md"
                if skill_md.is_file():
                    text = skill_md.read_text(encoding="utf-8")
                    text = re.sub(
                        rf"(?m)^name:\s*{re.escape(old_skill)}\s*$",
                        f"name: {new_skill}",
                        text,
                        count=1,
                    )
                    skill_md.write_text(text, encoding="utf-8")

        files: dict[str, tuple[bytes, bool]] = {}
        for path in walk_files(staging):
            rel = path.relative_to(staging).as_posix()
            raw = normalize_bytes(rel, path.read_bytes())
            executable = (path.stat().st_mode & 0o111) != 0
            if rel.endswith(".md") and (
                rel.startswith("skills/")
                or rel.startswith("agents/")
                or rel.startswith("docs/guide/")
            ):
                text = raw.decode("utf-8")
                text = apply_skill_renames_text(text, renames)
                if rel.startswith("skills/") or rel.startswith("agents/"):
                    text = apply_cursor_path_rewrites(text)
                raw = text.encode("utf-8")
            files[rel] = (raw, executable)

    for src in walk_files(overlay_dir):
        rel = src.relative_to(overlay_dir).as_posix()
        raw = normalize_bytes(rel, src.read_bytes())
        executable = (src.stat().st_mode & 0o111) != 0
        files[rel] = (raw, executable)

    detected = classify_skills(files)
    problems: list[str] = []
    users: dict[str, list[str]] = {}
    for skill, used in detected.items():
        skill_path = f"skills/{skill}/SKILL.md"
        text = files[skill_path][0].decode("utf-8")
        if not SKILL_NAME_RE.fullmatch(skill) or len(skill) > 64:
            problems.append(f"{skill_path}: invalid skill name {skill!r}")
        if used:
            fm_match = re.match(r"\A(---\n.*?\n---\n)", text, re.DOTALL)
            prefix_fm = fm_match.group(1) if fm_match else ""
            body = text[len(prefix_fm):]
            if not re.search(r"^# ", body, re.MULTILINE):
                problems.append(f"{skill_path}: uses Cursor terms but has no H1")
            else:
                updated_body = re.sub(
                    r"(?m)^(# .*)\n+",
                    rf"\1\n\n{ADAPTER_LINE}\n\n",
                    body,
                    count=1,
                )
                files[skill_path] = ((prefix_fm + updated_body).encode("utf-8"), files[skill_path][1])
            for key in used:
                users.setdefault(key, []).append(skill)

    if ADAPTER_REL not in files:
        problems.append(f"missing overlay adapter {ADAPTER_REL}")
    else:
        adapter_text = files[ADAPTER_REL][0].decode("utf-8")
        for key, skill_list in sorted(users.items()):
            if key not in adapter_text:
                problems.append(
                    f"{ADAPTER_REL} has no row for {key}, used by {', '.join(skill_list)}"
                )

    repo_url = config["repository"].rstrip("/")
    raw_repo_match = re.match(r"^https://github\.com/([^/]+/[^/]+)$", repo_url)
    raw_base = (
        f"https://raw.githubusercontent.com/{raw_repo_match.group(1)}"
        if raw_repo_match
        else None
    )
    commit = config["commit"]
    subpath = config.get("subpath", "pstack").strip("/")

    for rel in sorted(files):
        if not rel.endswith(".md"):
            continue
        raw, executable = files[rel]
        text = raw.decode("utf-8")

        def rewrite_link(match: re.Match) -> str:
            full = match.group(0)
            is_image = match.group(1) == "!"
            href = match.group(2)
            target = resolve_relative_link(rel, href)
            if target is None:
                return full
            if has_rendered_path(files, target):
                return full
            if target.startswith(".."):
                problems.append(f"{rel}: link escapes plugin root: {href}")
                return full
            upstream_target = upstream_root / target
            if upstream_target.exists():
                suffix = href[len(re.split(r"[#?]", href, maxsplit=1)[0]):]
                prefix = f"{subpath}/" if subpath else ""
                if is_image and upstream_target.is_file() and raw_base is not None:
                    new_url = f"{raw_base}/{commit}/{prefix}{target}{suffix}"
                else:
                    kind = "tree" if upstream_target.is_dir() else "blob"
                    new_url = f"{repo_url}/{kind}/{commit}/{prefix}{target}{suffix}"
                return full[: full.rfind("(") + 1] + new_url + ")"
            problems.append(f"{rel}: dangling relative link: {href}")
            return full

        new_text = LINK_RE.sub(rewrite_link, text)
        files[rel] = (new_text.encode("utf-8"), executable)

    if problems:
        for problem in problems:
            print(f"FAIL {problem}", file=sys.stderr)
        raise SystemExit(1)

    return files


def read_on_disk(output_dir: Path) -> dict[str, tuple[bytes, bool]]:
    result: dict[str, tuple[bytes, bool]] = {}
    for path in walk_files(output_dir):
        rel = path.relative_to(output_dir).as_posix()
        executable = (path.stat().st_mode & 0o111) != 0
        result[rel] = (path.read_bytes(), executable)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", default=DEFAULT_OUTPUT, type=Path)
    parser.add_argument("--config", default=DEFAULT_CONFIG, type=Path)
    parser.add_argument("--overlay", default=DEFAULT_OVERLAY, type=Path)
    parser.add_argument("--patches-dir", default=DEFAULT_PATCHES, type=Path)
    parser.add_argument("--allow-unverified-source", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    config = json.loads(args.config.read_text(encoding="utf-8"))
    upstream_root = verify_source(args.source, config, args.allow_unverified_source)
    rendered = render_tree(upstream_root, config, args.overlay, args.patches_dir)

    if args.check:
        on_disk = read_on_disk(args.output)
        drifted = [
            rel
            for rel in sorted(set(rendered) | set(on_disk))
            if rendered.get(rel) != on_disk.get(rel)
        ]
        if drifted:
            for rel in drifted[:20]:
                print(f"DRIFT {rel}", file=sys.stderr)
            print(
                f"FAIL {len(drifted)} file(s) drifted in {args.output}.",
                file=sys.stderr,
            )
            return 1
        print(f"OK {args.output} is up to date ({len(rendered)} files).")
        return 0

    if args.output.exists():
        shutil.rmtree(args.output)
    for rel, (raw, executable) in sorted(rendered.items()):
        dest = args.output / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        os.chmod(dest, 0o755 if executable else 0o644)

    skill_count = sum(
        1 for key in rendered if key.startswith("skills/") and key.endswith("/SKILL.md")
    )
    print(f"Generated {args.output} ({skill_count} skills, {len(rendered)} files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
