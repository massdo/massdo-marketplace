import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = (ROOT / "setup.md").read_text(encoding="utf-8")
SETUP_BETA = (ROOT / "setup-beta.md").read_text(encoding="utf-8")
RAW = "https://raw.githubusercontent.com/massdo/massdo-marketplace/main/"


class SetupContract(unittest.TestCase):
    def test_cited_repository_paths_exist(self):
        expected = {
            "plugins/nestor/mcp.json": SETUP,
            "plugins/nestor/skills": SETUP,
            "plugins/nestor-beta/skills": SETUP_BETA,
        }
        for path, text in expected.items():
            self.assertIn(f"`{path}`", text)
        for path in re.findall(r"`(plugins/[^`]+)`", SETUP + SETUP_BETA):
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).exists())

    def test_nestor_setup_never_mentions_beta(self):
        self.assertNotRegex(SETUP, re.compile("beta", re.IGNORECASE))

    def test_beta_setup_starts_from_the_nestor_setup(self):
        self.assertIn("`setup.md`", SETUP_BETA)

    def test_server_url_is_read_from_the_plugin(self):
        servers = json.loads((ROOT / "plugins/nestor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertNotIn(servers["nestor"]["url"], SETUP + SETUP_BETA)

    def test_readme_install_starts_with_one_prompt_per_plugin(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install = readme.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
        prompts = re.findall(r"```\w*\n(.*?)\n```", install, re.DOTALL)[:2]
        expected = (("Nestor", "setup.md"), ("Nestor Beta", "setup-beta.md"))
        for prompt, (name, file) in zip(prompts, expected, strict=True):
            with self.subTest(name=name):
                self.assertTrue(prompt.startswith(f"Install {name} in this app"))
                self.assertIn(f"{RAW}{file} ", prompt)


if __name__ == "__main__":
    unittest.main()
