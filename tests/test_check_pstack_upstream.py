import base64
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_pstack_upstream as watcher


class FakeGitHubState:
    def __init__(self, upstream_version="0.15.51", latest_commit=None, issues=None):
        self.upstream_version = upstream_version
        self.latest_commit = latest_commit or {
            "sha": "1111111111111111111111111111111111111111",
            "html_url": "https://github.com/cursor/plugins/commit/1111111111111111111111111111111111111111",
            "commit": {
                "committer": {"date": "2026-12-12T10:00:00Z"},
                "message": "feat(pstack): bump to 0.15.52\n\nExtra details",
            },
        }
        self.issues = list(issues or [])
        self.comments = []
        self.requests = []
        self.fail_path = None
        self.fail_status = 500
        self.next_number = max((item["number"] for item in self.issues), default=0) + 1


@contextmanager
def fake_github_server(state: FakeGitHubState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            return

        def send_json(self, status: int, body):
            encoded = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def read_json(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b""
            return json.loads(raw.decode("utf-8")) if raw else None

        def handle_any(self, method: str):
            payload = self.read_json() if method in ("POST", "PATCH") else None
            state.requests.append((method, self.path, payload, self.headers.get("Authorization")))

            if state.fail_path and self.path.startswith(state.fail_path):
                self.send_json(state.fail_status, {"message": "injected failure"})
                return

            if method == "GET" and self.path == "/repos/cursor/plugins/contents/pstack/.cursor-plugin/plugin.json":
                manifest = {"name": "pstack", "version": state.upstream_version}
                encoded = base64.b64encode(json.dumps(manifest).encode("utf-8")).decode("ascii")
                self.send_json(200, {"encoding": "base64", "content": encoded})
                return

            if method == "GET" and self.path.startswith("/repos/cursor/plugins/commits?"):
                self.send_json(200, [state.latest_commit])
                return

            if method == "GET" and self.path.startswith("/repos/massdo/massdo-marketplace/issues?"):
                open_issues = [item for item in state.issues if item.get("state", "open") == "open"]
                self.send_json(200, open_issues)
                return

            if method == "POST" and self.path == "/repos/massdo/massdo-marketplace/issues":
                issue = {
                    "number": state.next_number,
                    "state": "open",
                    "title": payload["title"],
                    "body": payload["body"],
                }
                state.next_number += 1
                state.issues.append(issue)
                self.send_json(201, issue)
                return

            if method == "PATCH" and self.path.startswith("/repos/massdo/massdo-marketplace/issues/"):
                number = int(self.path.rsplit("/", 1)[1])
                for issue in state.issues:
                    if issue["number"] == number:
                        issue.update(payload)
                        self.send_json(200, issue)
                        return
                self.send_json(404, {"message": "not found"})
                return

            if method == "POST" and self.path.endswith("/comments"):
                parts = self.path.strip("/").split("/")
                number = int(parts[-2])
                comment = {"issue_number": number, "body": payload["body"]}
                state.comments.append(comment)
                self.send_json(201, comment)
                return

            self.send_json(404, {"message": f"unhandled {method} {self.path}"})

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

        def do_PATCH(self):
            self.handle_any("PATCH")

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


class PstackUpstreamWatcherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pstack-watcher-")
        self.addCleanup(self.temp.cleanup)
        self.config_path = Path(self.temp.name) / "upstream.json"
        self.write_config()

    def write_config(self, version="0.15.51", commit="c6a1d764ee9eb0308ee099e17c04e566c76128b9"):
        self.config_path.write_text(
            json.dumps(
                {
                    "repository": "https://github.com/cursor/plugins",
                    "subpath": "pstack",
                    "commit": commit,
                    "upstreamVersion": version,
                }
            ),
            encoding="utf-8",
        )

    def test_up_to_date_makes_single_upstream_request_and_no_issue(self):
        state = FakeGitHubState(upstream_version="0.15.51")
        with fake_github_server(state) as api_base:
            result = watcher.check_upstream(self.config_path, token="tok", api_base=api_base)
            self.assertFalse(result["outdated"])
            self.assertEqual(result["upstream_version"], "0.15.51")
            action = watcher.sync_issue(result, "massdo/massdo-marketplace", "tok", api_base=api_base)
            self.assertEqual(action, "none")

        paths = [(method, path) for method, path, _, _ in state.requests]
        self.assertEqual(
            paths,
            [
                ("GET", "/repos/cursor/plugins/contents/pstack/.cursor-plugin/plugin.json"),
                ("GET", "/repos/massdo/massdo-marketplace/issues?state=open&per_page=100&page=1"),
            ],
        )
        self.assertEqual(state.issues, [])

    def test_new_version_lifecycle_create_unchanged_update_close(self):
        state = FakeGitHubState(upstream_version="0.15.52")
        with fake_github_server(state) as api_base:
            result = watcher.check_upstream(self.config_path, token="tok", api_base=api_base)
            self.assertTrue(result["outdated"])
            self.assertEqual(
                watcher.sync_issue(result, "massdo/massdo-marketplace", "tok", api_base=api_base),
                "created",
            )
            self.assertEqual(len(state.issues), 1)
            issue = state.issues[0]
            self.assertEqual(issue["title"], "Upstream pstack update available: 0.15.51 -> 0.15.52")
            self.assertIn(watcher.ISSUE_MARKER, issue["body"])
            self.assertIn("<!-- pstack-upstream-version: 0.15.52 -->", issue["body"])
            self.assertIn("feat(pstack): bump to 0.15.52", issue["body"])
            self.assertNotIn("Extra details", issue["body"])

            before_count = len(state.requests)
            self.assertEqual(
                watcher.sync_issue(result, "massdo/massdo-marketplace", "tok", api_base=api_base),
                "unchanged",
            )
            new_methods = [method for method, _, _, _ in state.requests[before_count:]]
            self.assertEqual(new_methods, ["GET"])

            state.upstream_version = "0.15.53"
            result_newer = watcher.check_upstream(self.config_path, token="tok", api_base=api_base)
            self.assertEqual(
                watcher.sync_issue(result_newer, "massdo/massdo-marketplace", "tok", api_base=api_base),
                "updated",
            )
            self.assertEqual(len(state.issues), 1)
            self.assertEqual(state.issues[0]["title"], "Upstream pstack update available: 0.15.51 -> 0.15.53")
            self.assertEqual(len(state.comments), 1)
            self.assertIn("0.15.53", state.comments[0]["body"])
            self.assertIn("0.15.52", state.comments[0]["body"])

            self.write_config(version="0.15.53")
            result_aligned = watcher.check_upstream(self.config_path, token="tok", api_base=api_base)
            self.assertFalse(result_aligned["outdated"])
            self.assertEqual(
                watcher.sync_issue(result_aligned, "massdo/massdo-marketplace", "tok", api_base=api_base),
                "closed",
            )
            self.assertEqual(state.issues[0]["state"], "closed")
            self.assertEqual(len(state.comments), 2)
            self.assertIn("0.15.53", state.comments[1]["body"])

    def test_pull_requests_with_marker_are_ignored(self):
        pr_like = {
            "number": 9,
            "state": "open",
            "title": "PR mentioning marker",
            "body": f"{watcher.ISSUE_MARKER}\n<!-- pstack-upstream-version: 0.15.52 -->",
            "pull_request": {"url": "https://api.github.com/repos/massdo/massdo-marketplace/pulls/9"},
        }
        state = FakeGitHubState(upstream_version="0.15.52", issues=[pr_like])
        with fake_github_server(state) as api_base:
            result = watcher.check_upstream(self.config_path, token="tok", api_base=api_base)
            action = watcher.sync_issue(result, "massdo/massdo-marketplace", "tok", api_base=api_base)
            self.assertEqual(action, "created")
            self.assertEqual(len(state.issues), 2)

    def test_invalid_version_and_http_errors_fail_cleanly(self):
        state = FakeGitHubState(upstream_version="0.15.52\nmalicious")
        with fake_github_server(state) as api_base:
            with self.assertRaises(ValueError):
                watcher.check_upstream(self.config_path, token="secret-token", api_base=api_base)

        state = FakeGitHubState(upstream_version="0.15.52")
        state.fail_path = "/repos/cursor/plugins/contents/"
        state.fail_status = 502
        with fake_github_server(state) as api_base:
            with self.assertRaises(RuntimeError) as ctx:
                watcher.check_upstream(self.config_path, token="secret-token", api_base=api_base)
            self.assertIn("HTTP 502", str(ctx.exception))
            self.assertNotIn("secret-token", str(ctx.exception))

    def test_cli_writes_step_summary_and_json(self):
        state = FakeGitHubState(upstream_version="0.15.52")
        summary_file = Path(self.temp.name) / "summary.md"
        with fake_github_server(state) as api_base:
            env = {
                "GITHUB_TOKEN": "tok",
                "GITHUB_REPOSITORY": "massdo/massdo-marketplace",
                "GITHUB_STEP_SUMMARY": str(summary_file),
            }
            stdout = io.StringIO()
            with patch.dict(os.environ, env, clear=False), redirect_stdout(stdout):
                code = watcher.main(
                    [
                        "--config",
                        str(self.config_path),
                        "--sync-issue",
                        "--api-base",
                        api_base,
                        "--json",
                    ]
                )
        self.assertEqual(code, 0)
        parsed = json.loads(stdout.getvalue())
        self.assertTrue(parsed["outdated"])
        self.assertEqual(parsed["issue_action"], "created")
        summary = summary_file.read_text(encoding="utf-8")
        self.assertIn("Update available", summary)
        self.assertIn("0.15.52", summary)
        self.assertIn("`created`", summary)

    def test_workflow_stays_minimal_and_valid(self):
        workflow_path = ROOT / ".github" / "workflows" / "watch-pstack-upstream.yml"
        text = workflow_path.read_text(encoding="utf-8")
        self.assertIn("sparse-checkout:", text)
        self.assertIn("scripts/pstack/upstream.json", text)
        self.assertIn("scripts/check_pstack_upstream.py", text)
        self.assertIn("issues: write", text)
        self.assertIn("timeout-minutes: 2", text)
        self.assertIn("python3 scripts/check_pstack_upstream.py --sync-issue", text)
        self.assertNotIn("pip install", text)
        self.assertNotIn("npm install", text)
        self.assertNotIn("setup-python", text)


if __name__ == "__main__":
    unittest.main()
