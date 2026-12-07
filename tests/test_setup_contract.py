import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = (ROOT / "setup.md").read_text(encoding="utf-8")
SETUP_BETA = (ROOT / "setup-beta.md").read_text(encoding="utf-8")
SETUP_SKILLS = (ROOT / "setup-skills.md").read_text(encoding="utf-8")
RAW = "https://raw.githubusercontent.com/massdo/massdo-marketplace/main/"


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

    def test_skills_setup_does_not_copy_the_list_of_skills(self):
        skills = [path.parent.name for path in ROOT.glob("plugins/massdo-skills/skills/*/SKILL.md")]
        self.assertTrue(skills)
        for skill in skills:
            with self.subTest(skill=skill):
                self.assertNotIn(skill, SETUP_SKILLS)

    def test_files_to_open_have_a_full_address(self):
        self.assertIn(f"{RAW}setup.md.", SETUP_BETA)
        self.assertIn(f"{RAW}plugins/nestor/mcp.json.", SETUP)
        for path in re.findall(re.escape(RAW) + r"([\w./-]*\w)", SETUP + SETUP_BETA):
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).is_file())

    def test_server_url_is_read_from_the_plugin(self):
        servers = json.loads((ROOT / "plugins/nestor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertNotIn(servers["nestor"]["url"], SETUP + SETUP_BETA)

    def test_readme_offers_nestor_first_and_folds_the_other_prompts(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install = readme.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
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


if __name__ == "__main__":
    unittest.main()
