import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("validate_skills", ROOT / "scripts/validate_skills.py")
skills = importlib.util.module_from_spec(spec)
spec.loader.exec_module(skills)
provenance_spec = importlib.util.spec_from_file_location(
    "thoth_provenance", ROOT / "scripts/thoth_provenance.py"
)
thoth_provenance = importlib.util.module_from_spec(provenance_spec)
provenance_spec.loader.exec_module(thoth_provenance)
nestor_spec = importlib.util.spec_from_file_location(
    "nestor_provenance", ROOT / "scripts/nestor_provenance.py"
)
nestor_provenance = importlib.util.module_from_spec(nestor_spec)
nestor_spec.loader.exec_module(nestor_provenance)


SCRIPT_NAMES = (
    "check.sh",
    "check-ci.sh",
    "check-commit.sh",
    "commit_lock.py",
    "validate.py",
    "validate_skills.py",
    "plugin_release_history.py",
    "check_comments.py",
    "thoth_provenance.py",
    "nestor_provenance.py",
)


class RepositoryValidation(unittest.TestCase):
    template = None

    @classmethod
    def drop_template(cls):
        cls.template.cleanup()
        cls.template = None

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="marketplace-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.bin = Path(self.temp.name) / "bin"
        self.bin.mkdir()
        self.claude = self.bin / "claude"
        self.claude.write_text(
            '#!/bin/sh\n[ "$1 $2 $4" = "plugin validate --strict" ] || exit 42\n'
            'exit "${TEST_CLAUDE_EXIT:-0}"\n'
        )
        self.claude.chmod(0o755)
        self.agy = self.bin / "agy"
        self.agy.write_text(
            '#!/bin/sh\n[ "$1 $2" = "plugin validate" ] || exit 42\n'
            'exit "${TEST_AGY_EXIT:-0}"\n'
        )
        self.agy.chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            PATH=f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            VALIDATION_PYTHON=sys.executable,
            GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
            CI="false", PYTHONDONTWRITEBYTECODE="1",
        )
        self.release = "plugins/demo/plugin-release.json"
        self.skill = "plugins/demo/skills/example/SKILL.md"
        cls = type(self)
        if cls.template is None:
            self.build_repository()
            cls.template = tempfile.TemporaryDirectory(prefix="marketplace-template-")
            cls.addClassCleanup(cls.drop_template)
            shutil.copytree(self.root, Path(cls.template.name) / "repo", symlinks=True)
        else:
            shutil.copytree(Path(cls.template.name) / "repo", self.root, symlinks=True)
        self.base = self.git("rev-parse", "HEAD").stdout.strip()

    def build_repository(self):
        self.root.mkdir()
        for directory in (".githooks", "scripts"):
            (self.root / directory).mkdir()
        for source in (ROOT / ".githooks").iterdir():
            shutil.copy2(source, self.root / ".githooks" / source.name)
        for name in SCRIPT_NAMES:
            shutil.copy2(ROOT / "scripts" / name, self.root / "scripts" / name)
        self.write(".gitignore", "__pycache__/\n")
        self.write("README.md", "Fixture marketplace\n")
        self.json("plugin-release-history.json", [])
        for ecosystem, catalog in (
            ("codex", ".agents/plugins/marketplace.json"),
            ("claude", ".claude-plugin/marketplace.json"),
            ("cursor", ".cursor-plugin/marketplace.json"),
            ("kimi", ".kimi-plugin/marketplace.json"),
        ):
            if ecosystem == "codex":
                source = {"source": "local", "path": "./plugins/demo"}
                entry, root = {"name": "demo", "source": source}, {"name": "fixture"}
            elif ecosystem == "kimi":
                entry, root = {"id": "demo", "source": "./plugins/demo"}, {"version": "2"}
            else:
                entry, root = {"name": "demo", "source": "./plugins/demo"}, {"name": "fixture"}
            self.json(catalog, root | {"plugins": [entry]})
            manifest = {
                "name": "demo", "version": "1.0.0", "skills": "./skills/",
            }
            if ecosystem == "cursor":
                manifest["rules"] = "./rules/"
            self.json(f"plugins/demo/.{ecosystem}-plugin/plugin.json", manifest)
        self.json("plugins/demo/.antigravity-plugin/plugin.json", {
            "name": "demo", "version": "1.0.0", "skills": "./skills/",
        })
        self.json(self.release, {"version": "1.0.0", "version_hash": "0123456789abcdef", "changelog": "Initial release"})
        self.write_skill()
        self.write("plugins/demo/rules/a.md", "a\n")
        self.write("plugins/demo/rules/b.md", "b\n")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Validation fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", ".githooks")
        self.git("config", "maintenance.auto", "false")
        self.commit("initial")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def json(self, path, data):
        self.write(path, json.dumps(data) + "\n")

    def write_skill(self, version_hash="0123456789abcdef", description="Fixture skill."):
        body = f'Pass `{{ "version_hash": "{version_hash}" }}`.\n' if version_hash else "Body.\n"
        self.write(self.skill, f"---\nname: example\ndescription: {description}\n---\n{body}")

    def run_command(self, *args, ok=True, env=None):
        result = subprocess.run(args, cwd=self.root, env=self.env | (env or {}),
                                text=True, capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def git(self, *args, **kwargs):
        return self.run_command("git", *args, **kwargs)

    def commit(self, message, env=None, ok=True):
        self.git("add", ".")
        return self.git("commit", "-qm", message, env=env, ok=ok)

    def check(self, *args, **kwargs):
        return self.run_command("./scripts/check.sh", *args, **kwargs)

    def bump(self, *, changelog="Changed", version_hash="fedcba9876543210", version="1.1.0"):
        source = self.base
        previous = json.loads(self.git("show", f"{source}:{self.release}").stdout)
        history = json.loads((self.root / "plugin-release-history.json").read_text())
        if not any(entry["version_hash"] == previous["version_hash"] for entry in history):
            history.append({"name": "demo", "version": previous["version"],
                            "version_hash": previous["version_hash"], "commit": source,
                            "validation_run": "https://github.com/massdo/massdo-marketplace/actions/runs/1"})
            self.json("plugin-release-history.json", history)
        for ecosystem in ("codex", "claude", "cursor", "kimi", "antigravity"):
            path = f"plugins/demo/.{ecosystem}-plugin/plugin.json"
            data = json.loads((self.root / path).read_text())
            data["version"] = version
            self.json(path, data)
        self.json(self.release, {"version": version, "version_hash": version_hash, "changelog": changelog})
        self.write_skill(version_hash)

    def divergent_branches(self, conflict=False):
        self.git("switch", "-qc", "left")
        self.write("README.md" if conflict else "left.md", "left\n")
        self.commit("left")
        left = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("switch", "-qc", "right", self.base)
        self.write("README.md" if conflict else "right.md", "right\n")
        self.commit("right")
        self.git("switch", "-q", "left")
        return left

    def test_merge_of_individually_valid_branches_is_rejected(self):
        self.git("switch", "-qc", "left")
        self.git("rm", "plugins/demo/rules/a.md")
        self.commit("drop a")
        left = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("switch", "-qc", "right", self.base)
        self.git("rm", "plugins/demo/rules/b.md")
        self.commit("drop b")
        self.git("switch", "-q", "left")
        failed = self.git("merge", "--no-ff", "--no-edit", "right", ok=False)
        self.assertIn("missing", failed.stdout + failed.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), left)
        self.assertTrue((self.root / ".git/MERGE_HEAD").exists())

    def test_valid_merge_uses_first_parent_as_baseline(self):
        left = self.divergent_branches()
        self.git("merge", "--no-ff", "--no-edit", "right")
        self.assertEqual(self.git("rev-parse", "HEAD^1").stdout.strip(), left)
        self.assertEqual(len(self.git("rev-list", "--parents", "-n1", "HEAD").stdout.split()), 3)

    def test_manual_commit_after_no_commit_merge_runs_hook(self):
        left = self.divergent_branches()
        self.git("merge", "--no-ff", "--no-commit", "right")
        self.git("commit", "-qm", "merge", ok=False, env={"TEST_CLAUDE_EXIT": "1"})
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), left)
        self.git("commit", "-qm", "merge")

    def test_conflict_resolution_runs_pre_commit(self):
        self.divergent_branches(conflict=True)
        self.git("merge", "--no-ff", "--no-edit", "right", ok=False)
        self.write("README.md", "resolved\n")
        self.git("add", "README.md")
        self.git("commit", "-qm", "resolved", ok=False, env={"TEST_CLAUDE_EXIT": "1"})
        self.git("commit", "-qm", "resolved")

    def test_fast_forward_has_no_commit_hook(self):
        self.git("switch", "-qc", "feature")
        self.write("README.md", "change\n")
        self.commit("change")
        self.git("switch", "-q", "main")
        self.git("merge", "--ff-only", "feature", env={"TEST_CLAUDE_EXIT": "1"})

    def test_invalid_index_cannot_be_hidden_by_valid_worktree(self):
        path = "plugins/demo/.claude-plugin/plugin.json"
        original = (self.root / path).read_text()
        self.json(path, {"name": 123})
        self.git("add", path)
        self.write(path, original)
        staged = self.git("show", f":{path}").stdout
        self.git("commit", "-qm", "invalid", ok=False)
        self.assertEqual(self.git("show", f":{path}").stdout, staged)
        self.assertEqual((self.root / path).read_text(), original)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), self.base)

    def test_valid_index_preserves_invalid_unstaged_edit(self):
        self.write("README.md", "staged change\n")
        self.git("add", "README.md")
        self.write(self.skill, "unfinished unstaged skill\n")
        self.git("commit", "-qm", "valid index")
        self.assertEqual((self.root / self.skill).read_text(), "unfinished unstaged skill\n")
        self.assertIn("description:", self.git("show", f"HEAD:{self.skill}").stdout)

    def test_partial_commit_uses_temporary_git_index(self):
        path = "plugins/demo/.claude-plugin/plugin.json"
        self.json(path, {"name": 123})
        self.git("add", path)
        self.write("README.md", "only this change\n")
        self.git("commit", "--only", "-qm", "partial", "--", "README.md")
        self.assertEqual(json.loads(self.git("show", f"HEAD:{path}").stdout)["name"], "demo")
        self.assertEqual(json.loads(self.git("show", f":{path}").stdout)["name"], 123)

    def test_untracked_file_cannot_satisfy_declared_directory(self):
        self.git("rm", "plugins/demo/rules/a.md", "plugins/demo/rules/b.md")
        self.write("plugins/demo/rules/untracked.md", "not part of commit\n")
        self.git("commit", "-qm", "missing rules", ok=False)
        self.assertTrue((self.root / "plugins/demo/rules/untracked.md").exists())

    def test_command_wrapper_directory_is_rejected_without_manifest_declaration(self):
        self.write("plugins/demo/commands/example.md", "duplicate skill entry point\n")
        result = self.check(ok=False)
        self.assertIn("ships a commands/ directory", result.stderr)

    def test_command_declaration_is_rejected_in_each_manifest(self):
        for ecosystem in ("codex", "claude", "cursor", "kimi", "antigravity"):
            with self.subTest(ecosystem=ecosystem):
                path = f"plugins/demo/.{ecosystem}-plugin/plugin.json"
                original = (self.root / path).read_text()
                manifest = json.loads(original)
                manifest["commands"] = "./skills/"
                self.json(path, manifest)
                result = self.check(ok=False)
                self.assertIn(f"{ecosystem} manifest declares commands", result.stderr)
                self.write(path, original)

    def test_kimi_mcp_url_must_match_mcp_json(self):
        self.json("plugins/demo/mcp.json", {"mcpServers": {"journal": {"type": "http", "url": "https://a.example/mcp"}}})
        path = "plugins/demo/.kimi-plugin/plugin.json"
        manifest = json.loads((self.root / path).read_text())
        manifest["mcpServers"] = {"journal": {"url": "https://a.example/mcp"}}
        self.json(path, manifest)
        self.check()
        manifest["mcpServers"] = {"journal": {"url": "https://b.example/mcp"}}
        self.json(path, manifest)
        result = self.check(ok=False)
        self.assertIn("mcpServers.journal", result.stderr)

    def test_dotted_mcp_json_must_match_mcp_json(self):
        server = {"mcpServers": {"journal": {"type": "http", "url": "https://a.example/mcp"}}}
        self.json("plugins/demo/mcp.json", server)
        self.json("plugins/demo/.mcp.json", server)
        path = "plugins/demo/.kimi-plugin/plugin.json"
        manifest = json.loads((self.root / path).read_text())
        manifest["mcpServers"] = {"journal": {"url": "https://a.example/mcp"}}
        self.json(path, manifest)
        self.check()
        # Only the dotted file moves, so the Kimi check against mcp.json stays green.
        server["mcpServers"]["journal"]["url"] = "https://b.example/mcp"
        self.json("plugins/demo/.mcp.json", server)
        result = self.check(ok=False)
        self.assertIn(".mcp.json and mcp.json have diverged", result.stderr)

    def test_antigravity_mcp_config_must_match_mcp_json(self):
        self.json("plugins/demo/mcp.json", {"mcpServers": {"journal": {"type": "http", "url": "https://a.example/mcp"}}})
        path = "plugins/demo/mcp_config.json"
        self.json(path, {"mcpServers": {"journal": {"url": "https://a.example/mcp"}}})
        kimi_path = "plugins/demo/.kimi-plugin/plugin.json"
        kimi_manifest = json.loads((self.root / kimi_path).read_text())
        kimi_manifest["mcpServers"] = {"journal": {"url": "https://a.example/mcp"}}
        self.json(kimi_path, kimi_manifest)
        self.check()
        self.json(path, {"mcpServers": {"journal": {"url": "https://b.example/mcp"}}})
        result = self.check(ok=False)
        self.assertIn("mcp_config.json mcpServers.journal", result.stderr)
        self.json(path, {"mcpServers": {"other": {"url": "https://a.example/mcp"}}})
        result = self.check(ok=False)
        self.assertIn("mcp_config.json declares servers", result.stderr)

    def test_missing_baseline_is_an_error(self):
        result = self.check("--baseline", "missing-ref", ok=False)
        self.assertIn("not an available commit", result.stderr)

    def test_release_absent_from_base_is_allowed(self):
        self.git("rm", self.release)
        self.write_skill(None)
        self.git("add", ".")
        tree = self.git("write-tree").stdout.strip()
        base = subprocess.run(["git", "commit-tree", tree, "-p", self.base],
                              cwd=self.root, env=self.env, input="no release\n",
                              capture_output=True, text=True, check=True).stdout.strip()
        self.bump()
        self.check("--baseline", base)

    def test_version_bump_requires_new_changelog_and_hash(self):
        for field, value in (("changelog", "Initial release"), ("version_hash", "0123456789abcdef")):
            with self.subTest(field=field):
                self.bump(**{field: value})
                result = self.check("--baseline", self.base, ok=False)
                self.assertIn(f"{field} is unchanged", result.stderr)

    def test_release_gate_rejects_plugin_edits_additions_and_deletions(self):
        for path, content in (
            (self.skill, "changed instructions\n"),
            ("plugins/demo/skills/example/agents/openai.yaml", "interface: {}\n"),
            ("plugins/demo/rules/a.md", None),
        ):
            with self.subTest(path=path):
                target = self.root / path
                original = target.read_text() if target.exists() else None
                if content is None:
                    target.unlink()
                elif path == self.skill:
                    self.write(path, original + content)
                else:
                    self.write(path, content)
                result = self.check("--baseline", self.base, "--require-release", ok=False)
                self.assertIn("demo: plugin files changed", result.stderr)
                self.assertIn("must increase", result.stderr)
                if original is None:
                    target.unlink()
                else:
                    self.write(path, original)

    def test_release_gate_accepts_complete_bump(self):
        self.bump()
        self.check("--baseline", self.base, "--require-release")

    def test_release_gate_rejects_unchanged_hash_or_changelog(self):
        for field, value in (("changelog", "Initial release"), ("version_hash", "0123456789abcdef")):
            with self.subTest(field=field):
                self.bump(**{field: value})
                result = self.check("--baseline", self.base, "--require-release", ok=False)
                self.assertIn(f"{field} is unchanged", result.stderr)

    def test_release_gate_rejects_version_rollback(self):
        self.bump(version="0.9.0")
        result = self.check("--baseline", self.base, "--require-release", ok=False)
        self.assertIn("must increase", result.stderr)

    def test_release_gate_allows_repository_only_changes_and_new_plugins(self):
        self.write("README.md", "Repository documentation changed\n")
        self.check("--baseline", self.base, "--require-release")
        shutil.copytree(ROOT / "plugins/massdo-skills", self.root / "plugins/massdo-skills")
        self.check("--baseline", self.base, "--require-release")

    def test_release_gate_requires_baseline(self):
        result = self.check("--require-release", ok=False)
        self.assertIn("--require-release requires --baseline", result.stderr)

    def test_release_gate_ci_requires_bump_only_for_main_pr(self):
        self.write_skill(description="Changed skill.")
        self.commit("work in progress")
        event = {"GITHUB_EVENT_NAME": "pull_request", "PR_BASE_SHA": self.base}
        result = self.run_command("./scripts/check-ci.sh", ok=False,
                                  env=event | {"PR_BASE_REF": "main"})
        self.assertIn("demo: plugin files changed", result.stderr)
        self.run_command("./scripts/check-ci.sh", env=event | {"PR_BASE_REF": "staging"})
        self.bump()
        self.run_command("./scripts/check-ci.sh", env=event | {"PR_BASE_REF": "main"})

    def test_release_gate_ci_checks_entire_main_push(self):
        self.write_skill(description="Changed skill.")
        self.commit("plugin change")
        self.write("README.md", "Later repository change\n")
        self.commit("repository change")
        event = {"GITHUB_EVENT_NAME": "push", "PUSH_BEFORE_SHA": self.base,
                 "PUSH_CREATED": "false", "GITHUB_REF": "refs/heads/main"}
        result = self.run_command("./scripts/check-ci.sh", ok=False, env=event)
        self.assertIn("demo: plugin files changed", result.stderr)

    def test_every_skill_must_declare_version_hash(self):
        self.write_skill(None)
        result = self.check(ok=False)
        self.assertIn("declares no version_hash", result.stderr)
        (self.root / self.release).unlink()
        result = self.check(ok=False)
        self.assertIn("declares no version_hash", result.stderr)
        self.write_skill()
        result = self.check(ok=False)
        self.assertIn("publishes no plugin-release.json", result.stderr)

    def test_nestor_dashboard_skill_may_omit_version_hash(self):
        self.add_installers()
        self.run_command(sys.executable, "scripts/validate.py")
        dashboard = self.root / "plugins/nestor/skills/dashboard/SKILL.md"
        original_dashboard = dashboard.read_text()
        self.assertNotIn("version_hash", original_dashboard)
        dashboard.write_text(original_dashboard + '\n{"version_hash": "10000000000000000"}\n')
        result = self.run_command(sys.executable, "scripts/validate.py", ok=False)
        self.assertIn("version_hash does not match", result.stderr)
        dashboard.write_text(original_dashboard)
        tree = self.root / "plugins/nestor/skills/tree/SKILL.md"
        tree.write_text("---\nname: tree\ndescription: Tree.\n---\nBody.\n")
        result = self.run_command(sys.executable, "scripts/validate.py", ok=False)
        self.assertIn("plugins/nestor/skills/tree/SKILL.md: declares no version_hash", result.stderr)

    def test_independent_plugin_stays_hashless_on_later_releases(self):
        plugin = "plugins/massdo-skills"
        shutil.copytree(ROOT / plugin, self.root / plugin)
        self.check()
        self.commit("independent plugin")
        baseline = self.git("rev-parse", "HEAD").stdout.strip()
        path = f"{plugin}/plugin-release.json"
        release = json.loads((self.root / path).read_text())
        self.assertEqual(set(release), {"version", "changelog"})
        self.write(f"{plugin}/skills/answer-short/SKILL.md",
                   (self.root / plugin / "skills/answer-short/SKILL.md").read_text() + "\nNew instructions.\n")
        result = self.check("--baseline", baseline, "--require-release", ok=False)
        self.assertIn("massdo-skills: plugin files changed but version must increase", result.stderr)
        version_prefix, patch_version = release["version"].rsplit(".", 1)
        next_version = f"{version_prefix}.{int(patch_version) + 1}"
        for manifest in (self.root / plugin).glob(".*/plugin.json"):
            data = json.loads(manifest.read_text())
            data["version"] = next_version
            self.json(manifest, data)
        self.json(path, release | {"version": next_version})
        result = self.check("--baseline", baseline, "--require-release", ok=False)
        self.assertIn("changelog is unchanged", result.stderr)
        self.json(path, {"version": next_version, "changelog": "Updated standalone instructions."})
        self.check("--baseline", baseline, "--require-release")
        self.assertEqual(json.loads((self.root / "plugin-release-history.json").read_text()), [])
        (self.root / path).unlink()
        result = self.check("--baseline", baseline, "--require-release", ok=False)
        self.assertIn("massdo-skills: missing plugin-release.json", result.stderr)

    def test_independent_plugin_rejects_reintroduced_references_in_all_resources(self):
        plugin = "plugins/massdo-skills"
        shutil.copytree(ROOT / plugin, self.root / plugin)
        cases = (
            (f"{plugin}/skills/answer-short/SKILL.md", "\nCall NeStOr.\n"),
            (f"{plugin}/skills/articulate/agents/openai.yaml", "\n# nestor dependency\n"),
            (f"{plugin}/skills/extract-signal/references/input.md", 'Send {"version_hash": "0123456789abcdef"}.\n'),
            (f"{plugin}/mcp.json", '{"url":"https://journal.mcp-marketplace.org/mcp"}'),
            (f"{plugin}/nestor.txt", "External service.\n"),
        )
        for path, content in cases:
            with self.subTest(path=path):
                target = self.root / path
                original = target.read_text() if target.exists() else None
                self.write(path, (original or "") + content)
                result = self.check(ok=False)
                self.assertIn("standalone plugin must not reference Nestor or version_hash", result.stderr)
                if original is None:
                    target.unlink()
                else:
                    self.write(path, original)
        path = f"{plugin}/plugin-release.json"
        release = json.loads((self.root / path).read_text())
        for change in ({"version_hash": "0123456789abcdef"}, {"changelog": "Install nestor-beta."}):
            with self.subTest(change=change):
                self.json(path, release | change)
                result = self.check(ok=False)
                self.assertIn("standalone plugin must not reference Nestor or version_hash", result.stderr)
        self.json(path, release)
        self.check()

    def test_history_source_must_match_the_published_release(self):
        self.json("plugin-release-history.json", [{
            "name": "demo", "version": "1.0.0", "version_hash": "ffffffffffffffff",
            "commit": self.base,
            "validation_run": "https://github.com/massdo/massdo-marketplace/actions/runs/1",
        }])
        result = self.check(ok=False)
        self.assertIn("release history disagrees with published source", result.stderr)

    def test_version_bump_must_keep_previous_release_in_history(self):
        self.bump()
        self.json("plugin-release-history.json", [])
        result = self.check("--baseline", self.base, ok=False)
        self.assertIn("must retain the previous release", result.stderr)

    def test_nestor_skills_require_their_own_prefix_and_release_hash(self):
        hashes = {"nestor": "1111111111111111", "nestor-beta": "2222222222222222"}
        self.write_nestor_provenance({
            name: self.write_nestor_plugin(name, version="1.0.0", version_hash=release_hash)
            for name, release_hash in hashes.items()
        })
        for name, prefix in (("nestor", "1"), ("nestor-beta", "2")):
            release_hash = hashes[name]
            self.skill = f"plugins/{name}/skills/example/SKILL.md"
            self.write_skill(prefix + release_hash)
            self.write_nestor_provenance_for_workspace()
            self.check()
            for invalid in (release_hash, ("2" if prefix == "1" else "1") + release_hash, prefix + "ffffffffffffffff"):
                self.write_skill(invalid)
                self.write_nestor_provenance_for_workspace()
                result = self.check(ok=False)
                self.assertIn("version_hash does not match", result.stderr)
            self.write_skill(prefix + release_hash)
            self.write_nestor_provenance_for_workspace()

    def test_ci_compares_multi_commit_push_to_before_sha(self):
        self.bump(changelog="Initial release")
        self.git("add", ".")
        tree = self.git("write-tree").stdout.strip()
        bad = subprocess.run(["git", "commit-tree", tree, "-p", self.base],
                             cwd=self.root, env=self.env, input="bad release\n",
                             capture_output=True, text=True, check=True).stdout.strip()
        self.check("--baseline", bad)
        result = self.run_command("./scripts/check-ci.sh", ok=False, env={
            "GITHUB_EVENT_NAME": "push", "PUSH_BEFORE_SHA": self.base, "PUSH_CREATED": "false",
        })
        self.assertIn("changelog is unchanged", result.stderr)

    def test_ci_pr_and_first_push_baselines(self):
        self.run_command("./scripts/check-ci.sh", env={"GITHUB_EVENT_NAME": "pull_request", "PR_BASE_SHA": self.base})
        zeros = "0" * 40
        self.run_command("./scripts/check-ci.sh", env={"GITHUB_EVENT_NAME": "push", "PUSH_BEFORE_SHA": zeros, "PUSH_CREATED": "true"})
        self.run_command("./scripts/check-ci.sh", ok=False, env={"GITHUB_EVENT_NAME": "push", "PUSH_BEFORE_SHA": zeros, "PUSH_CREATED": "false"})
        self.run_command("./scripts/check-ci.sh", ok=False, env={"GITHUB_EVENT_NAME": "pull_request", "PR_BASE_SHA": ""})

    def test_missing_claude_is_visible_locally_and_fails_ci(self):
        git_path = shutil.which("git")
        (self.bin / "git").symlink_to(git_path)
        self.claude.unlink()
        env = {"PATH": str(self.bin)}
        local = self.check(env=env)
        self.assertIn("skipped", local.stdout)
        ci = self.check(ok=False, env=env | {"CI": "true"})
        self.assertIn("required in CI", ci.stderr)

    def test_claude_nonzero_exit_fails_check(self):
        self.check(ok=False, env={"TEST_CLAUDE_EXIT": "1"})
        self.check(ok=False, env={"TEST_CLAUDE_EXIT": "2"})

    def test_agy_validation_is_optional_and_propagates_failure(self):
        self.check(ok=False, env={"TEST_AGY_EXIT": "1"})
        git_path = shutil.which("git")
        (self.bin / "git").symlink_to(git_path)
        self.agy.unlink()
        env = {"PATH": str(self.bin)}
        local = self.check(env=env)
        self.assertIn("skipped the Antigravity manifest check", local.stdout)
        ci = self.check(env=env | {"CI": "true"})
        self.assertIn("skipped the Antigravity manifest check", ci.stdout)

    def test_invalid_yaml_fails_common_entry_point(self):
        self.write_skill(description="Broken: YAML")
        result = self.check(ok=False)
        self.assertIn("invalid YAML", result.stderr)

    def add_installers(self):
        for plugin_name in ("nestor", "nestor-beta"):
            shutil.copytree(ROOT / f"plugins/{plugin_name}", self.root / f"plugins/{plugin_name}")
        for name in ('install.sh', 'install.ps1', 'uninstall.sh'):
            shutil.copy2(ROOT / name, self.root / name)
        for catalog in ('.agents/plugins/marketplace.json', '.claude-plugin/marketplace.json',
                        '.cursor-plugin/marketplace.json', '.kimi-plugin/marketplace.json'):
            document = json.loads((self.root / catalog).read_text())
            source = json.loads((ROOT / catalog).read_text())
            document['plugins'].extend(entry for entry in source['plugins']
                                       if entry.get('name', entry.get('id')) in ('nestor', 'nestor-beta'))
            self.json(catalog, document)
        self.write_nestor_provenance_for_workspace()

    def test_installer_probe_constants_follow_the_plugin(self):
        self.add_installers()
        self.run_command(sys.executable, 'scripts/validate.py')
        current_version = json.loads((self.root / 'plugins/nestor/plugin-release.json').read_text())['version']
        for name in ('install.sh', 'install.ps1'):
            path = self.root / name
            source = path.read_text(encoding='utf-8-sig')
            for old, new, message in (
                ('https://journal.mcp-marketplace.org/mcp', 'https://other.example/mcp', 'endpoint must match'),
                ('"tree"', '"missing-skill"', 'required skills must match'),
                (current_version, '0.0.1', 'plugin version must match'),
            ):
                with self.subTest(installer=name, drift=message):
                    path.write_text(source.replace(old, new), encoding='utf-8-sig')
                    result = self.run_command(sys.executable, 'scripts/validate.py', ok=False)
                    self.assertIn(name + ': ' + message, result.stderr)
                    path.write_text(source, encoding='utf-8-sig')
        path = self.root / 'uninstall.sh'
        source = path.read_text()
        path.write_text(source.replace('endpoint=https://journal.mcp-marketplace.org/mcp',
                                       'endpoint=https://other.example/mcp'))
        result = self.run_command(sys.executable, 'scripts/validate.py', ok=False)
        self.assertIn('uninstall.sh: endpoint must match', result.stderr)

    def test_plugin_skill_rename_requires_installer_probe_updates(self):
        self.add_installers()
        old = self.root / 'plugins/nestor/skills/tree'
        target = old.with_name('branches')
        old.rename(target)
        path = target / 'SKILL.md'
        path.write_text(path.read_text().replace('name: tree\n', 'name: branches\n'))
        self.write_nestor_provenance_for_workspace()
        result = self.run_command(sys.executable, 'scripts/validate.py', ok=False)
        self.assertIn('required skills must match', result.stderr)
        for name in ('install.sh', 'install.ps1'):
            path = self.root / name
            path.write_text(path.read_text(encoding='utf-8-sig').replace('"tree"', '"branches"'),
                            encoding='utf-8-sig')
        self.run_command(sys.executable, 'scripts/validate.py')

    def build_deterministic_zip(self, archive_path, plugin_root, rel_files):
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for rel in sorted(rel_files):
                info = zipfile.ZipInfo(rel, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, (plugin_root / rel).read_bytes())

    def write_thoth_release(
        self,
        *,
        version="2.7.0",
        source_commit="a" * 40,
        multi_target=False,
        extra_files=None,
    ):
        hosts = ("claude", "antigravity") if multi_target else ("all",)
        targets = []
        for host in hosts:
            spec_entry = thoth_provenance.HOST_SPECS[host]
            plugin_dir = spec_entry["pluginDir"]
            plugin_root = self.root / plugin_dir
            if plugin_root.exists():
                shutil.rmtree(plugin_root)
            manifest = {"name": "thoth", "version": version}
            if host in ("all", "claude"):
                self.json(f"{plugin_dir}/.claude-plugin/plugin.json", manifest)
                self.json(f"{plugin_dir}/plugin.json", manifest)
                self.json(f"{plugin_dir}/.mcp.json", {"mcpServers": {}})
                rel_files = [
                    ".claude-plugin/plugin.json",
                    ".mcp.json",
                    "README.md",
                    "plugin.json",
                    "skills/translate/SKILL.md",
                ]
            else:
                self.json(f"{plugin_dir}/plugin.json", manifest)
                rel_files = [
                    "README.md",
                    "plugin.json",
                    "skills/translate/SKILL.md",
                ]
            self.write(f"{plugin_dir}/README.md", f"Thoth {version} ({host})\n")
            self.write(
                f"{plugin_dir}/skills/translate/SKILL.md",
                "---\nname: translate\ndescription: Translate a document.\n---\nBody.\n",
            )
            for rel, content in (extra_files or {}).get(host, {}).items():
                self.write(f"{plugin_dir}/{rel}", content)
                if rel not in rel_files:
                    rel_files.append(rel)
            rel_files = sorted(rel_files)
            fp = thoth_provenance.plugin_fingerprint(plugin_root, rel_files)
            tmp_zip = self.root / "archives" / f".tmp-{host}.zip"
            self.build_deterministic_zip(tmp_zip, plugin_root, rel_files)
            archive_bytes = tmp_zip.read_bytes()
            archive_sha256 = hashlib.sha256(archive_bytes).hexdigest()
            archive_rel = f"{spec_entry['archivePrefix']}{version}-{archive_sha256[:12]}.zip"
            archive_path = self.root / archive_rel
            tmp_zip.replace(archive_path)
            http_catalog_rel = spec_entry["httpCatalog"]
            self.json(http_catalog_rel, {
                "name": "massdo-marketplace",
                "plugins": [{
                    "name": "thoth",
                    "source": {
                        "source": "archive",
                        "url": f"{thoth_provenance.MARKETPLACE_RAW_BASE}/{archive_rel}",
                        "sha256": archive_sha256,
                    },
                }],
            })
            targets.append({
                "host": host,
                "pluginDir": plugin_dir,
                "fingerprint": fp,
                "archive": archive_rel,
                "archiveSha256": archive_sha256,
                "httpCatalog": http_catalog_rel,
            })
        provenance = {
            "schemaVersion": 1,
            "repository": thoth_provenance.EXPECTED_REPOSITORY,
            "version": version,
            "sourceCommit": source_commit,
            "targets": targets,
        }
        self.json(thoth_provenance.PROVENANCE_FILE, provenance)
        return provenance

    def write_nestor_plugin(self, name, *, version="1.0.0", source_commit="a" * 40,
                            version_hash=None, changelog=None, body="Body.\n", files=None):
        prefix = {"nestor": "1", "nestor-beta": "2"}[name]
        version_hash = version_hash or prefix * 16
        changelog = f"Release {version}" if changelog is None else changelog
        root = f"plugins/{name}"
        for ecosystem in ("antigravity", "claude", "codex", "cursor", "kimi"):
            self.json(f"{root}/.{ecosystem}-plugin/plugin.json", {"name": name, "version": version})
        self.json(f"{root}/.mcp.json", {"mcpServers": {}})
        self.json(f"{root}/plugin-release.json", {
            "version": version, "version_hash": version_hash, "changelog": changelog,
        })
        self.write(f"{root}/skills/example/SKILL.md",
                   "---\nname: example\ndescription: Fixture.\n---\n"
                   f'Pass `{{ "version_hash": "{prefix}{version_hash}" }}`.\n{body}')
        for rel, content in (files or {}).items():
            if isinstance(content, bytes):
                target = self.root / root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            else:
                self.write(f"{root}/{rel}", content)
        plugin_root = self.root / root
        rel_files = [path.relative_to(plugin_root).as_posix()
                     for path in plugin_root.rglob("*") if path.is_file()]
        return {
            "version": version,
            "sourceCommit": source_commit,
            "fingerprint": thoth_provenance.plugin_fingerprint(plugin_root, rel_files),
        }

    def write_nestor_provenance(self, plugins):
        document = {
            "schemaVersion": 1,
            "repository": "https://github.com/massdo/nestor-mcp",
            "plugins": plugins,
        }
        self.json("nestor-release-provenance.json", document)
        return document

    def write_nestor_provenance_for_workspace(self, source_commit="a" * 40):
        plugins = {}
        for name in ("nestor", "nestor-beta"):
            plugin_root = self.root / "plugins" / name
            release = json.loads((plugin_root / "plugin-release.json").read_text(encoding="utf-8"))
            listed = self.git(
                "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", f"plugins/{name}",
            )
            prefix = f"plugins/{name}/"
            rel_files = sorted({
                path[len(prefix):] for path in listed.stdout.split("\0")
                if path.startswith(prefix) and os.path.lexists(self.root / path)
            })
            plugins[name] = {
                "version": release["version"],
                "sourceCommit": source_commit,
                "fingerprint": thoth_provenance.plugin_fingerprint(plugin_root, rel_files),
            }
        return self.write_nestor_provenance(plugins)

    def write_nestor_release(self, **options):
        return self.write_nestor_provenance({
            name: self.write_nestor_plugin(name, **options) for name in ("nestor", "nestor-beta")
        })

    def commit_nestor_release(self, **options):
        document = self.write_nestor_release(**options)
        self.commit("publish nestor", env={"NESTOR_PLUGIN_RELEASE": "1"})
        return document, self.git("rev-parse", "HEAD").stdout.strip()

    def nestor_errors(self, baseline=None):
        with mock.patch.dict(os.environ, self.env, clear=True):
            return "\n".join(nestor_provenance.validate_nestor_provenance(self.root, baseline))

    def assert_nestor_blocked_output(self, result):
        self.assertIn("read-only Nestor paths", result.stderr)
        self.assertIn("https://github.com/massdo/nestor-mcp", result.stderr)
        self.assertIn("pnpm plugin:release", result.stderr)
        self.assertIn("--no-verify", result.stderr)
        self.assertIn("NESTOR_PLUGIN_RELEASE=1", result.stderr)

    def assert_nestor_commit_blocked(self, *args, env=None):
        failed = self.git("commit", "-qm", "blocked", *args, env=env, ok=False)
        self.assert_nestor_blocked_output(failed)

    def stage_noncanonical_entry(self, path, content="non-canonical\n"):
        blob_proc = subprocess.run(
            ["git", "hash-object", "-w", "--stdin"],
            cwd=self.root, env=self.env, input=content, text=True, capture_output=True, check=True,
        )
        self.git("update-index", "--add", "--cacheinfo", f"100644,{blob_proc.stdout.strip()},{path}")

    def test_nestor_lock_uses_shared_commit_lock_and_prepare_commit_msg_hook(self):
        self.assertTrue((ROOT / "scripts/commit_lock.py").is_file())
        hook = ROOT / ".githooks/prepare-commit-msg"
        self.assertTrue(hook.is_file())
        self.assertTrue(os.access(hook, os.X_OK))
        self.assertIn("--lock-only", hook.read_text(encoding="utf-8"))
        self.run_command("./scripts/check-commit.sh", "--lock-only", env={"TEST_CLAUDE_EXIT": "1"})
        for script in ("commit_lock.py", "thoth_provenance.py", "nestor_provenance.py"):
            with self.subTest(missing=script):
                self.git("rm", "-q", "--cached", f"scripts/{script}")
                failed = self.run_command("./scripts/check-commit.sh", "--lock-only", ok=False)
                self.assertIn(f"missing scripts/{script}", failed.stderr)
                self.git("reset", "-q", "HEAD", "--", f"scripts/{script}")

    def test_nestor_lock_blocks_direct_changes_and_release_variable_opens_it(self):
        _, release = self.commit_nestor_release()
        skill = "skills/example/SKILL.md"
        cases = [
            ("edit provenance", lambda: self.write("nestor-release-provenance.json", "{}\n"), True),
            ("delete provenance", lambda: self.git("rm", "-q", "nestor-release-provenance.json"), False),
            ("rename provenance", lambda: self.git("mv", "nestor-release-provenance.json", "moved-prov.json"), False),
            ("provenance casing", lambda: (
                self.git("rm", "-q", "--cached", "nestor-release-provenance.json"),
                self.stage_noncanonical_entry("NESTOR-RELEASE-PROVENANCE.JSON", "{}\n"),
            ), False),
            ("nestor casing", lambda: self.stage_noncanonical_entry("Plugins/Nestor/added.md"), False),
            ("nestor-beta casing", lambda: self.stage_noncanonical_entry("plugins/Nestor-Beta/added.md"), False),
        ]
        for name in ("nestor", "nestor-beta"):
            root = f"plugins/{name}"
            cases += [
                (f"{name} edit", lambda root=root: self.write(f"{root}/{skill}", "edited\n"), True),
                (f"{name} add", lambda root=root: self.write(f"{root}/added.md", "added\n"), True),
                (f"{name} delete", lambda root=root: self.git("rm", "-q", f"{root}/{skill}"), False),
                (f"{name} move out", lambda root=root: self.git("mv", f"{root}/{skill}", "moved.md"), False),
                (f"{name} move in", lambda root=root: self.git("mv", "README.md", f"{root}/README.md"), False),
            ]
        for label, change, stage_all in cases:
            with self.subTest(change=label):
                change()
                if stage_all:
                    self.git("add", "-A")
                self.assert_nestor_commit_blocked()
                self.git("reset", "--hard", "-q", release)
                self.git("clean", "-fdq")
        self.write("README.md", "unrelated\n")
        self.write("plugins/nestor-other.md", "not a Nestor plugin\n")
        self.git("add", ".")
        self.git("commit", "-qm", "unrelated change")

    def test_nestor_release_commit_is_still_validated(self):
        self.commit_nestor_release()
        self.write("plugins/nestor/added.md", "tampered\n")
        self.git("add", ".")
        failed = self.git("commit", "-qm", "tampered", ok=False, env={"NESTOR_PLUGIN_RELEASE": "1"})
        self.assertIn("fingerprint mismatch", failed.stderr)

    def test_nestor_and_thoth_release_variables_never_open_the_other_lock(self):
        self.write_nestor_release()
        self.git("add", ".")
        self.assert_nestor_commit_blocked(env={"THOTH_PLUGIN_RELEASE": "1"})
        self.git("reset", "--hard", "-q", self.base)
        self.git("clean", "-fdq")
        self.write_thoth_release(version="2.7.0")
        self.git("add", ".")
        failed = self.git("commit", "-qm", "blocked", ok=False, env={"NESTOR_PLUGIN_RELEASE": "1"})
        self.assertIn("read-only Thoth paths", failed.stderr)

    def test_nestor_partial_commit_reads_the_temporary_index(self):
        self.commit_nestor_release()
        self.write("plugins/nestor/added.md", "staged\n")
        self.git("add", "plugins/nestor/added.md")
        self.write("README.md", "unrelated\n")
        self.git("commit", "--only", "-qm", "partial", "--", "README.md")
        self.assert_nestor_commit_blocked("--only", "--", "plugins/nestor/added.md")

    def test_nestor_merge_allows_verbatim_and_blocks_edited_squash_cherry_pick_and_revert(self):
        self.git("switch", "-qc", "feature")
        self.write("feature.md", "feature work\n")
        self.commit("feature work")
        feature = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("switch", "-q", "main")
        _, release = self.commit_nestor_release()
        self.git("switch", "-q", "feature")
        self.git("merge", "--no-ff", "--no-edit", "main")
        self.git("reset", "--hard", "-q", feature)
        self.git("merge", "--no-ff", "--no-commit", "main")
        self.git("commit", "-qm", "verbatim merge")
        self.git("reset", "--hard", "-q", feature)
        self.git("merge", "--no-ff", "--no-commit", "main")
        self.write("plugins/nestor/skills/example/SKILL.md", "edited during merge\n")
        self.git("add", ".")
        self.assert_nestor_commit_blocked()
        self.git("merge", "--abort")
        self.git("merge", "--squash", "main")
        self.assert_nestor_commit_blocked()
        self.git("reset", "--hard", "-q", feature)
        self.git("clean", "-fdq")
        cherry = self.git("cherry-pick", "main", ok=False)
        self.assert_nestor_blocked_output(cherry)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), feature)
        self.git("cherry-pick", "--abort")
        self.git("cherry-pick", "--no-commit", "main")
        self.assert_nestor_commit_blocked()
        self.git("reset", "--hard", "-q", feature)
        self.git("clean", "-fdq")
        self.git("switch", "-q", "main")
        reverted = self.git("revert", "--no-edit", release, ok=False)
        self.assert_nestor_blocked_output(reverted)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), release)
        self.git("reset", "--hard", "-q", release)
        self.git("clean", "-fdq")

    def test_prepare_commit_msg_blocks_clean_thoth_cherry_pick_and_revert(self):
        self.git("switch", "-qc", "feature")
        self.write("feature.md", "feature work\n")
        self.commit("feature work")
        feature = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("switch", "-q", "main")
        self.write_thoth_release(version="2.7.0")
        self.commit("release 2.7.0", env={"THOTH_PLUGIN_RELEASE": "1"})
        release = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("switch", "-q", "feature")
        cherry = self.git("cherry-pick", "main", ok=False)
        self.assertIn("read-only Thoth paths", cherry.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), feature)
        self.git("cherry-pick", "--abort")
        self.git("switch", "-q", "main")
        reverted = self.git("revert", "--no-edit", release, ok=False)
        self.assertIn("read-only Thoth paths", reverted.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout.strip(), release)
        self.git("reset", "--hard", "-q", release)
        self.git("clean", "-fdq")

    def test_nestor_fingerprint_matches_the_release_command_vector(self):
        root = "plugins/nestor"
        self.write(f"{root}/.antigravity-plugin/plugin.json", '{"name":"nestor","version":"0.13.0"}\n')
        self.write(f"{root}/.mcp.json",
                   '{"mcpServers":{"nestor":{"url":"https://journal.mcp-marketplace.org/mcp"}}}\n')
        self.write(f"{root}/skills/demo/SKILL.md", "---\nname: demo\ndescription: Demo.\n---\nBody.\n")
        fingerprint, errors = nestor_provenance.published_fingerprint(self.root, "nestor")
        self.assertEqual(errors, [])
        self.assertEqual(
            fingerprint, "sha256:06cd4702cd15bfbab48ac3be84b7b4161743202c68242cbc40d4adff5aa0e9f3"
        )

    def test_nestor_provenance_schema(self):
        document = self.write_nestor_release()
        self.check("--baseline", self.base, "--require-release")
        nestor, beta = document["plugins"]["nestor"], document["plugins"]["nestor-beta"]
        cases = (
            (document | {"schemaVersion": True}, "schemaVersion must be integer 1"),
            (document | {"schemaVersion": 2}, "schemaVersion must be integer 1"),
            (document | {"repository": "https://github.com/other/nestor-mcp"}, "repository="),
            (document | {"extra": 1}, "expected exactly"),
            ({"schemaVersion": 1, "plugins": document["plugins"]}, "expected exactly"),
            (document | {"plugins": []}, "plugins must list exactly"),
            (document | {"plugins": {"nestor": nestor}}, "plugins must list exactly"),
            (document | {"plugins": document["plugins"] | {"demo": nestor}}, "plugins must list exactly"),
            (document | {"plugins": {"nestor": nestor | {"extra": 1}, "nestor-beta": beta}},
             "nestor: keys="),
            (document | {"plugins": {"nestor": nestor, "nestor-beta": {"version": "1.0.0"}}},
             "nestor-beta: keys="),
            (document | {"plugins": {"nestor": nestor | {"version": 100}, "nestor-beta": beta}},
             "nestor: version="),
            (document | {"plugins": {"nestor": nestor | {"version": "1.0.1"}, "nestor-beta": beta}},
             "does not match plugin-release.json"),
            (document | {"plugins": {"nestor": nestor | {"sourceCommit": "A" * 40}, "nestor-beta": beta}},
             "sourceCommit="),
            (document | {"plugins": {"nestor": nestor | {"sourceCommit": "a" * 39}, "nestor-beta": beta}},
             "sourceCommit="),
            (document | {"plugins": {"nestor": nestor | {"fingerprint": "invalid"}, "nestor-beta": beta}},
             "invalid fingerprint format"),
            (document | {"plugins": {"nestor": nestor | {"fingerprint": "sha256:" + "0" * 64},
                                     "nestor-beta": beta}}, "fingerprint mismatch"),
            ([], "must be a JSON object"),
        )
        for mutated, expected in cases:
            with self.subTest(expected=expected, mutated=mutated):
                self.json("nestor-release-provenance.json", mutated)
                self.assertIn(expected, self.nestor_errors())
        self.write("nestor-release-provenance.json", "{invalid\n")
        self.assertIn("invalid JSON", self.nestor_errors())
        (self.root / "nestor-release-provenance.json").unlink()
        (self.root / "nestor-release-provenance.json").symlink_to("README.md")
        self.assertIn("regular non-symlink file", self.nestor_errors())
        (self.root / "nestor-release-provenance.json").unlink()
        self.assertIn("missing", self.nestor_errors())
        self.assertIn("nestor-release-provenance.json", self.check(ok=False).stderr)
        shutil.rmtree(self.root / "plugins/nestor-beta")
        self.assertIn("missing", self.nestor_errors())
        self.assertIn("nestor-release-provenance.json", self.check(ok=False).stderr)
        self.json("nestor-release-provenance.json", document)
        self.assertIn("non-symlink directory", self.nestor_errors())
        (self.root / "plugins/nestor-beta").symlink_to("nestor")
        self.assertIn("non-symlink directory", self.nestor_errors())

    def test_nestor_provenance_covers_every_published_file(self):
        self.write(".gitignore", "__pycache__/\n.DS_Store\nplugins/*/.claude-plugin/types/\n")
        self.commit("update gitignore")
        self.write_nestor_release()
        self.assertEqual(self.nestor_errors(), "")
        manifest = "plugins/nestor/.codex-plugin/plugin.json"
        original = (self.root / manifest).read_text()
        self.write(manifest, original + "\n")
        self.assertIn("nestor: fingerprint mismatch", self.nestor_errors())
        self.write(manifest, original)
        for path, expected in (
            (".hidden", "hidden root entry"),
            (".thoth-plugin/plugin.json", "hidden root entry"),
            ("skills/caf\u00e9.md", "non-ASCII path"),
            ("skills/Thumbs.db", "system"),
            ("desktop.ini", "system"),
            ("skills/._SKILL.md", "system"),
        ):
            with self.subTest(path=path):
                self.write(f"plugins/nestor/{path}", "x\n")
                self.assertIn(expected, self.nestor_errors())
                (self.root / "plugins/nestor" / path).unlink()
        for ds_path in ("plugins/nestor/.DS_Store", "plugins/nestor/skills/.DS_Store"):
            with self.subTest(ds_path=ds_path):
                self.write(ds_path, "junk\n")
                self.git("add", "-f", ds_path)
                self.assertIn("system", self.nestor_errors())
                self.git("rm", "-fq", ds_path)
        link = self.root / "plugins/nestor/link.md"
        link.symlink_to("plugin-release.json")
        self.assertIn("non-regular entry", self.nestor_errors())
        link.unlink()
        self.write("plugins/nestor/.claude-plugin/types/generated.d.ts", "export {};\n")
        self.assertEqual(self.nestor_errors(), "")

    def test_nestor_published_copy_rejects_source_placeholders(self):
        source_changelog = "Source version. The release command writes the published version."
        for text, expected in (
            ("Version 0.0.0.\n", "0.0.0"),
            ("Pass 0000000000000000 on each call.\n", "0000000000000000"),
            ("Pass 10000000000000000 on each call.\n", "0000000000000000"),
            ("Pass 20000000000000000 on each call.\n", "0000000000000000"),
            (f"{source_changelog}\n", source_changelog),
        ):
            with self.subTest(text=text):
                self.write_nestor_release(body=text)
                self.assertIn(expected, self.nestor_errors())
        for field, value, expected in (
            ("version", "0.0.0", "0.0.0"),
            ("version_hash", "0000000000000000", "0000000000000000"),
            ("changelog", source_changelog, source_changelog),
        ):
            with self.subTest(release_field=field):
                self.write_nestor_release(**{field: value})
                self.assertIn(expected, self.nestor_errors())
        self.write_nestor_release(
            changelog="Reject 0.0.0 placeholder in published copies.",
            files={"assets/sample.bin": b"\x000.0.0\x0000000000000000\x00"},
        )
        self.assertEqual(self.nestor_errors(), "")

    def test_nestor_provenance_follows_the_baseline(self):
        document, release = self.commit_nestor_release()
        self.assertEqual(self.nestor_errors(release), "")
        beta = document["plugins"]["nestor-beta"]

        (self.root / "nestor-release-provenance.json").unlink()
        self.assertIn("cannot be deleted", self.nestor_errors(release))

        same_version = self.write_nestor_plugin("nestor", source_commit="b" * 40, body="Changed.\n")
        self.write_nestor_provenance({"nestor": same_version, "nestor-beta": beta})
        self.assertIn("nestor: files changed without a new version", self.nestor_errors(release))

        same_source = self.write_nestor_plugin("nestor", version="1.0.1", body="Changed.\n")
        self.write_nestor_provenance({"nestor": same_source, "nestor-beta": beta})
        self.assertIn("nestor: files changed without a new sourceCommit", self.nestor_errors(release))

        downgraded = self.write_nestor_plugin("nestor", version="0.9.0", source_commit="b" * 40,
                                              body="Downgraded.\n")
        self.write_nestor_provenance({"nestor": downgraded, "nestor-beta": beta})
        self.assertIn("must not downgrade", self.nestor_errors(release))

        published = self.write_nestor_plugin("nestor", version="1.0.1", source_commit="b" * 40,
                                             body="Changed.\n")
        self.write_nestor_provenance({"nestor": published, "nestor-beta": beta})
        self.assertEqual(self.nestor_errors(release), "")

        self.write_nestor_provenance({
            "nestor": published, "nestor-beta": beta | {"sourceCommit": "b" * 40},
        })
        self.assertIn("nestor-beta: entry changed while version '1.0.0' did not",
                      self.nestor_errors(release))

        self.write_nestor_provenance({"nestor": published, "nestor-beta": beta})
        self.write("Plugins/Nestor/extra.md", "non-canonical\n")
        self.stage_noncanonical_entry("Plugins/Nestor/extra.md")
        self.assertIn("non-canonical casing", self.nestor_errors(release))
        self.git("rm", "-fq", "Plugins/Nestor/extra.md")
        self.write("NESTOR-RELEASE-PROVENANCE.JSON", (self.root / "nestor-release-provenance.json").read_text())
        self.stage_noncanonical_entry(
            "NESTOR-RELEASE-PROVENANCE.JSON",
            (self.root / "nestor-release-provenance.json").read_text(),
        )
        self.assertIn("non-canonical casing", self.nestor_errors(release))
        self.git("rm", "-q", "--cached", "NESTOR-RELEASE-PROVENANCE.JSON")

    def test_nestor_change_without_provenance_is_rejected_against_the_baseline(self):
        self.check("--baseline", self.base)
        self.write("plugins/nestor/README.md", "direct edit\n")
        self.assertIn("changed without provenance", self.nestor_errors(self.base))
        self.assertIn("missing", self.nestor_errors())

    def test_thoth_absence_without_protected_changes_passes_and_direct_edits_fail(self):
        self.check("--baseline", self.base)
        for path, content in (
            ("plugins/thoth/README.md", "direct edit\n"),
            ("archives/thoth-2.7.0-0123456789ab.zip", "not a zip"),
            (".claude-plugin/marketplace-http.json", '{"plugins": []}\n'),
        ):
            with self.subTest(path=path):
                self.write(path, content)
                result = self.check("--baseline", self.base, ok=False)
                self.assertIn("protected Thoth paths changed without provenance attestation", result.stderr)
                target = self.root / path
                target.unlink()
                for parent in (target.parent, target.parent.parent):
                    if parent != self.root and parent.exists() and not any(parent.iterdir()):
                        parent.rmdir()

    def test_thoth_pre_commit_lock_blocks_all_protected_families_without_env(self):
        cases = (
            ("plugins/thoth/README.md", "direct\n"),
            ("plugins/thoth-antigravity/README.md", "direct\n"),
            ("archives/thoth-2.7.0-0123456789ab.zip", "zip\n"),
            (".claude-plugin/marketplace-http.json", "{}\n"),
            ("antigravity/marketplace-http.json", "{}\n"),
            ("thoth-release-provenance.json", "{}\n"),
            ("THOTH-RELEASE-PROVENANCE.JSON", "{}\n"),
        )
        for path, content in cases:
            with self.subTest(path=path):
                self.write(path, content)
                self.git("add", path)
                failed = self.git("commit", "-qm", "blocked", ok=False)
                self.assertIn("read-only Thoth paths", failed.stderr)
                self.assertIn("npm run plugin:release -- --commit", failed.stderr)
                self.assertIn("--no-verify", failed.stderr)
                self.assertIn("THOTH_PLUGIN_RELEASE=1", failed.stderr)
                self.git("reset", "--hard", "-q", self.base)
                self.git("clean", "-fdq")

    def test_thoth_release_commit_succeeds_when_valid_and_fails_when_inconsistent(self):
        self.write_thoth_release(version="2.7.0")
        self.commit("release 2.7.0", env={"THOTH_PLUGIN_RELEASE": "1"})
        self.write("plugins/thoth/README.md", "tampered without provenance update\n")
        self.git("add", "plugins/thoth/README.md")
        failed = self.git(
            "commit", "-qm", "tampered", ok=False, env={"THOTH_PLUGIN_RELEASE": "1"}
        )
        self.assertIn("fingerprint mismatch", failed.stderr)

    def test_thoth_partial_commit_only_respects_temporary_index_and_blocks_protected(self):
        self.write_thoth_release(version="2.7.0")
        self.commit("release 2.7.0", env={"THOTH_PLUGIN_RELEASE": "1"})
        self.write("plugins/thoth/README.md", "modified in main index\n")
        self.git("add", "plugins/thoth/README.md")
        self.write("README.md", "unrelated edit 1\n")
        self.git("commit", "--only", "-qm", "partial ok over modified", "--", "README.md")
        self.git("reset", "--hard", "-q", "HEAD")
        self.git("rm", "-q", "plugins/thoth/README.md")
        self.write("README.md", "unrelated edit 2\n")
        self.git("commit", "--only", "-qm", "partial ok over deleted", "--", "README.md")
        self.git("reset", "--hard", "-q", "HEAD")
        self.write("plugins/thoth/README.md", "direct edit\n")
        failed = self.git(
            "commit", "--only", "-qm", "partial blocked", "--", "plugins/thoth/README.md", ok=False
        )
        self.assertIn("read-only Thoth paths", failed.stderr)

    def test_thoth_initial_commit_without_head_blocks_protected_path(self):
        fresh = Path(self.temp.name) / "fresh"
        fresh.mkdir()
        for directory in (".githooks", "scripts"):
            (fresh / directory).mkdir()
        for source in (ROOT / ".githooks").iterdir():
            shutil.copy2(source, fresh / ".githooks" / source.name)
        for name in SCRIPT_NAMES:
            shutil.copy2(ROOT / "scripts" / name, fresh / "scripts" / name)
        (fresh / "plugins/thoth").mkdir(parents=True)
        (fresh / "plugins/thoth/README.md").write_text("direct initial\n", encoding="utf-8")
        for args in (
            ("git", "init", "-q", "-b", "main"),
            ("git", "config", "user.name", "Fixture"),
            ("git", "config", "user.email", "fixture@example.invalid"),
            ("git", "config", "commit.gpgsign", "false"),
            ("git", "config", "core.hooksPath", ".githooks"),
            ("git", "add", "."),
        ):
            subprocess.run(args, cwd=fresh, env=self.env, check=True, capture_output=True, text=True)
        failed = subprocess.run(
            ["git", "commit", "-qm", "initial protected"],
            cwd=fresh, env=self.env, capture_output=True, text=True,
        )
        self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
        self.assertIn("read-only Thoth paths", failed.stderr)

    def test_thoth_merge_allows_verbatim_and_blocks_edited_or_squash(self):
        self.git("switch", "-qc", "feature")
        self.write("feature.md", "feature work\n")
        self.commit("feature work")
        self.git("switch", "-q", "main")
        self.write_thoth_release(version="2.7.0")
        self.commit("release 2.7.0", env={"THOTH_PLUGIN_RELEASE": "1"})
        self.git("switch", "-q", "feature")
        self.git("merge", "--no-ff", "--no-edit", "main")
        self.git("switch", "-q", "main")
        self.write_thoth_release(version="2.7.1", source_commit="b" * 40)
        self.commit("release 2.7.1", env={"THOTH_PLUGIN_RELEASE": "1"})
        self.git("switch", "-q", "feature")
        self.git("merge", "--no-ff", "--no-commit", "main")
        self.write("plugins/thoth/README.md", "edited during merge\n")
        self.git("add", "plugins/thoth/README.md")
        failed = self.git("commit", "-qm", "edited merge", ok=False)
        self.assertIn("read-only Thoth paths", failed.stderr)
        self.git("merge", "--abort")
        self.git("merge", "--no-ff", "--no-commit", "main")
        self.git("commit", "-qm", "verbatim no-commit merge")
        self.git("reset", "--hard", "-q", "HEAD^1")
        self.git("merge", "--squash", "main")
        squash_failed = self.git("commit", "-qm", "squashed thoth", ok=False)
        self.assertIn("read-only Thoth paths", squash_failed.stderr)

    def test_thoth_plugin_fingerprint_matches_reference_vector(self):
        sample = Path(self.temp.name) / "fp-sample"
        (sample / ".claude-plugin").mkdir(parents=True)
        (sample / "skills/translate").mkdir(parents=True)
        (sample / ".claude-plugin/plugin.json").write_text(
            '{"name":"thoth","version":"1.0.0"}\n', encoding="utf-8"
        )
        (sample / ".mcp.json").write_text('{"mcpServers":{}}\n', encoding="utf-8")
        (sample / "README.md").write_text("Thoth\n", encoding="utf-8")
        (sample / "skills/translate/SKILL.md").write_text(
            "---\nname: translate\ndescription: Translate.\n---\n", encoding="utf-8"
        )
        rel_files = [
            "skills/translate/SKILL.md",
            "README.md",
            ".mcp.json",
            ".claude-plugin/plugin.json",
        ]
        self.assertEqual(
            thoth_provenance.plugin_fingerprint(sample, rel_files),
            "sha256:31339c96c67c144c3657093bf22e6a2a92c44133e0fce38d3e736b74c996a0ab",
        )

    def test_thoth_provenance_schema_and_manifest_validations(self):
        provenance = self.write_thoth_release(version="2.7.0")
        self.check("--baseline", self.base)

        bad_schemas = [
            (provenance | {"schemaVersion": True}, "schemaVersion must be integer 1"),
            (provenance | {"repository": "https://github.com/other/thoth"}, "repository="),
            (provenance | {"sourceCommit": "not-a-sha"}, "sourceCommit="),
            (
                provenance | {"targets": [
                    provenance["targets"][0],
                    provenance["targets"][0] | {"host": "claude"},
                ]},
                "target hosts",
            ),
        ]
        for mutated, expected in bad_schemas:
            with self.subTest(expected=expected):
                self.json(thoth_provenance.PROVENANCE_FILE, mutated)
                result = self.check(ok=False)
                self.assertIn(expected, result.stderr)
        self.json(thoth_provenance.PROVENANCE_FILE, provenance)

        self.json(
            thoth_provenance.PROVENANCE_FILE,
            provenance | {"targets": [provenance["targets"][0] | {"fingerprint": "sha256:" + "0" * 64}]},
        )
        self.assertIn("fingerprint mismatch", self.check(ok=False).stderr)
        self.json(thoth_provenance.PROVENANCE_FILE, provenance)

        manifest_path = "plugins/thoth/.claude-plugin/plugin.json"
        original_manifest = (self.root / manifest_path).read_text()
        self.json(manifest_path, {"name": "thoth", "version": "9.9.9"})
        self.assertIn("declares version='9.9.9'", self.check(ok=False).stderr)
        self.write(manifest_path, original_manifest)

    def test_thoth_zip_and_http_catalog_validations(self):
        provenance = self.write_thoth_release(version="2.7.0")
        target = provenance["targets"][0]
        archive_path = self.root / target["archive"]
        original_zip = archive_path.read_bytes()

        archive_path.write_bytes(b"corrupt zip bytes")
        self.assertIn("invalid ZIP archive", self.check(ok=False).stderr)

        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("extra.txt", b"extra")
            for rel in (".claude-plugin/plugin.json", ".mcp.json", "README.md", "plugin.json",
                        "skills/translate/SKILL.md"):
                archive.writestr(rel, (self.root / "plugins/thoth" / rel).read_bytes())
        self.assertIn("unexpected entries", self.check(ok=False).stderr)

        with zipfile.ZipFile(archive_path, "w") as archive:
            for rel in (".claude-plugin/plugin.json", ".mcp.json", "plugin.json",
                        "skills/translate/SKILL.md"):
                archive.writestr(rel, (self.root / "plugins/thoth" / rel).read_bytes())
        self.assertIn("missing plugin files", self.check(ok=False).stderr)

        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("skills/", b"")
            for rel in (".claude-plugin/plugin.json", ".mcp.json", "README.md", "plugin.json",
                        "skills/translate/SKILL.md"):
                archive.writestr(rel, (self.root / "plugins/thoth" / rel).read_bytes())
        self.assertIn("directory entry", self.check(ok=False).stderr)

        with zipfile.ZipFile(archive_path, "w") as archive:
            for rel in (".claude-plugin/plugin.json", ".mcp.json", "README.md", "plugin.json",
                        "skills/translate/SKILL.md"):
                data = b"tampered" if rel == "README.md" else (self.root / "plugins/thoth" / rel).read_bytes()
                archive.writestr(rel, data)
        self.assertIn("differs from plugin file", self.check(ok=False).stderr)

        archive_path.write_bytes(original_zip)
        self.json(
            thoth_provenance.PROVENANCE_FILE,
            provenance | {"targets": [target | {"archiveSha256": "0" * 64}]},
        )
        self.assertIn("SHA-256 mismatch", self.check(ok=False).stderr)

        self.json(
            thoth_provenance.PROVENANCE_FILE,
            provenance | {"targets": [target | {"archive": "archives/thoth-2.7.0-000000000000.zip"}]},
        )
        self.assertIn("expected 'archives/thoth-2.7.0-", self.check(ok=False).stderr)
        self.json(thoth_provenance.PROVENANCE_FILE, provenance)

        catalog_path = target["httpCatalog"]
        original_catalog = json.loads((self.root / catalog_path).read_text())
        self.json(catalog_path, original_catalog | {
            "plugins": [original_catalog["plugins"][0] | {
                "source": original_catalog["plugins"][0]["source"] | {"url": "https://example.invalid/x.zip"},
            }]
        })
        self.assertIn("source.url=", self.check(ok=False).stderr)

        self.json(catalog_path, original_catalog | {
            "plugins": [original_catalog["plugins"][0] | {
                "source": original_catalog["plugins"][0]["source"] | {"sha256": "0" * 64},
            }]
        })
        self.assertIn("source.sha256=", self.check(ok=False).stderr)

        self.json(catalog_path, original_catalog | {
            "plugins": [original_catalog["plugins"][0], {"name": "other", "source": {}}]
        })
        self.assertIn("must list exactly one plugin", self.check(ok=False).stderr)
        self.json(catalog_path, original_catalog)
        self.check()

    def test_thoth_baseline_immutability_and_fingerprint_bypass_guards(self):
        self.write(".gitignore", "__pycache__/\n.DS_Store\nplugins/*/.claude-plugin/types/\n")
        self.commit("update gitignore")
        first = self.write_thoth_release(version="2.7.0", source_commit="1" * 40)
        self.commit("release 2.7.0", env={"THOTH_PLUGIN_RELEASE": "1"})
        release_base = self.git("rev-parse", "HEAD").stdout.strip()
        first_archive = first["targets"][0]["archive"]

        (self.root / thoth_provenance.PROVENANCE_FILE).unlink()
        self.assertIn("cannot be deleted", self.check("--baseline", release_base, ok=False).stderr)
        self.git("checkout", "--", thoth_provenance.PROVENANCE_FILE)

        self.write("plugins/thoth/README.md", "changed without provenance bump\n")
        self.assertIn(
            "without updating thoth-release-provenance.json",
            self.check("--baseline", release_base, ok=False).stderr,
        )
        self.git("checkout", "--", "plugins/thoth/README.md")

        self.write_thoth_release(version="2.6.0", source_commit="2" * 40)
        self.assertIn("must not downgrade", self.check("--baseline", release_base, ok=False).stderr)
        self.git("reset", "--hard", "-q", release_base)
        self.git("clean", "-fdq")

        self.write_thoth_release(version="2.7.1", source_commit="3" * 40)
        (self.root / first_archive).write_bytes(b"rewritten historical archive")
        self.assertIn("cannot be modified or deleted", self.check("--baseline", release_base, ok=False).stderr)
        self.git("checkout", "--", first_archive)
        (self.root / first_archive).unlink()
        self.assertIn("cannot be modified or deleted", self.check("--baseline", release_base, ok=False).stderr)
        self.git("checkout", "--", first_archive)

        extra_bytes = b"second archive payload"
        extra_sha12 = hashlib.sha256(extra_bytes).hexdigest()[:12]
        extra_archive = f"archives/thoth-2.7.2-{extra_sha12}.zip"
        (self.root / extra_archive).write_bytes(extra_bytes)
        self.check("--baseline", release_base)
        (self.root / extra_archive).unlink()

        forged_archive = "archives/thoth-2.7.2-000000000000.zip"
        (self.root / forged_archive).write_bytes(extra_bytes)
        self.assertIn("sha12 mismatch", self.check("--baseline", release_base, ok=False).stderr)
        (self.root / forged_archive).unlink()

        self.write("plugins/thoth/.claude-plugin/types/generated.d.ts", "export {};\n")
        self.check("--baseline", release_base)

        symlink_path = self.root / "plugins/thoth/link.txt"
        symlink_path.symlink_to("README.md")
        self.assertIn("non-regular entry", self.check("--baseline", release_base, ok=False).stderr)
        symlink_path.unlink()

        self.write("plugins/thoth/.extra", "hidden bypass\n")
        self.assertIn("fingerprint-ignored entry", self.check("--baseline", release_base, ok=False).stderr)
        (self.root / "plugins/thoth/.extra").unlink()

        self.write("plugins/thoth/.DS_Store", "junk\n")
        self.git("add", "-f", "plugins/thoth/.DS_Store")
        self.assertIn("fingerprint-ignored entry", self.check("--baseline", release_base, ok=False).stderr)
        self.git("rm", "-fq", "plugins/thoth/.DS_Store")

    def test_thoth_multi_target_claude_and_antigravity_release(self):
        self.write_thoth_release(version="3.0.0", source_commit="c" * 40, multi_target=True)
        self.check("--baseline", self.base, "--require-release")
        self.commit("multi-target release 3.0.0", env={"THOTH_PLUGIN_RELEASE": "1"})
        multi_base = self.git("rev-parse", "HEAD").stdout.strip()

        self.json(
            "plugins/thoth-antigravity/.antigravity-plugin/plugin.json",
            {"name": "thoth", "version": "3.0.0"},
        )
        result = self.check(ok=False)
        self.assertIn(".antigravity-plugin/plugin.json is forbidden", result.stderr)
        shutil.rmtree(self.root / "plugins/thoth-antigravity/.antigravity-plugin")

        self.write("plugins/thoth-antigravity/note.txt", "Call nestor here.\n")
        self.assertIn(
            "standalone plugin must not reference Nestor or version_hash",
            self.check(ok=False).stderr,
        )
        (self.root / "plugins/thoth-antigravity/note.txt").unlink()

        single_prov = self.write_thoth_release(version="3.0.1", source_commit="d" * 40, multi_target=False)
        result = self.check("--baseline", multi_base, ok=False)
        self.assertIn("must match existing Thoth plugin directories", result.stderr)
        self.assertIn("host 'all' forbids antigravity/marketplace-http.json", result.stderr)

        shutil.rmtree(self.root / "plugins/thoth-antigravity")
        self.json(thoth_provenance.PROVENANCE_FILE, single_prov)
        result = self.check("--baseline", multi_base, ok=False)
        self.assertIn("host 'all' forbids antigravity/marketplace-http.json", result.stderr)


