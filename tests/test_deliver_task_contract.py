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
