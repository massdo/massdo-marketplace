# Contract tests check documented shapes, not server behavior

> Note, 2026-12-25: The contract tests of the `nestor-beta` skills now live in `massdo/nestor-mcp`, with the sources of the plugins ([0048](0048-nestor-plugins-are-published-copies.md)). The tests and the captured catalogues listed below are removed from this repository.

The skills of `nestor-beta` document JSON requests for the journal server; this repository ships no MCP implementation. The MCP schemas are captured from `client.listTools()` on an isolated Journal server and stored as fixtures. The Spec and Next-tasks tests validate the documented requests, and the Build tests the documented inputs and outputs, against a captured catalogue. `test_audit_contract.py` and `test_deliver_task_contract.py` check their skill's invocation policy, not the catalogue. These tests do not check selection, ownership, progression, approval or build policies: that behavior belongs to the Journal's own focused tests.

The Build and Spec checks share the captured schemas. `test_audit_contract.py` and `test_deliver_task_contract.py` add their own directory to `sys.path`, because `python3 -m unittest tests.test_audit_contract` runs from the root, where the sibling module they import is not importable.

Code:

- `tests/test_build_contract.py`
- `tests/test_next_tasks_contract.py`
- `tests/test_spec_contract.py`
- `tests/test_audit_contract.py`
- `tests/test_deliver_task_contract.py`
