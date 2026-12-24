import pathlib
import unittest

SKILL = pathlib.Path(__file__).resolve().parents[1] / "plugins/nestor-beta/skills/ship/SKILL.md"
SUBSECTION = "### Repository merge and check instructions"
NEXT_SUBSECTION = "### Title and Nestor footer"
READ_LIMIT = 24_000


def flat(text):
    return " ".join(text.split())


class ShipContract(unittest.TestCase):
    def setUp(self):
        self.raw = SKILL.read_text(encoding="utf-8")
        self.text = flat(self.raw)
        self.subsection = flat(self.raw[self.raw.index(SUBSECTION):
                                        self.raw.index(NEXT_SUBSECTION)])
        self.merges = flat(self.raw[self.raw.index("## 4. Propose, then merge"):
                                    self.raw.index("## 5. Finish")])
        self.never = flat(self.raw[self.raw.index("## What this skill never does"):
                                   self.raw.index("## 1. Take inventory")])
        self.references = {path.name: flat(path.read_text(encoding="utf-8"))
                           for path in sorted((SKILL.parent / "references").glob("*.md"))}

    def test_repository_instructions_come_before_the_footer_checks_and_the_read_limit(self):
        data = self.raw.encode("utf-8")
        position = data.index(SUBSECTION.encode("utf-8"))
        self.assertLess(position, data.index(NEXT_SUBSECTION.encode("utf-8")))
        self.assertLess(position, READ_LIMIT)

    def test_repository_instructions_override_the_default_commands_only(self):
        self.assertIn("On `main`", self.subsection)
        self.assertIn("never in the PR", self.subsection)
        self.assertIn("take precedence over this skill's default commands, "
                      "never over the user's agreement, GitHub's protections or "
                      "the title and footer checks", self.subsection)
        self.assertIn("own merge command** replaces `gh pr merge`", self.subsection)

    def test_local_ci_comes_before_github_actions(self):
        self.assertIn("**(b) Local CI comes first.**", self.subsection)
        self.assertIn("that script is the one to use", self.subsection)
        self.assertIn("unless the merge command, an active hook, or a GitHub check that is "
                      "required or already green on this head runs it", self.subsection)
        self.assertIn("Let optional GitHub Actions run, without waiting", self.subsection)
        self.assertIn("4. Run the local CI that (b) of section 2 calls for once per head",
                      self.merges)

    def test_github_actions_serve_when_nothing_tests_locally(self):
        self.assertIn("**(c) When nothing tests locally, GitHub Actions.**", self.subsection)
        self.assertIn("launched by the proposed action, unless it publishes or deploys",
                      self.subsection)
        self.assertIn("3. Launch the CI the action announced, then wait", self.merges)

    def test_a_failing_repository_means_has_no_fallback(self):
        self.assertIn("a means of the repository fails or cannot run here", self.merges)
        self.assertIn("Never fall back to another means", self.merges)

    def test_default_merge_stays_locked_on_the_verified_head(self):
        self.assertIn("--match-head-commit <headRefOid>", self.merges)

    def test_ship_never_merges_through_the_github_api(self):
        self.assertIn("It never merges through the GitHub API itself "
                      "(REST or GraphQL via `gh api`)", self.never)

    def test_ship_launches_only_announced_ci_and_never_hinders_github_actions(self):
        self.assertIn("It never adds a label or launches a workflow without agreement to an "
                      "action that names it, and never cancels or disables GitHub Actions",
                      self.never)

    def test_list_mode_runs_no_check(self):
        self.assertIn("In `list`, launch nothing", self.subsection)
        self.assertIn("In `list`, it never mutates remote or local state, a pull request's "
                      "title and description included, runs checks or merge/release steps",
                      self.never)

    def test_list_mode_reads_without_writing(self):
        text = self.references["list.md"]
        self.assertIn("Never fetch, check out, create or remove a worktree, write a file, run a "
                      "build, a test or a local CI, launch a workflow, or change anything remote",
                      text)
        self.assertIn("GIT_OPTIONAL_LOCKS=0", text)

    def test_release_effects_are_known_before_any_merge(self):
        section = flat(self.raw[self.raw.index("## 3. Recognize the release procedure"):
                                self.raw.index("## 4. Propose, then merge")])
        self.assertIn("the user has to know before agreeing", section)
        self.assertIn("(references/release.md)", section)
        text = self.references["release.md"]
        self.assertIn("must drop the `nestor tasks:` line and any trailing agent attribution "
                      "block after it", text)
        self.assertIn("never moved, deleted or recreated", text)

    def test_every_reference_file_is_linked_with_its_condition(self):
        table = self.raw[self.raw.index("| File | Read it when |"):
                         self.raw.index("**After a compaction")]
        for name in self.references:
            with self.subTest(reference=name):
                self.assertIn(f"(references/{name})", table)

    def test_ship_names_no_particular_repository(self):
        lowered = " ".join([self.text, *self.references.values()]).lower()
        for name in ("nestor-mcp", "nestor-bench", "thoth", "lead-generator",
                     "massdo-marketplace"):
            with self.subTest(repository=name):
                self.assertNotIn(name, lowered)


if __name__ == "__main__":
    unittest.main()
