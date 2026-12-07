# The setup prompt names no client command

The README gives two prompts to paste in an agent, one for Nestor and one for Nestor Beta. Each makes it read its own file, `setup.md` or `setup-beta.md`, and install that plugin in its own app. These files say what to install, what to preserve and what must be true at the end. They hold no command, no configuration path and no file format of any app: the agent finds them in its app's help and documentation. They do not copy the server URL or the list of skills either: the agent reads them from `plugins/nestor` and `plugins/nestor-beta`.

`setup.md` never mentions Nestor Beta, so an agent asked for Nestor cannot install Nestor Beta by misreading it. The README keeps the Nestor Beta prompt in a folded block, away from the one for Nestor, so that nobody copies the wrong one. `setup-beta.md` starts from `setup.md`, because the Beta skills use Nestor's server, and adds only what is specific to Nestor Beta.

The wizard knows a closed list of apps, and each one needs its own code. The prompt also serves an app this repository has never seen, such as Antigravity, whose plugin command converts the Claude Code plugin. A table of commands would go stale with each client release, and an agent would follow it over its own app's help. With no copied value, validation has nothing to compare, unlike the installers of ADR 0015.

The wizard stays as the second way: its commands are published outside this repository.

Code:

- `setup.md`, `setup-beta.md`
- `README.md`: the Install section
- `tests/test_setup_contract.py`
