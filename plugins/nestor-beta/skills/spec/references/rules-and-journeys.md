# Rule classification and user journeys

Apply these rules internally when preparing code work in `spec`, with or without prior
`scope` framing, for every user and every project using `nestor-beta`.

## Scope

- Applies strictly to **code Tasks and Plans** (autonomous code Tasks, root Plans,
  sub-plans, and attached code Tasks).
- **Never applies to runbooks** (`type: "runbook"` keep their own rules unchanged).
- **Work without business rules or user journeys** (for example, fixing a typo in a text
  string): add **nothing** to the saved specification and add **nothing** to the closing
  message.
- **Zero extra interview questions:** `spec` classifies every business rule on its own
  without asking an extra question during the interview.

## 1. Classify every business rule

Assign each business rule one of three labels:

- **`test`** — when **code decides** deterministically.
  - *Example:* Hugo has no access right, so Claude never receives his message.
- **`eval`** — when **an AI decides** (judgment, recognition, interpretation, or
  classification by a model).
  - *Example:* The sentinel recognizes a trapped message.
- **`test + eval`** — when **both code and an AI have a role**.
  - *Example:* Hugo asks for a deletion without having the right: the AI must recognize the
    deletion request (`eval`), and the code must block the deletion (`test`).

## 2. Place rules in the saved specification

### `test` rules and the code part of `test + eval`

- Translate each `test` rule (and the deterministic code part of every `test + eval` rule)
  into observable criteria in the owning code Task's `specification.doneWhen` and matching
  executable checks in `specification.steps[].verification`.
- For Plan-level or sub-plan-level rules, also reflect them in that Plan's
  `specification.requirements` and `specification.verificationPlan`.

### `eval` rules and the AI part of `test + eval`

- Attach **every** `eval` rule — including a **Plan-level cross-cutting `eval` rule** — to
  the `specification.context` of **exactly one owning code Task**, using a short stable
  label such as `eval: <short name>` (for example, `eval: sentinel trapped-message
  detection`). This single-owner rule ensures `build` never misses a Plan-level eval and
  never creates duplicate eval tasks.
- A Plan's `specification.requirements` may summarize business rules with `[test]`,
  `[eval]`, and `[test + eval]` tags, while each owning code Task's `specification.context`
  remains the single source of truth executed by `build`.
- Accompany the `eval` list in `specification.context` with a self-contained non-blocking
  note (in the user's language) stating for `build` and `audit` that:
  - `eval` rules are deferred to ordinary Nestor tasks created after code delivery and
    written later from real AI responses (never mocked or imagined responses);
  - `build` must never write evals or test `eval` rules;
  - `audit` must never flag deferred `eval` rules as missing-test defects;
  - remaining `eval` rules never block production deployment (never
    `pending: "production_check"`, never `need_review`, never a draft pull request).
- **Strict exclusion from executable fields:** never place `eval` rules (or the AI part of
  `test + eval`) in `doneWhen`, `steps`, or `verificationPlan`. Always preserve server
  approval invariants: keep at least one verifiable criterion in `doneWhen` (with
  executable checks in `steps`) on every code Task, and non-empty `requirements` and
  `verificationPlan` on every Plan and sub-plan.
- **Precedence over Reflex 2 (`verification-reflexes.md`):** this strict exclusion takes
  explicit precedence over Reflex 2's falsifying-case search on access rights, money, data,
  or state transitions. Put falsifying cases in `doneWhen`, `steps`, and `verificationPlan`
  **only** for `test` rules and the code part of `test + eval`. Record adversarial or
  falsifying cases for a sensitive `eval` rule (or the AI part of `test + eval`) inside the
  `eval` note of the owning code Task's `specification.context`, so `build` copies them
  into the deferred Nestor eval task.

## 3. Translate user journeys into `[parcours]` criteria

- **Where journeys come from:** after `scope` framing, user journeys come from `Done when`
  (*C'est réussi quand*); without `scope`, extract them from the stated user outcomes.
- **Code-decided journey:** record an observable criterion containing the exact literal tag
  `[parcours]` (never translate `[parcours]`, whatever the language of the specification or
  tests, so searching `[parcours]` finds every delivered journey) in the owning code Task's
  `doneWhen`, with a matching executable check in `steps[].verification` (and in
  `verificationPlan` when Plan-level).
- **Mixed `test + eval` journey:** limit the `[parcours]` test criterion in
  `doneWhen`/`steps`/`verificationPlan` to the deterministic part decided by code, and
  attach the AI-decided part to the deferred `eval` description in `specification.context`.
- **Purely `eval` journey (only an AI decides, no deterministic code decision):** exclude
  it from `[parcours]` criteria in `doneWhen`, `steps`, and `verificationPlan`, and attach
  it to the deferred `eval` description in the owning code Task's `specification.context`.

## 4. Closing display and in-place correction

- When at least one business rule was classified, show the concise classification list
  (`test`, `eval`, or `test + eval` per rule) in `spec`'s closing message — after the saved
  status and any expected PR / merge-order list, and before `Type detail to see the
  detail.` (or before the full detail if already requested) — so the user can correct any
  entry on the spot.
- When the work has no business rules and no user journeys (for example, fixing a typo),
  omit the classification list completely and leave the closing message unchanged.
- **In-place correction (sole exception to "any other answer changes nothing"):** if the
  user replies to correct a classification (for example, changing a rule between `test`,
  `eval`, and `test + eval`):
  1. Update the saved specification in place with `update_item` using the held matched
     pair, moving the affected criteria, checks, `[parcours]` entries, and `eval` notes
     between `test` and `eval` while keeping at least one verifiable criterion in
     `doneWhen` (and non-empty Plan fields).
  2. Re-approve (`operation: "approve"`) **only if the item was already approved** before
     the correction. **Never** approve an item saved as an explicit draft (`draft, not
     approved`) or with postponed approval (`saved, approval postponed`).
  3. Close again with the updated classification and preserved status.
