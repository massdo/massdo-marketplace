#!/usr/bin/env python3

import argparse
import base64
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "scripts" / "pstack" / "upstream.json"
API_BASE = "https://api.github.com"
USER_AGENT = "massdo-marketplace-pstack-watcher/1"
ISSUE_MARKER = "<!-- pstack-upstream-watch -->"
VERSION_MARKER_RE = re.compile(r"<!--\s*pstack-upstream-version:\s*([^\s>]+)\s*-->")
GITHUB_REPO_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$")
VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._+-]{0,63}$")
SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")


def parse_github_repo(url: str) -> str:
    match = GITHUB_REPO_RE.match(url.strip())
    if not match:
        raise ValueError(f"unsupported GitHub repository URL: {url!r}")
    return match.group(1)


def sanitize_single_line(text: str, limit: int = 120) -> str:
    line = " ".join(text.splitlines()[0].split()) if text.strip() else ""
    if len(line) > limit:
        return line[: limit - 1] + "…"
    return line


def validate_version(value: object) -> str:
    if not isinstance(value, str) or not VERSION_RE.match(value):
        raise ValueError(f"invalid upstream version: {value!r}")
    return value


def api_headers(token: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def github_request(
    method: str,
    path: str,
    token: str | None = None,
    payload: dict | None = None,
    api_base: str = API_BASE,
) -> object:
    url = f"{api_base.rstrip('/')}/{path.lstrip('/')}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = api_headers(token)
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, method=method, headers=headers)
    try:
        with urlopen(request, timeout=20) as response:
            body = response.read()
    except HTTPError as error:
        code = error.code
        error.close()
        hint = " (set GITHUB_TOKEN to avoid unauthenticated rate limits)" if code == 403 and not token else ""
        raise RuntimeError(f"GitHub API {method} {path} failed with HTTP {code}{hint}") from error
    except URLError as error:
        raise RuntimeError(f"GitHub API {method} {path} failed: {error.reason}") from error
    if not body:
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError(f"GitHub API {method} {path} returned invalid JSON") from error


