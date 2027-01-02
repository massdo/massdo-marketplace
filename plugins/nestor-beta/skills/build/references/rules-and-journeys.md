# Rule classification and user journeys in build

Apply these rules during every `build` execution, for every user and every project using
`nestor-beta`. They apply prospectively to new work: do not retroactively rewrite tests
that were written before this rule existed.

## 1. Automated tests and `[parcours]` tests during implementation

- **Write `test` checks alongside the code:** for every rule classified `test` and for the
  deterministic code part of every `test + eval` rule, write automated tests in the same
  change as the production code.
- **Never write evals or invent AI responses:** `build` never writes evals and never
  fabricates, simulates, or mocks AI answers to verify an `eval` rule. Evals are written
  **after** code delivery from **real AI responses** only.
- **One literal `[parcours]` test per code-verifiable user journey:** for each user
  journey criterion in the active code Task's specification, write an automated test whose
  name or title contains the exact literal tag `[parcours]`. Never translate `[parcours]`
  into another language, so searching `[parcours]` in the test suite finds every delivered
  journey.
  - On a mixed `test + eval` journey, keep the `[parcours]` test strictly on the
    deterministic part decided by code; leave the AI-decided part to the deferred eval task.
  - Do not force a purely `eval` journey (where only an AI decides) into a `[parcours]`
    test.

## 2. When a new change modifies an existing user journey

When the active change alters a user journey already covered by a `[parcours]` test:

1. Update the existing `[parcours]` test to match the new behavior.
2. Add a section to the pull request description — **above** the `nestor tasks:` footer —
   titled `Modified journey` (in French: `Parcours modifié`, matching the PR's language)
   showing the old and new behavior (`Before` / `After`, or `Avant` / `Après` in French).
3. **Never stop or block on this change:** modifying an existing journey does not pause
   `build`, does not trigger `need_review`, and does not put the pull request in draft. The
   reviewer sees the before-and-after summary before merging.

## 3. Deferred Nestor eval tasks after `release`

### When to create eval tasks (and when not to)

Run this step **immediately after `manage_build(operation: "release")` succeeds** — never
before `release` — and **only** when both conditions hold:

1. At least one delivered owning code Task carries an `eval` rule (or AI part of
   `test + eval`) in its `specification.context`. When **no** rule is classified `eval`,
   create nothing.
2. The delivered selection ended in one of these **exact three outcomes**:
   - `review: "none"` (completed);
   - `review: "accepted"` (human acceptance recorded);
   - a **terminal** `review: "requested"` with `reviewRequest.kind: "acceptance"`, where
     all three conditions of [review requests](execution-details.md#review-requests) hold
     (nothing remains to build in the selection, the delivery ends in `main`, and
     `staging-pending` is absent).

**Never create eval tasks** when:

- `reviewRequest.kind` is `"decision"`;
- an `acceptance` review is **non-terminal** (other Tasks remain in the selection, the
  delivery does not end in `main`, or `staging-pending` is active);
- the build stopped on a blockage, error, or interruption without verified delivery;
- no rule is classified `eval`.

**Never block production for an eval:** a remaining `eval` never blocks deployment to
production. Never mark an `eval` criterion with `pending: "production_check"`, never set
`review: "requested"` (`need_review`) for an `eval`, and never put or keep the pull
request in draft because an `eval` remains to be written.

### Which delivered code Tasks to scan

Collect the delivered owning code Tasks of the selection: every Task that reached
`completed`, plus the code Task in status `need_review` when the selection ended on a
terminal `acceptance` review. Each owning code Task's `specification.context` is the
single source of truth for its `eval` rules (do not duplicate rules listed on a parent
Plan), and that owning code Task is the target for both `get_relations` and `add_link`.

### Deduplicate, create, link, and report

For each delivered owning code Task that declares one or more `eval` rules:

1. **Deduplicate through paginated `get_relations`:** call `get_relations` with
   `ref: owningTaskId`, `kinds: ["related-to"]`, the owning Task's `scope`, and
   `version_hash`. Follow every page while `hasMore` is `true` using the returned `cursor`.
   Inspect every linked ordinary Task that is not cancelled, not archived, and not trashed:
   if its title or excerpt already matches the `eval` label (read up to 5 candidate Tasks
   in one grouped `get_item` call with `known: null` when the 160-character excerpt is not
   enough), skip creating a duplicate.
2. **Create one ordinary task per remaining eval:** call `create_item` in the owning code
   Task's project scope (`{ "mode": "project", "projectId": "<projectId>" }`), or
   `{ "mode": "global" }` when the owning Task is outside any project. Pass only ordinary
   task fields (`type: "task"`, `title`, `body`, `scope`, `version_hash`) — **omit**
   `template`, `planId`, `specification`, `git`, `backlog`, `scheduledAt`, and `ownership`.
   - `title`: clear action title containing the eval label (for example `Faire l'eval de la
     sentinelle` or `Write the sentinel eval`).
   - `body`: state the exact `eval` rule label and expected AI decision (including any
     purely-`eval` journey, AI part of a mixed journey, and adversarial cases from
     `specification.context`), state that the eval must be written from **real AI
     responses** after code delivery (never imagined or mocked), and include the PR URL.
3. **Link the new eval task to the delivered code Task:** call `update_item` with
   `operation: "add_link"`, `id: newEvalTaskId`, `expectedVersion` and `expectedEtag` from
   the `create_item` response, `kind: "related-to"`, `sourceId: newEvalTaskId`
   (`id === sourceId`), and `targetId: owningTaskId`, **omitting `ownership`**. Addressing
   the new eval task with its own pair avoids version conflicts when adding multiple links
   and works after `release` even while the owning code Task stays under a `deliveryHold`.
4. **Report in the closing message:** cite every created eval task using Nestor's item
   citation rule. If creating or linking any eval task fails, report that failure clearly
   instead of hiding it.

## MCP call examples

Create the ordinary eval task in the owning code Task's scope (here project `TFdO`; use
`{ "mode": "global" }` if outside any project):

```json
{
  "tool": "create_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "project", "projectId": "TFdO" },
    "type": "task",
    "title": "Write the sentinel trapped-message eval",
    "body": "Eval rule: eval: sentinel trapped-message detection.\nWrite this eval from real AI responses after code delivery, never from imagined or mocked responses.\nAdversarial cases to check: obfuscated prompt injection, indirect tool request.\nPR: https://github.com/example/repository/pull/42"
  }
}
```

Link the new eval task (`8UvB`) to the delivered owning code Task (`7TxA`) with
`id === sourceId` and no `ownership`:

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "project", "projectId": "TFdO" },
    "id": "8UvB",
    "operation": "add_link",
    "expectedVersion": 1,
    "expectedEtag": "example-new-eval-etag",
    "kind": "related-to",
    "sourceId": "8UvB",
    "targetId": "7TxA"
  }
}
```
