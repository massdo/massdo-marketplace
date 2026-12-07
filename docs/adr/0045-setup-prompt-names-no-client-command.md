# The setup prompt names no client command

The README gives a prompt to paste in an agent, which reads `setup.md` and installs Nestor in its own app. `setup.md` says what to install, what to preserve and what must be true at the end. It holds no command, no configuration path and no file format of any app: the agent finds them in its app's help and documentation. It does not copy the server URL or the list of skills either: the agent reads them from `plugins/nestor`.

The wizard knows a closed list of apps, and each one needs its own code. The prompt also serves an app this repository has never seen, such as Antigravity, whose plugin command converts the Claude Code plugin. A table of commands would go stale with each client release, and an agent would follow it over its own app's help. With no copied value, validation has nothing to compare, unlike the installers of ADR 0015.

The wizard stays as the second way: its commands are published outside this repository.

Code:

- `setup.md`
- `README.md`: the Install section
- `tests/test_setup_contract.py`