def fetch_upstream_version(
    upstream_repo: str,
    subpath: str,
    token: str | None = None,
    api_base: str = API_BASE,
) -> str:
    prefix = subpath.strip("/")
    manifest_path = f"{prefix}/.cursor-plugin/plugin.json" if prefix else ".cursor-plugin/plugin.json"
    encoded = quote(manifest_path, safe="/")
    response = github_request(
        "GET",
        f"repos/{upstream_repo}/contents/{encoded}",
        token=token,
        api_base=api_base,
    )
    if not isinstance(response, dict) or response.get("encoding") != "base64":
        raise RuntimeError("unexpected GitHub contents response for upstream manifest")
    raw_content = response.get("content")
    if not isinstance(raw_content, str):
        raise RuntimeError("missing base64 content in upstream manifest response")
    try:
        manifest = json.loads(base64.b64decode(raw_content).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as error:
        raise RuntimeError("could not decode upstream manifest JSON") from error
    if not isinstance(manifest, dict):
        raise RuntimeError("upstream manifest JSON must be an object")
    return validate_version(manifest.get("version"))


def fetch_latest_subpath_commit(
    upstream_repo: str,
    subpath: str,
    token: str | None = None,
    api_base: str = API_BASE,
) -> dict[str, str]:
    params = {"per_page": "1"}
    clean_subpath = subpath.strip("/")
    if clean_subpath:
        params["path"] = clean_subpath
    query = urlencode(params)
    response = github_request(
        "GET",
        f"repos/{upstream_repo}/commits?{query}",
        token=token,
        api_base=api_base,
    )
    if not isinstance(response, list) or not response or not isinstance(response[0], dict):
        return {"sha": "", "date": "", "message": "", "url": ""}
    entry = response[0]
    sha = entry.get("sha") if isinstance(entry.get("sha"), str) else ""
    if sha and not SHA_RE.match(sha):
        sha = ""
    commit_info = entry.get("commit") if isinstance(entry.get("commit"), dict) else {}
    committer = commit_info.get("committer") if isinstance(commit_info.get("committer"), dict) else {}
    date = committer.get("date") if isinstance(committer.get("date"), str) else ""
    message = commit_info.get("message") if isinstance(commit_info.get("message"), str) else ""
    url = entry.get("html_url") if isinstance(entry.get("html_url"), str) else ""
    return {
        "sha": sha,
        "date": sanitize_single_line(date, limit=40),
        "message": sanitize_single_line(message, limit=120),
        "url": url,
    }


def check_upstream(
    config_path: Path = DEFAULT_CONFIG,
    token: str | None = None,
    api_base: str = API_BASE,
) -> dict[str, object]:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    repo_url = config["repository"].rstrip("/")
    upstream_repo = parse_github_repo(repo_url)
    subpath = config.get("subpath", "").strip("/")
    pinned_version = validate_version(config["upstreamVersion"])
    pinned_commit = str(config["commit"]).strip()

    upstream_version = fetch_upstream_version(
        upstream_repo,
        subpath,
        token=token,
        api_base=api_base,
    )
    outdated = upstream_version != pinned_version
    latest_commit = (
        fetch_latest_subpath_commit(upstream_repo, subpath, token=token, api_base=api_base)
        if outdated
        else {"sha": "", "date": "", "message": "", "url": ""}
    )
    return {
        "repository": repo_url,
        "upstream_repo": upstream_repo,
        "subpath": subpath,
        "pinned_version": pinned_version,
        "pinned_commit": pinned_commit,
        "upstream_version": upstream_version,
        "outdated": outdated,
        "latest_commit": latest_commit,
    }


def find_tracking_issue(
    target_repo: str,
    token: str,
    api_base: str = API_BASE,
) -> dict | None:
    page = 1
    while page <= 10:
        issues = github_request(
            "GET",
            f"repos/{target_repo}/issues?state=open&per_page=100&page={page}",
            token=token,
            api_base=api_base,
        )
        if not isinstance(issues, list) or not issues:
            return None
        for issue in issues:
            if not isinstance(issue, dict) or "pull_request" in issue:
                continue
            body = issue.get("body")
            if isinstance(body, str) and ISSUE_MARKER in body:
                return issue
        if len(issues) < 100:
            return None
        page += 1
    return None


def recorded_issue_version(issue: dict) -> str | None:
    body = issue.get("body")
    if not isinstance(body, str):
        return None
    match = VERSION_MARKER_RE.search(body)
    return match.group(1) if match else None


def format_issue(result: dict[str, object]) -> tuple[str, str]:
    pinned_version = str(result["pinned_version"])
    upstream_version = str(result["upstream_version"])
    pinned_commit = str(result["pinned_commit"])
    repo_url = str(result["repository"])
    subpath = str(result["subpath"])
    latest = result["latest_commit"]
    assert isinstance(latest, dict)

    title = f"Upstream pstack update available: {pinned_version} -> {upstream_version}"
    lines = [
        ISSUE_MARKER,
        f"<!-- pstack-upstream-version: {upstream_version} -->",
        "",
        "A new upstream version of `pstack` has been detected.",
        "",
        f"- **Pinned version (`scripts/pstack/upstream.json`):** `{pinned_version}` (`{pinned_commit[:12]}`)",
        f"- **Upstream version:** `{upstream_version}`",
    ]
    latest_sha = latest.get("sha", "")
    if latest_sha:
        commit_ref = f"[`{latest_sha[:12]}`]({latest['url']})" if latest.get("url") else f"`{latest_sha[:12]}`"
        details = f" — {latest['message']}" if latest.get("message") else ""
        date_part = f" ({latest['date']})" if latest.get("date") else ""
        lines.append(f"- **Latest `pstack/` commit:** {commit_ref}{date_part}{details}")
        lines.append(f"- **Upstream diff:** {repo_url}/compare/{pinned_commit}...{latest_sha}")
    commits_path = f"{repo_url}/commits/main/{subpath}" if subpath else f"{repo_url}/commits/main"
    lines.extend(
        [
            f"- **Upstream history:** {commits_path}",
            "",
            "### Next steps",
            "1. Review upstream changes in `pstack/`.",
            "2. Update `commit` and `upstreamVersion` in `scripts/pstack/upstream.json`.",
            "3. Regenerate `plugins/pstack-agy/` with `python3 scripts/generate_pstack.py --source <cursor-plugins-clone>`.",
            "4. Run `python3 -m unittest discover -s tests -v` and `./scripts/check.sh`.",
        ]
    )
    return title, "\n".join(lines) + "\n"


def sync_issue(
    result: dict[str, object],
    target_repo: str,
    token: str,
    api_base: str = API_BASE,
) -> str:
    existing = find_tracking_issue(target_repo, token=token, api_base=api_base)
    upstream_version = str(result["upstream_version"])
    pinned_version = str(result["pinned_version"])

    if not result["outdated"]:
        if existing is None:
            return "none"
        number = existing["number"]
        github_request(
            "POST",
            f"repos/{target_repo}/issues/{number}/comments",
            token=token,
            payload={"body": f"`pstack-agy` is now aligned with upstream `pstack` `{pinned_version}`. Closing."},
            api_base=api_base,
        )
        github_request(
            "PATCH",
            f"repos/{target_repo}/issues/{number}",
            token=token,
            payload={"state": "closed"},
            api_base=api_base,
        )
        return "closed"

    title, body = format_issue(result)
    if existing is None:
        github_request(
            "POST",
            f"repos/{target_repo}/issues",
            token=token,
            payload={"title": title, "body": body},
            api_base=api_base,
        )
        return "created"

    previous_version = recorded_issue_version(existing)
    if previous_version == upstream_version and existing.get("title") == title:
        return "unchanged"

    number = existing["number"]
    github_request(
        "PATCH",
        f"repos/{target_repo}/issues/{number}",
        token=token,
        payload={"title": title, "body": body},
        api_base=api_base,
    )
    if previous_version and previous_version != upstream_version:
        github_request(
            "POST",
            f"repos/{target_repo}/issues/{number}/comments",
            token=token,
            payload={"body": f"Newer upstream `pstack` version detected: `{upstream_version}` (previously `{previous_version}`)."},
            api_base=api_base,
        )
    return "updated"


def write_step_summary(result: dict[str, object], action: str | None) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    status = "Update available" if result["outdated"] else "Up to date"
    lines = [
        "### pstack upstream check",
        f"- **Status:** {status}",
        f"- **Pinned:** `{result['pinned_version']}`",
        f"- **Upstream:** `{result['upstream_version']}`",
    ]
    if action is not None:
        lines.append(f"- **Issue action:** `{action}`")
    with Path(summary_path).open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=DEFAULT_CONFIG, type=Path)
    parser.add_argument("--sync-issue", action="store_true")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--api-base", default=API_BASE)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    token = os.environ.get("GITHUB_TOKEN", "").strip() or None
    result = check_upstream(args.config, token=token, api_base=args.api_base)

    action: str | None = None
    if args.sync_issue:
        target_repo = args.repo.strip()
        if not target_repo:
            raise SystemExit("--repo or GITHUB_REPOSITORY is required with --sync-issue")
        if not token:
            raise SystemExit("GITHUB_TOKEN is required with --sync-issue")
        action = sync_issue(result, target_repo=target_repo, token=token, api_base=args.api_base)

    write_step_summary(result, action)

    if args.json:
        output = dict(result)
        if action is not None:
            output["issue_action"] = action
        print(json.dumps(output, indent=2))
    elif result["outdated"]:
        suffix = f" (issue: {action})" if action is not None else ""
        print(
            f"pstack upstream update available: {result['pinned_version']} -> "
            f"{result['upstream_version']}{suffix}"
        )
    else:
        suffix = f" (issue: {action})" if action is not None else ""
        print(f"pstack is up to date at {result['pinned_version']}{suffix}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, OSError, RuntimeError, ValueError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        raise SystemExit(1) from error