class SkillFrontmatter(unittest.TestCase):
    def test_missing_yaml_dependency_fails_explicitly(self):
        result = subprocess.run(
            [sys.executable, "-S", str(ROOT / "scripts/validate_skills.py")],
            text=True, capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PyYAML is required", result.stderr)

    def validate(self, fields):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example/SKILL.md"
            path.parent.mkdir()
            path.write_text(f"---\n{fields}\n---\nBody\n")
            return skills.validate_skill(path)

    def test_main_and_migration_extensions_remain_accepted(self):
        shared = 'name: example\ndescription: Example.\nargument-hint: "[arg]"\ndisable-model-invocation: true'
        self.assertEqual(self.validate(shared + '\npluginVersion: 1.0.0\nantipattern:\n  - example'), [])
        self.assertEqual(self.validate(shared + '\nmetadata:\n  pluginVersion: "1.0.0"'), [])

    def test_skill_size_stops_at_the_antigravity_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example/SKILL.md"
            path.parent.mkdir()
            header = "---\nname: example\ndescription: Example.\n---\n"
            path.write_text(header + "x" * (24_000 - len(header)))
            self.assertEqual(skills.validate_skill(path), [])
            path.write_text(header + "x" * (24_001 - len(header)))
            self.assertIn("24001 bytes", skills.validate_skill(path)[0])

    def test_invalid_shapes_are_rejected(self):
        for fields in (
            'name: example\nname: example\ndescription: Duplicate.',
            'name: other\ndescription: Mismatch.',
            'name: example\ndescription: 123',
            'name: example\ndescription: Valid.\nmetadata:\n  count: 1',
            'name: example\ndescription: Valid.\ndisable-model-invocation: "false"',
            'name: example\ndescription: Valid.\nargument-hint: [arg]',
            'name: example\ndescription: "' + 'x' * 1025 + '"',
            '- not-a-mapping',
        ):
            with self.subTest(fields=fields[:80]):
                self.assertTrue(self.validate(fields))


class OfficialClaudeValidator(unittest.TestCase):
    @unittest.skipUnless(shutil.which("claude"), "Claude CLI is optional locally")
    def test_real_cli_rejects_manifest_schema_error_without_authentication(self):
        with tempfile.TemporaryDirectory(prefix="marketplace-claude-") as directory:
            plugin = Path(directory) / "plugin"
            shutil.copytree(ROOT / "plugins/massdo-skills", plugin)
            env = {k: v for k, v in os.environ.items()
                   if k not in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN")}
            env.update(CLAUDE_CONFIG_DIR=str(Path(directory) / "config"),
                       DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
            command = [shutil.which("claude"), "plugin", "validate", str(plugin), "--strict"]
            valid = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertEqual(valid.returncode, 0, valid.stdout + valid.stderr)
            path = plugin / ".claude-plugin/plugin.json"
            manifest = json.loads(path.read_text())
            manifest["keywords"] = "must be an array"
            path.write_text(json.dumps(manifest))
            invalid = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertEqual(invalid.returncode, 1, invalid.stdout + invalid.stderr)


if __name__ == "__main__":
    unittest.main()
