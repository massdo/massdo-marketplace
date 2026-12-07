import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "setup.md"
SETUP_BETA = ROOT / "setup-beta.md"
RAW = "https://raw.githubusercontent.com/massdo/massdo-marketplace/main/"


class SetupContract(unittest.TestCase):
    def test_cited_repository_paths_exist(self):
        paths = re.findall(r"`(plugins/[^`]+)`", SETUP.read_text(encoding="utf-8"))
        self.assertIn("plugins/nestor/mcp.json", paths)
        self.assertIn("plugins/nestor/skills", paths)
        self.assertIn("plugins/nestor-beta/skills", paths)
        for path in paths:
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).exists())

    def test_server_url_is_read_from_the_plugin(self):
        servers = json.loads((ROOT / "plugins/nestor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertNotIn(servers["nestor"]["url"], SETUP.read_text(encoding="utf-8"))

    def test_readme_install_starts_with_one_prompt_per_plugin(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install = readme.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
        prompts = re.findall(r"```\w*\n(.*?)\n```", install, re.DOTALL)[:2]
        for prompt, name in zip(prompts, ("Nestor", "Nestor Beta"), strict=True):
            with self.subTest(name=name):
                self.assertTrue(prompt.startswith(f"Install {name} in this app"))
                self.assertIn(SETUP_URL, prompt)


if __name__ == "__main__":
    unittest.main()
