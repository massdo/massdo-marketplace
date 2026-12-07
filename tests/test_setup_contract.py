import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "setup.md"
SETUP_URL = "https://raw.githubusercontent.com/massdo/massdo-marketplace/main/setup.md"


class SetupContract(unittest.TestCase):
    def test_cited_repository_paths_exist(self):
        paths = re.findall(r"`(plugins/[^`]+)`", SETUP.read_text(encoding="utf-8"))
        self.assertIn("plugins/nestor/mcp.json", paths)
        self.assertIn("plugins/nestor/skills", paths)
        for path in paths:
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).exists())

    def test_server_url_is_read_from_the_plugin(self):
        servers = json.loads((ROOT / "plugins/nestor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertNotIn(servers["nestor"]["url"], SETUP.read_text(encoding="utf-8"))

    def test_readme_install_starts_with_the_prompt(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install = readme.split("\n## Install\n", 1)[1].split("\n## ", 1)[0]
        first_block = re.search(r"```\w*\n(.*?)\n```", install, re.DOTALL)
        self.assertIn(SETUP_URL, first_block.group(1))


if __name__ == "__main__":
    unittest.main()
