#!/usr/bin/env python3

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

GITHEAD_ENV_RE = re.compile(r"^GITHEAD_([0-9a-f]{40})$")


def run_git_text(args: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=check,
    )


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


def check_commit_lock(
    repo_dir: Path,
    *,
    is_protected: Callable[[str], bool],
    release_env_var: str,
    header: str,
    message_lines: tuple[str, ...] | list[str],
) -> int:
    if os.environ.get(release_env_var) == "1":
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
        path for path in diff.stdout.split("\0") if path and is_protected(path)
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

    print(header, file=sys.stderr)
    for path in protected:
        print(f"  - {path}", file=sys.stderr)
    for line in message_lines:
        print(line, file=sys.stderr)
    return 1


def run_lock_cli(
    description: str | None,
    *,
    is_protected: Callable[[str], bool],
    release_env_var: str,
    header: str,
    message_lines: tuple[str, ...] | list[str],
) -> int:
    parser = argparse.ArgumentParser(description=description)
    subparsers = parser.add_subparsers(dest="command", required=True)
    lock_parser = subparsers.add_parser("lock")
    lock_parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    if args.command == "lock":
        return check_commit_lock(
            args.repo,
            is_protected=is_protected,
            release_env_var=release_env_var,
            header=header,
            message_lines=message_lines,
        )
    return 1
