import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/nestor-beta/skills/doctor/SKILL.md"


def normalized():
    return " ".join(SKILL.read_text().split())


class DoctorContract(unittest.TestCase):
    def test_keeps_footer_only_matching(self):
        text = normalized()
        self.assertIn("no semantic matching between a task and a pull request that resembles it", text)
        self.assertIn("Never match a pull request to such a task by resemblance either.", text)
        self.assertIn("Do not edit repository files, create branches or commit as part of this workflow", text)

    def test_reads_the_template_of_each_task(self):
        text = normalized()
        self.assertIn("Also read each audited task's `template` from `get_item`", text)
        self.assertIn("An ordinary task has no specification: what it asks is read in its title and body", text)

    def test_ordinary_tasks_without_evidence_are_named_with_no_pr_expected(self):
        text = normalized()
        self.assertIn("listed one by one under that count, each with the mention \"no PR expected\"", text)
        self.assertIn("its passed due date, date included. The due date changes neither the group nor the score.", text)
        self.assertIn("5% - `silver_macaw (backup check)`: no PR expected; due date passed (2026-11-14)", text)
        self.assertIn("For code tasks, **No evidence** stays a count", text)

    def test_looks_for_nestor_evidence_and_clues(self):
        text = normalized()
        self.assertIn("with `get_relations`, projection `compact`, and report an incomplete page (`hasMore`)", text)
        self.assertIn("only a note linked to the task by `documents`, found through the relation, never through text",
                      text)
        self.assertIn("the tasks linked by `related-to` that are closed and cited by the footer of a merged pull "
                      "request retained above", text)
        self.assertIn("A clue is never enough on its own: the user judges.", text)

    def test_ordinary_tasks_go_to_user_review_never_to_proposed_closures(self):
        text = normalized()
        self.assertIn("always goes in **Needs user review**, never in **Proposed closures**", text)
        self.assertIn("unless it is in `need_review`: the current rule prevails and it stays in **Needs user review**, "
                      "with the mention \"no PR expected\"", text)
        self.assertIn("An ordinary task without a footer never meets the first condition", text)

    def test_scores_ordinary_tasks_on_their_title_and_body(self):
        text = normalized()
        self.assertIn("its score is the probability that what its title and body ask is accomplished, in view of its "
                      "Nestor evidence and clues", text)
        self.assertIn("5% at most: no Nestor evidence and no clue.", text)
        self.assertIn("70% to 90%: a note linked by `documents` answers what the title and body ask.", text)
        self.assertIn("50% at most: clues alone", text)
        self.assertIn("90% or more: the footer of a merged PR references the task, and the pinned tree satisfies "
                      "all its completion criteria.", text)

    def test_closes_ordinary_tasks_only_on_explicit_selection(self):
        text = normalized()
        self.assertIn("A general approval does not cover ordinary tasks without a footer and closes none of them", text)
        self.assertIn("the line \"Declared done by the user, <YYYY-MM-DD>\"", text)
        self.assertIn("This mention is reserved for ordinary tasks without a footer", text)
        self.assertIn("through the `status` of the `append_body` patch", text)


if __name__ == "__main__":
    unittest.main()
