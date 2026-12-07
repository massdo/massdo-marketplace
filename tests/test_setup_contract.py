import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "setup.md"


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


if __name__ == "__main__":
    unittest.main()
