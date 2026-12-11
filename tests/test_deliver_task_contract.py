import re
import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_spec_contract import ROOT, skills

SKILL = ROOT / "plugins/nestor-beta/skills/deliver-task"


class DeliverTaskContract(unittest.TestCase):
    def test_an_agent_can_invoke_the_skill(self):
        self.assertEqual(skills.validate_skill(SKILL / "SKILL.md"), [])
        frontmatter = re.match(r"---\n(.*?)\n---", (SKILL / "SKILL.md").read_text(), re.DOTALL)
        self.assertNotIn("disable-model-invocation", yaml.safe_load(frontmatter.group(1)))
        interface = yaml.safe_load((SKILL / "agents/openai.yaml").read_text())
        self.assertIs(interface["policy"]["allow_implicit_invocation"], True)
        self.assertIn("$nestor-beta:deliver-task", interface["interface"]["default_prompt"])

    def test_defaults_to_main_and_fast_forwards_clean_worktrees_without_asking(self):
        normalized = " ".join((SKILL / "SKILL.md").read_text().split())
        self.assertIn("`main` by default — never ask to confirm `main`", normalized)
        self.assertIn("stated in plain words in the request", normalized)
        self.assertIn("`git merge --ff-only origin/<target>` without asking when the working tree is clean", normalized)
        self.assertIn("--path-format=absolute --git-dir", normalized)
        self.assertNotIn("else ask", normalized)
