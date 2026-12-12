import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate_pstack
import publish_plugin_releases

PSTACK = ROOT / "plugins" / "pstack-agy"
UPSTREAM_CONFIG = ROOT / "scripts" / "pstack" / "upstream.json"
VALID_AGENT_MODELS = {"inherit", "flash_lite", "flash", "pro"}
URL_RE = re.compile(r"https?://[^\s)>\"']+")
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


def extract_frontmatter(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---(?:\n|\Z)", text, re.DOTALL)
    assert match is not None, f"Missing frontmatter in {path}"
    return match.group(1)


def strip_urls(text: str) -> str:
    return URL_RE.sub("", text)


class PstackContractTest(unittest.TestCase):
    def test_manifest_and_release(self):
        manifest_path = PSTACK / ".antigravity-plugin" / "plugin.json"
        self.assertTrue(manifest_path.is_file())
        self.assertFalse((PSTACK / "plugin.json").exists())
        self.assertFalse((PSTACK / ".cursor-plugin").exists())

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("$schema"), "https://antigravity.google/schemas/v1/plugin.json")
        self.assertEqual(manifest.get("name"), "pstack-agy")
        self.assertEqual(manifest.get("displayName"), "PStack-agy")
        self.assertEqual(manifest.get("version"), "1.0.0")
        self.assertEqual(manifest.get("logo"), "assets/logo.png")
        self.assertTrue((PSTACK / "assets" / "logo.png").is_file())
        self.assertIsInstance(manifest.get("suggestedPrompts"), list)
        self.assertGreaterEqual(len(manifest["suggestedPrompts"]), 1)
        self.assertLessEqual(len(manifest["suggestedPrompts"]), 3)

        release = json.loads((PSTACK / "plugin-release.json").read_text(encoding="utf-8"))
        self.assertEqual(set(release.keys()), {"version", "changelog"})
        self.assertEqual(release["version"], "1.0.0")
        self.assertNotIn("pstack-agy", publish_plugin_releases.RELEASE_NAMES)

    def test_skill_and_agent_inventory(self):
        skills = sorted(p.parent.name for p in (PSTACK / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills), 59)
        self.assertNotIn("make-bot-ui", skills)
        self.assertNotIn("swarm", skills)
        self.assertIn("pstack-swarm", skills)
        self.assertFalse((PSTACK / "automations").exists())
        self.assertFalse((PSTACK / "docs" / "guide" / "images").exists())

        swarm_fm = extract_frontmatter(PSTACK / "skills" / "pstack-swarm" / "SKILL.md")
        self.assertRegex(swarm_fm, r"(?m)^name:\s*pstack-swarm\s*$")

        agents = sorted((PSTACK / "agents").glob("*.md"))
        self.assertEqual([a.name for a in agents], ["comment-sicko.md", "poteto-agent.md"])
        for agent in agents:
            fm = extract_frontmatter(agent)
            self.assertRegex(fm, r"(?m)^mainAgent:\s*false\s*$")
            self.assertRegex(fm, r"(?m)^subagent:\s*true\s*$")
            self.assertNotRegex(fm, r"(?m)^is_background:")
            model_match = re.search(r"(?m)^model:\s*(\S+)\s*$", fm)
            if model_match is not None:
                self.assertIn(model_match.group(1), VALID_AGENT_MODELS)

    def test_no_forbidden_cursor_or_nestor_patterns(self):
        bearer = "".join(("Authoriz", "ation: ", "Bearer"))
        forbidden = (
            ("~/.cursor/", re.compile(r"~/\.cursor/")),
            (".cursor/", re.compile(r"(?<!\w)\.cursor/")),
            (".cursor-plugin", re.compile(r"\.cursor-plugin")),
            ("pstack-models.mdc", re.compile(r"pstack-models\.mdc")),
            ("agent-transcripts", re.compile(r"agent-transcripts")),
            (".cursor/projects", re.compile(r"\.cursor/projects")),
            ("is_background:", re.compile(r"(?m)^is_background:")),
            ("../make-bot-ui/", re.compile(r"\.\./make-bot-ui/")),
            ("../swarm/", re.compile(r"\.\./swarm/")),
            ("`/swarm`", re.compile(r"`/swarm`")),
            (bearer, re.compile(re.escape(bearer))),
            ("nestor/version_hash", re.compile(r"nestor|version_hash|journal\.mcp-marketplace\.org", re.I)),
        )
        violations = []
        for sub in ("skills", "agents"):
            for path in sorted((PSTACK / sub).rglob("*")):
                if not path.is_file():
                    continue
                raw = path.read_bytes()
                if b"\x00" in raw:
                    continue
                text = strip_urls(raw.decode("utf-8", errors="ignore"))
                rel = path.relative_to(PSTACK).as_posix()
                for label, pattern in forbidden:
                    if pattern.search(text):
                        violations.append(f"{rel}: forbidden {label}")
        self.assertEqual(violations, [])

        poteto_fm = extract_frontmatter(PSTACK / "skills" / "poteto-mode" / "SKILL.md")
        self.assertNotRegex(poteto_fm, r"(?m)^icon:")
        self.assertNotRegex(poteto_fm, r"(?m)^color:")

        ts_fm = extract_frontmatter(PSTACK / "skills" / "typescript-best-practices" / "SKILL.md")
        self.assertNotRegex(ts_fm, r"(?m)^paths:")

    def test_no_broken_relative_markdown_links(self):
        broken = []
        for md in sorted(PSTACK.rglob("*.md")):
            text = md.read_text(encoding="utf-8")
            for match in LINK_RE.finditer(text):
                href = match.group(1)
                target = re.split(r"[#?]", href, maxsplit=1)[0]
                if not target or ":" in target or target.startswith(("#", "/")):
                    continue
                if target.endswith(".md") and not (md.parent / target).is_file():
                    broken.append(f"{md.relative_to(PSTACK)}: {href}")
        self.assertEqual(broken, [])

    def test_adapter_terms_coverage_and_swarm_allowlist(self):
        files = generate_pstack.read_on_disk(PSTACK)
        detected = generate_pstack.classify_skills(files)
        adapter_text = (PSTACK / "docs" / "harness" / "antigravity.md").read_text(encoding="utf-8")
        missing_terms = []
        missing_line = []
        for skill, used in detected.items():
            if not used:
                continue
            skill_text = (PSTACK / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            if generate_pstack.ADAPTER_LINE not in skill_text:
                missing_line.append(skill)
            for key in used:
                if key not in adapter_text:
                    missing_terms.append((skill, key))
        self.assertEqual(missing_line, [])
        self.assertEqual(missing_terms, [])

        config = json.loads(UPSTREAM_CONFIG.read_text(encoding="utf-8"))
        for skill_name in config["swarmAuthorizedSkills"]:
            self.assertIn(f"`{skill_name}`", adapter_text)
        self.assertEqual(len(config["swarmAuthorizedSkills"]), 7)

    def test_setup_pstack_has_no_normative_fast_suffix(self):
        text = (PSTACK / "skills" / "setup-pstack" / "SKILL.md").read_text(encoding="utf-8")
        forbidden_patterns = (
            r"\bclaude-opus-5-5-[a-z0-9-]*-fast\b",
            r"\bclaude-[a-z0-9-]+-fast\b",
            r"always runs its `-fast` slug",
            r"ends in `-fast`",
            r"before a trailing `fast`",
        )
        for pattern in forbidden_patterns:
            self.assertNotRegex(text, re.compile(pattern, re.IGNORECASE))
        for expected in (
            "claude-opus-5-5-high",
            "claude-opus-5-5-medium",
            "claude-opus-5-5-low",
            "gemini-4-neon-xhigh",
            "gemini-4-neon-high",
            "gemini-4-neon-medium",
        ):
            self.assertIn(expected, text)

    def test_readme_triage_table_matches_generated_skills_and_adapter_lines(self):
        readme = (PSTACK / "README.md").read_text(encoding="utf-8")
        section_marker = "## Skill triage table (60 upstream skills)"
        self.assertIn(section_marker, readme)
        section = readme.split(section_marker, 1)[1]

        rows = {}
        for line in section.splitlines():
            match = re.match(r"^\| `([^`]+)` \| ([^|]+) \| ([^|]+) \|$", line)
            if match is None:
                continue
            upstream_name = match.group(1)
            self.assertNotIn(upstream_name, rows)
            rows[upstream_name] = match.group(2).strip()

        self.assertEqual(len(rows), 60)

        config = json.loads(UPSTREAM_CONFIG.read_text(encoding="utf-8"))
        excluded_skills = {
            rel.split("/", 1)[1]
            for rel in config.get("exclude", [])
            if rel.startswith("skills/") and len(rel.split("/")) == 2
        }
        renames = dict(config.get("skillRenames", {}))

        expected_installed = set()
        for upstream_name, status in rows.items():
            if upstream_name in excluded_skills:
                self.assertEqual(status, "**Excluded**")
                self.assertFalse((PSTACK / "skills" / upstream_name).exists())
                continue

            actual_name = renames.get(upstream_name, upstream_name)
            expected_installed.add(actual_name)
            if upstream_name in renames:
                self.assertTrue(
                    status.startswith(f"**Renamed to `{actual_name}`**"),
                    f"Unexpected rename status for {upstream_name}: {status}",
                )
            else:
                self.assertIn(
                    status,
                    {"Kept", "Kept + adapter", "Adapted", "Adapted + adapter"},
                    f"Unexpected status for {upstream_name}: {status}",
                )

            skill_md = PSTACK / "skills" / actual_name / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing generated skill {actual_name}")
            has_adapter = generate_pstack.ADAPTER_LINE in skill_md.read_text(encoding="utf-8")
            status_has_adapter = "+ adapter" in status
            self.assertEqual(
                status_has_adapter,
                has_adapter,
                f"Adapter mismatch in README for {upstream_name} (status={status!r}, has_adapter={has_adapter})",
            )

        actual_installed = {p.parent.name for p in (PSTACK / "skills").glob("*/SKILL.md")}
        self.assertEqual(expected_installed, actual_installed)

    def test_token_footprint_and_readme_provenance(self):
        self.assertFalse((PSTACK / "rules").exists())
        total_fm_chars = 0
        invocable_fm_chars = 0
        for skill in sorted((PSTACK / "skills").glob("*/SKILL.md")):
            fm = extract_frontmatter(skill)
            total_fm_chars += len(fm)
            if "disable-model-invocation: true" not in fm:
                invocable_fm_chars += len(fm)
        for agent in sorted((PSTACK / "agents").glob("*.md")):
            fm = extract_frontmatter(agent)
            total_fm_chars += len(fm)
            invocable_fm_chars += len(fm)
        self.assertLess(total_fm_chars, 25_000)
        self.assertLess(invocable_fm_chars, 4_000)

        config = json.loads(UPSTREAM_CONFIG.read_text(encoding="utf-8"))
        readme = (PSTACK / "README.md").read_text(encoding="utf-8")
        for expected in (
            config["repository"],
            config["commit"],
            config["upstreamVersion"],
            "MIT",
            "Lauren Tan",
            "agy plugin install ./massdo-marketplace/plugins/pstack-agy",
            "`bun`",
            "`gh`",
            "`jq`",
            "`rg`",
            "20,000",
        ):
            self.assertIn(expected, readme)

    def test_worktree_audit_does_not_misclassify_active_worktree_as_safe(self):
        script = PSTACK / "skills" / "poteto-mode" / "scripts" / "worktree-audit.sh"
        self.assertTrue(script.is_file())
        self.assertTrue(os.access(script, os.X_OK))

        with tempfile.TemporaryDirectory(prefix="pstack-wt-") as td:
            base = Path(td)
            repo = base / "repo"
            wt = base / "wt-active"
            repo.mkdir()
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

            def git(*args, cwd=repo):
                return subprocess.check_output(
                    ["git", *args], cwd=cwd, env=env, text=True
                ).strip()

            git("init", "-q", "-b", "main")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            git("config", "commit.gpgsign", "false")
            (repo / "README.md").write_text("hi\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "init")
            head = git("rev-parse", "HEAD")
            git("update-ref", "refs/remotes/origin/main", head)
            git("worktree", "add", "-q", "-b", "merged-branch", str(wt), "main")

            def run_audit(transcripts_dir: Path) -> list[str]:
                run_env = dict(env)
                run_env["PSTACK_TRANSCRIPTS_DIR"] = str(transcripts_dir)
                out = subprocess.check_output(
                    ["bash", str(script), "-b", "origin/main", str(repo)],
                    env=run_env,
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
                rows = [
                    line.split("\t")
                    for line in out.splitlines()
                    if line and not line.startswith("#") and not line.startswith("SIZE\t")
                ]
                self.assertEqual(len(rows), 1)
                return rows[0]

            missing_dir = base / "no-such-transcripts"
            row_missing = run_audit(missing_dir)
            self.assertEqual(row_missing[6], "unknown")
            self.assertEqual(row_missing[7], "verify-recent-chat")

            active_dir = base / "transcripts-active"
            conv_dir = active_dir / "conv-1" / ".system_generated" / "logs"
            conv_dir.mkdir(parents=True)
            real_wt = str(wt.resolve())
            (conv_dir / "transcript.jsonl").write_text(
                json.dumps({"cwd": f"{real_wt}/file.txt"}) + "\n", encoding="utf-8"
            )
            row_active = run_audit(active_dir)
            self.assertEqual(row_active[7], "verify-recent-chat")

            empty_dir = base / "transcripts-empty"
            empty_dir.mkdir()
            row_empty = run_audit(empty_dir)
            self.assertEqual(row_empty[7], "safe")

    def test_generator_check_determinism_on_minimal_fixture(self):
        with tempfile.TemporaryDirectory(prefix="pstack-gen-") as td:
            base = Path(td)
            src = base / "upstream" / "pstack"
            out = base / "out"
            overlay = base / "overlay"
            patches = base / "patches"
            patches.mkdir()

            (src / "skills" / "demo").mkdir(parents=True)
            (src / "skills" / "demo" / "SKILL.md").write_text(
                "---\nname: demo\ndescription: Demo skill\n---\n\n# Demo\n\n"
                "Use `Task` and `.cursor/skills/verify-app/` and [`/swarm`](../swarm/SKILL.md).\n",
                encoding="utf-8",
            )
            (src / "skills" / "swarm").mkdir(parents=True)
            (src / "skills" / "swarm" / "SKILL.md").write_text(
                "---\nname: swarm\ndescription: Use for /swarm, fan out.\n---\n\n# Swarm\n\nBody.\n",
                encoding="utf-8",
            )
            (src / "skills" / "make-bot-ui").mkdir(parents=True)
            (src / "skills" / "make-bot-ui" / "SKILL.md").write_text(
                "---\nname: make-bot-ui\ndescription: Excluded\n---\n\n# Excluded\n",
                encoding="utf-8",
            )

            (overlay / "docs" / "harness").mkdir(parents=True)
            (overlay / "docs" / "harness" / "antigravity.md").write_text(
                "# Adapter\n\n`Task` | Run another pstack skill\n",
                encoding="utf-8",
            )

            cfg = base / "upstream.json"
            cfg.write_text(
                json.dumps(
                    {
                        "repository": "https://github.com/cursor/plugins",
                        "subpath": "pstack",
                        "commit": "c6a1d764ee9eb0308ee099e17c04e566c76128b9",
                        "exclude": ["skills/make-bot-ui"],
                        "skillRenames": {"swarm": "pstack-swarm"},
                        "patches": [],
                    }
                ),
                encoding="utf-8",
            )

            common = [
                sys.executable,
                str(ROOT / "scripts" / "generate_pstack.py"),
                "--source",
                str(base / "upstream"),
                "--output",
                str(out),
                "--config",
                str(cfg),
                "--overlay",
                str(overlay),
                "--patches-dir",
                str(patches),
                "--allow-unverified-source",
            ]
            subprocess.run(common, check=True, capture_output=True, text=True)
            self.assertFalse((out / "skills" / "make-bot-ui").exists())
            self.assertTrue((out / "skills" / "pstack-swarm" / "SKILL.md").is_file())
            demo_text = (out / "skills" / "demo" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(".agents/skills/verify-app/", demo_text)
            self.assertIn("../pstack-swarm/SKILL.md", demo_text)
            self.assertIn(generate_pstack.ADAPTER_LINE, demo_text)

            check_ok = subprocess.run(common + ["--check"], capture_output=True, text=True)
            self.assertEqual(check_ok.returncode, 0, check_ok.stderr)

            (out / "skills" / "demo" / "SKILL.md").write_text("drifted\n", encoding="utf-8")
            check_drift = subprocess.run(common + ["--check"], capture_output=True, text=True)
            self.assertNotEqual(check_drift.returncode, 0)


if __name__ == "__main__":
    unittest.main()
