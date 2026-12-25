import json
import re
import unittest

import yaml
from jsonschema import Draft202012Validator

from test_spec_contract import CATALOG, ROOT, skills, validate_example

BUILD = ROOT / "plugins/nestor-beta/skills/build"


def examples(field="arguments"):
    documented = [json.loads(block) for path in BUILD.rglob("*.md")
                  for block in re.findall(r"```json\n(.*?)\n```", path.read_text(), re.DOTALL)]
    for example in documented:
        if set(example) not in ({"tool", "arguments"}, {"tool", "result"}):
            raise ValueError("Example must name its tool and arguments or result")
    return [example for example in documented if field in example]


class BuildContract(unittest.TestCase):
    def test_examples_cover_the_published_operations(self):
        documented = examples()
        operations = CATALOG["inputSchemas"]["manage_build"]["properties"]["operation"]["enum"]
        self.assertEqual({example["arguments"]["operation"] for example in documented
                          if example["tool"] == "manage_build"}, set(operations))
        for example in documented:
            with self.subTest(tool=example["tool"], operation=example["arguments"]["operation"]):
                validate_example(example)

    def test_documented_responses_match_the_catalogue(self):
        documented = examples("result")
        self.assertTrue(documented)
        for example in documented:
            validator = Draft202012Validator(CATALOG["outputSchemas"][example["tool"]])
            response = example["result"]
            with self.subTest(item=response["item"]["type"]):
                validator.validate(response)

    def test_references_are_valid_and_an_agent_can_invoke_the_skill(self):
        self.assertEqual(skills.validate_skill(BUILD / "SKILL.md"), [])
        frontmatter = re.match(r"---\n(.*?)\n---", (BUILD / "SKILL.md").read_text(), re.DOTALL)
        self.assertNotIn("disable-model-invocation", yaml.safe_load(frontmatter.group(1)))
        interface = yaml.safe_load((BUILD / "agents/openai.yaml").read_text())
        self.assertIs(interface["policy"]["allow_implicit_invocation"], True)
        self.assertIn("$nestor-beta:build", interface["interface"]["default_prompt"])

    def test_a_pull_request_with_an_open_question_stays_in_draft(self):
        normalized = " ".join((BUILD / "SKILL.md").read_text().split())
        deliver = normalized[normalized.index("## 4. Deliver"):normalized.index("## 5. Block")]
        resume = normalized[normalized.index("## 5. Block"):normalized.index("## User messages")]
        messages = normalized[normalized.index("## User messages"):]
        for section in (deliver, resume):
            self.assertIn("by the `nestor-beta` skill's open-question rule", section)
        self.assertIn("otherwise open it normally", deliver)
        self.assertIn("`gh pr view --json url,state,isDraft,", deliver)
        self.assertIn("in draft exactly when an open question remains", deliver)
        self.assertIn("leave a PR drafted for another reason as it is", deliver)
        self.assertLess(deliver.index("first put the PR in draft with its question"),
                        deliver.index('then record `review: "requested"`'))
        self.assertIn("Without an open PR, never create one to ask the question.", resume)
        self.assertIn("remove the question and mark the PR ready", resume)
        self.assertIn("cite that question instead of proposing the merge", messages)

    def test_an_answer_reaches_the_pull_request_of_completed_work(self):
        normalized = " ".join((BUILD / "SKILL.md").read_text().split())
        prepare = normalized[normalized.index("## 1. Read"):normalized.index("## 2. Validate")]
        resume = normalized[normalized.index("## 5. Block"):normalized.index("## User messages")]
        self.assertIn("stop before reserve or Git, except to apply the answer to an open question "
                      "as section 5 describes.", prepare)
        self.assertIn("then stop before Git. One exception: when its open PR carries an open question "
                      "and the user's answer is given, apply that answer by the `nestor-beta` skill's "
                      "open-question rule, without rebuilding the Task or reserving again, then stop.",
                      resume)
