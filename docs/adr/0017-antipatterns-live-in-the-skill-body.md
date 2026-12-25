# The Nestor antipatterns are declared once, in the skill body

> Note, 2026-12-25: The rule and the check of the antipatterns now live in `massdo/nestor-mcp`, with the sources of the plugins ([0048](0048-nestor-plugins-are-published-copies.md)). The `nestor` branch of the namesake skill checks is removed from `scripts/validate.py`.

The body of a skill is what a client injects into the conversation. The frontmatter keeps the portable Agent Skills fields only. The antipatterns of the `nestor` skill are the bullets of the `## antipattern` section of its body, and nowhere else.

Validation requires that section and each expected antipattern in it.

Code:

- `scripts/validate.py`: the `nestor` branch of the namesake skill checks
