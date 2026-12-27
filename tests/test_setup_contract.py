import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = (ROOT / "setup.md").read_text(encoding="utf-8")
SETUP_BETA = (ROOT / "setup-beta.md").read_text(encoding="utf-8")
SETUP_SKILLS = (ROOT / "setup-skills.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
INSTALLATION_DOC = (ROOT / "docs/installation.md").read_text(encoding="utf-8")
RAW = "https://raw.githubusercontent.com/massdo/massdo-marketplace/main/"
CLIENT_FORBIDDEN_PATTERNS = [
    r"(?<![\w-])claude(?![\w-])",
    r"(?<![\w-])codex(?![\w-])",
    r"(?<![\w-])cursor(?![\w-])",
    r"(?<![\w-])kimi(?![\w-])",
    r"(?<![\w-])agy(?![\w-])",
    r"(?<![\w-])antigravity(?![\w-])",
    r"(?<![\w-])chatgpt(?![\w-])",
    r"(?<![\w-])windsurf(?![\w-])",
    r"(?<![\w-])opencode(?![\w-])",
    r"(?<![\w-])copilot(?![\w-])",
    r"~/\.",
    r"\.(?:claude|codex|cursor|kimi|gemini|agents)\b",
    r"(?<![\w-])/tmp(?![\w-])",
    r"(?<![\w-])curl(?![\w-])",
    r"Invoke-WebRequest",
    r"\bgit\s+clone\b",
    r"github\.com/\S+/tree/",
]


BETA_INVENTORY_SCOPE_PHRASE = "(identity, scope, and source when shown)"


def beta_setup_text_for_skill_check(text):
    return text.replace(BETA_INVENTORY_SCOPE_PHRASE, "")


def extract_prompt_blocks(section):
    return [
        match.group(1).strip()
        for match in re.finditer(r"```text\n(.*?)\n```", section, re.DOTALL)
        if match.group(1).strip().startswith("Install ")
    ]


class SetupContract(unittest.TestCase):
    def test_cited_repository_paths_exist(self):
        expected = {
            "plugins/nestor/mcp.json": SETUP,
            "plugins/nestor/skills": SETUP,
            "plugins/nestor-beta/skills": SETUP_BETA,
            "plugins/massdo-skills/skills": SETUP_SKILLS,
        }
        for path, text in expected.items():
            self.assertIn(f"`{path}`", text)
        for path in re.findall(r"`(plugins/[^`]+)`", SETUP + SETUP_BETA + SETUP_SKILLS):
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).exists())

    def test_nestor_setup_never_mentions_beta(self):
        self.assertNotRegex(SETUP, re.compile("beta", re.IGNORECASE))

    def test_skills_setup_never_leads_to_nestor(self):
        self.assertNotRegex(SETUP_SKILLS, re.compile(r"nestor|setup(-beta)?\.md", re.IGNORECASE))

    def test_nestor_and_beta_setups_never_mention_other_plugins(self):
        other_plugins = sorted(
            path.name
            for path in (ROOT / "plugins").iterdir()
            if path.is_dir() and path.name not in {"nestor", "nestor-beta"}
        )
        self.assertTrue({"massdo-skills", "thoth"}.issubset(set(other_plugins)))
        for filename, text in (("setup.md", SETUP), ("setup-beta.md", SETUP_BETA)):
            for plugin in other_plugins:
                variants = {plugin, plugin.replace("-", " ")}
                for variant in variants:
                    with self.subTest(file=filename, plugin=variant):
                        self.assertNotRegex(
                            text,
                            re.compile(rf"(?<![\w-]){re.escape(variant)}(?![\w-])", re.IGNORECASE),
                        )

    def test_skills_setup_does_not_copy_the_list_of_skills(self):
        skills = [path.parent.name for path in ROOT.glob("plugins/massdo-skills/skills/*/SKILL.md")]
        self.assertTrue(skills)
        for skill in skills:
            with self.subTest(skill=skill):
                self.assertNotIn(skill, SETUP_SKILLS)

    def test_nestor_setup_does_not_copy_the_list_of_skills(self):
        skills = [path.parent.name for path in ROOT.glob("plugins/nestor/skills/*/SKILL.md")]
        allowed = {"nestor"}
        checked = [skill for skill in skills if skill not in allowed]
        self.assertTrue(checked)
        for skill in checked:
            with self.subTest(skill=skill):
                self.assertNotRegex(
                    SETUP,
                    re.compile(rf"(?<![\w-]){re.escape(skill)}(?![\w-])", re.IGNORECASE),
                )

    def test_beta_setup_does_not_copy_the_list_of_skills(self):
        nestor_skills = {path.parent.name for path in ROOT.glob("plugins/nestor/skills/*/SKILL.md")}
        beta_skills = {path.parent.name for path in ROOT.glob("plugins/nestor-beta/skills/*/SKILL.md")}
        shared_skills = nestor_skills & beta_skills
        self.assertEqual(shared_skills, {"check-for-updates"})
        allowed = {"nestor-beta"} | shared_skills
        checked = sorted(beta_skills - allowed)
        self.assertTrue(checked)
        self.assertEqual(SETUP_BETA.count(BETA_INVENTORY_SCOPE_PHRASE), 1)
        checked_text = beta_setup_text_for_skill_check(SETUP_BETA)
        for skill in checked:
            with self.subTest(skill=skill):
                self.assertNotRegex(
                    checked_text,
                    re.compile(rf"(?<![\w-]){re.escape(skill)}(?![\w-])", re.IGNORECASE),
                )

    def test_beta_setup_skill_check_allows_inventory_scope_but_rejects_skill_mentions(self):
        pattern = re.compile(r"(?<![\w-])scope(?![\w-])", re.IGNORECASE)
        self.assertNotRegex(
            beta_setup_text_for_skill_check(
                f"Take inventory {BETA_INVENTORY_SCOPE_PHRASE} before modifying anything."
            ),
            pattern,
        )
        for sample in (
            "Install `scope` from plugins/nestor-beta/skills.",
            "Run /nestor-beta:scope after setup.",
            "Skills include scope and spec.",
        ):
            with self.subTest(sample=sample):
                self.assertRegex(beta_setup_text_for_skill_check(sample), pattern)

    def test_setup_files_name_no_client_commands_or_paths(self):
        setup_files = (
            ("setup.md", SETUP),
            ("setup-beta.md", SETUP_BETA),
            ("setup-skills.md", SETUP_SKILLS),
        )
        for filename, text in setup_files:
            for pattern in CLIENT_FORBIDDEN_PATTERNS:
                with self.subTest(file=filename, pattern=pattern):
                    self.assertNotRegex(text, re.compile(pattern, re.IGNORECASE))

    def test_setups_offer_a_capable_mode_before_manual_steps(self):
        for filename, text in (("setup.md", SETUP), ("setup-skills.md", SETUP_SKILLS)):
            with self.subTest(file=filename):
                choose = re.sub(r"\s+", " ", text.split("\n## Choose how\n", 1)[1].split("\n## ", 1)[0])
                positions = [
                    choose.index(step)
                    for step in (
                        "cannot be configured from this conversation",
                        "the same app has a mode that can",
                        "in this order and let the user pick",
                        "say where",
                        "in conversations like this one, say so instead of guessing",
                        "1. That mode, which installs",
                        "needs the app installed on the user's computer",
                        "paste there the prompt they gave you, and repeat that prompt in full",
                        "2. The app's settings: give the steps to follow",
                        "If there is no such mode, as in a web app, or if you cannot confirm that there is one",
                    )
                ]
                self.assertEqual(positions, sorted(positions))

    def test_nestor_setup_does_not_loop_on_a_sign_in_the_app_does_not_use(self):
        sign_in = SETUP.split("\n## Sign in\n", 1)[1].split("\n## ", 1)[0]
        rules = [re.sub(r"\s+", " ", rule) for rule in re.split(r"\n- ", sign_in)]
        [rule] = [rule for rule in rules if rule.startswith("If sign-in succeeds but")]
        self.assertIn("restart the app once", rule)
        self.assertIn("come back to this one", rule)
        self.assertIn("already signed in and restarted the app and that the tools still ask for it", rule)
        self.assertIn("does not apply when Nestor's tools already worked in this app and stopped later: then start sign-in once", rule)
        self.assertIn("do not start sign-in again", rule)
        self.assertIn("do not remove anything", rule)
        self.assertIn("command line version", rule)
        self.assertIn("web version", rule)
        self.assertIn("still to be checked", rule)

    def test_beta_setup_does_not_require_optional_component_checks(self):
        self.assertNotRegex(SETUP_BETA, re.compile(r"\bhooks?\b", re.IGNORECASE))
        finish = re.sub(r"\s+", " ", SETUP_BETA.split("\n## Finish\n", 1)[1])
        self.assertNotRegex(
            finish,
            re.compile(
                r"\b(?:native|other|optional)\s+components?\b[^.]*\b(?:are|be)\s+(?:enabled|loaded|verified)\b",
                re.IGNORECASE,
            ),
        )
        self.assertRegex(
            finish,
            re.compile(r"optional[^.]*do not (?:look for|check)", re.IGNORECASE),
        )
        self.assertRegex(
            finish,
            re.compile(r"not report their absence as a failure", re.IGNORECASE),
        )

    def test_files_to_open_have_a_full_address(self):
        self.assertIn(f"{RAW}setup.md", SETUP_BETA)
        self.assertIn(f"{RAW}plugins/nestor/mcp.json", SETUP)
        urls = re.findall(re.escape(RAW) + r"\S+", SETUP + "\n" + SETUP_BETA + "\n" + SETUP_SKILLS)
        self.assertTrue(urls)
        for url in urls:
            with self.subTest(url=url):
                self.assertNotRegex(url, r"[.,;:)\]]$", f"Trailing punctuation attached to {url}")
                path = url[len(RAW):]
                self.assertTrue((ROOT / path).is_file())

    def test_server_url_is_read_from_the_plugin(self):
        servers = json.loads((ROOT / "plugins/nestor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertNotIn(servers["nestor"]["url"], SETUP + SETUP_BETA)

    def test_readme_offers_nestor_first_and_folds_the_other_prompts(self):
        install = README.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
        visible, folded = install.split("<details>", 1)
        nestor = re.search(r"```\w*\n(.*?)\n```", visible, re.DOTALL).group(1)
        self.assertTrue(nestor.startswith("Install Nestor in this app"))
        self.assertIn(f"{RAW}setup.md ", nestor)
        self.assertNotIn("beta", visible.lower())
        beta = re.search(r"^Install Nestor Beta in this app.*$", folded, re.MULTILINE).group(0)
        self.assertIn(f"{RAW}setup-beta.md ", beta)
        self.assertNotIn("massdo skills", visible.lower())
        skills = re.search(r"^Install Massdo Skills in this app.*$", folded, re.MULTILINE).group(0)
        self.assertIn(f"{RAW}setup-skills.md ", skills)

    def test_readme_and_installation_doc_share_exact_prompts(self):
        readme_install = README.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
        doc_prompt = INSTALLATION_DOC.split("\n## With a prompt\n", 1)[1].split("\n## ", 1)[0]
        readme_prompts = extract_prompt_blocks(readme_install)
        doc_prompts = extract_prompt_blocks(doc_prompt)
        self.assertEqual(len(readme_prompts), 3)
        self.assertEqual(readme_prompts, doc_prompts)
        for prompt in readme_prompts:
            with self.subTest(prompt=prompt[:40]):
                self.assertIn("raw without summarizing", prompt)
                self.assertIn("HTTP tool", prompt)


if __name__ == "__main__":
    unittest.main()
