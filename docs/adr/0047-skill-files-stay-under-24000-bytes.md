# A SKILL.md stays under 24,000 bytes

Antigravity keeps the first 24,000 bytes of a preloaded skill body and drops the rest, so a longer `SKILL.md` silently loses its last rules there. Every client also loads the whole file each time the skill runs. Parts that serve only some runs live in `references/`, one level deep, and `SKILL.md` says when to read each one.

Validation fails on any `SKILL.md` over 24,000 bytes. Source: https://antigravity.google/docs/skills.

Code:

- `scripts/validate_skills.py`: `MAX_SKILL_BYTES`
