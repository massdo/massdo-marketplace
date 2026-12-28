# Verification reflexes for code work

Apply these two lightweight reflexes internally while compiling code specifications. They
sharpen what is verified and how, without adding ceremony or lengthening the interview.

## Scope

- Applies strictly to **code Tasks and Plans** (autonomous code Tasks, root Plans, sub-plans,
  and attached code Tasks); **never runbooks**, which keep their own specification rules
  unchanged.
- Adds **zero extra questions** to the interview.
- Keeps the closing message unchanged: the compiled criteria, falsifying cases, and any
  human-judgment list appear when the user asks for `detail` (or requested it during the
  interview).

## Reflex 1: Sort verifiable from non-verifiable points

Before finalizing `doneWhen`, `requirements`, and `verificationPlan`, classify each
requirement or acceptance point:

1. **Already verifiable:** leave it intact.
2. **Vague or non-verifiable — one faithful rewrite attempt:** try **once** to rewrite the
   point into an observable, verifiable criterion that stays faithful to what the user asked,
   and never invent an unrequested constraint, threshold, or rule just to force
   verifiability.
   - *Faithful observable rewrite:* "action easy to find" -> "primary action button is
     visible without scrolling."
   - *Purely subjective point (cannot be rewritten faithfully):* "tone feels warm" or
     "layout feels pleasant" -> do not fabricate a proxy metric; move it directly to
     `For human judgment`.
3. **Where rewritten criteria go:** place every rewritten verifiable criterion in the owning
   code Task's `doneWhen` and cover it with a matching executable check in
   `steps[{action, verification}]` (`steps[].verification`). When the point applies at Plan
   or sub-plan level, reflect it in that Plan's `requirements` and `verificationPlan` as well.
4. **When rewriting fails (`For human judgment`):**
   - Exclude the point from `doneWhen`, `requirements`, and `verificationPlan`.
   - Record it in a short, separate `## For human judgment` section (heading translated into
     the user's language) inside `body` of the **single owning item** only: on the code Task
     for a Task-specific point, or on the Plan/sub-plan for a cross-cutting point. Never
     duplicate the same point across child Tasks.
   - Always open the section with a self-contained one-line non-blocking note (translated
     into the user's language) stating that these points are informational for human review
     after delivery, are non-blocking, must not trigger `need_review` or leave the pull
     request in draft in `build`, and are not a failure reason in `audit`.
   - Omit the section completely when there are no such points.
5. **Preserve server approval invariants:** keep **at least one** verifiable criterion in
   `doneWhen` on every code Task (with executable checks in `steps`) and non-empty
   `requirements` and `verificationPlan` on every Plan and sub-plan so server approval
   succeeds.
6. **Idempotent reruns:** when `spec` reruns on an existing item, replace its existing
   `For human judgment` section in place if points remain, or remove the section entirely if
   none remain — sending `body: null` in `update_item` if removing it leaves `body` empty —
   while preserving all other `body` content untouched.

## Reflex 2: Search for falsifying cases on sensitive rules

For rules touching **access rights, money, data, or state transitions** — and ONLY those
four topics:

- Actively look for concrete cases that would make the rule false.
  - *Example:* for "a customer never pays twice", list double click, network drop, and back
    navigation.
- Record those falsifying cases in the owning code Task's `doneWhen` and cover each one with
  an executable check in `steps[{action, verification}]` (`steps[].verification`).
- Reflect Plan-level or sub-plan-level falsifying cases in that Plan's `verificationPlan`.
- **Do not** run this search on any other topic, even when the rule uses `never` or `always`
  (for example, UI wording, visual layout, or routine naming).

## Out of scope

- No formal proof tools or theorem provers.
- No extra audit pass and no extra agreement or confirmation before saving.
- No changes to `build`, `audit`, or `runbook` skills or workflows.
