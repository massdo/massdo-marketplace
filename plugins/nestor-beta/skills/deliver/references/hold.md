# Hold of the delivery

Read this reference at every launch, right after the parameter frame and its minimal reads.
`deliver` takes the hold of its item before any other action, keeps it during the whole
delivery and returns it at the end. [The delivery hold](../../nestor-beta/references/delivery-hold.md)
gives the rules shared by every skill: what to say about a held item, how to keep the proof
private and what to do when the hold is lost. `ship` follows this file too, from section 2, when a
person launches it on a runbook.

Pass the `version_hash` of `SKILL.md` on every Nestor MCP call. When the catalogue has no
`manage_hold` tool, ask the person to reconnect Nestor and stop.

## 1. Before the hold

Refuse first what this skill never delivers: a Task attached to a Plan, a sub-plan, a
cancelled item, an ordinary Task or a runbook that is already closed or an ordinary Task in
review. For a completed code item, first read its pull request on GitHub. These refusals take
nothing, and neither does a delivery whose pull request is already merged: the new code item
that replaces it starts as a free-text idea, as below.

**Runbook already at its pull request.** Without the `ship` parameter, when `pullRequestBoundary` is
`reached`, take nothing either: [runbook.md](runbook.md) ("The pull request boundary") gives the
answer and its two exceptions. When someone holds or has reserved that runbook, say who.

**Free-text idea.** Record it before anything else, so that it can be held: create one
ordinary Task with `create_item`, `backlog: true`, a short title and, as its body, the
person's own text. Its project is the one named in the request, otherwise the one that
[Git gives](../../spec/references/mcp-examples.md#project-inferred-from-git) when `get_project`
finds that exact name. When neither gives a project, ask for it in one question before you
record the idea, and accept « hors projet » / "no project". In `yolo`, record the idea outside
any project without this question and say so in your message. That Task is now the reference:
hold it, then run `spec` on it. When `spec` finds one single non-code action, the same Task
takes the non-code rail. Never create a second Task for the idea.

## 2. Take the hold

```json
{"tool":"manage_hold","arguments":{"version_hash":"24f8b954e1f3b500f","scope":{"mode":"global"},"operation":"acquire","id":"9RbK","stage":"spec","session":{"client":"claude-code","sessionId":null,"host":null,"workingDirectory":"/work/repo"}}}
```

- `stage` is the first stage that you expect (section 4). `client` is the kebab-case name of
  your client; give `null` for each unknown field of `session`.
- Keep the returned `ownership` in this conversation. Every later write of `deliver` on held
  work carries it, such as `git.targetBranch`, `git.workBranch`, a status or a body.
- **Ordinary Task with a linked unfinished runbook:** hold the Task, then add that runbook
  (section 5). When the runbook is held elsewhere, return the hold of the Task, say who holds
  the runbook and stop.
- **Launch that ends at its starting point:** when the reads made after the hold show that
  nothing remains to run or that nothing can start, return the hold just taken, then say so. A
  pending question is not such an end, and neither is, after a takeover, a requested review or
  a blockage: keep the hold and say so (section 6).

## 3. The item is not free

**Held by another delivery.** Say who holds it and offer the choice of
[the delivery hold](../../nestor-beta/references/delivery-hold.md), then stop. After « reprends » /
"take over", replace the execution that you showed:

```json
{"tool":"manage_hold","arguments":{"version_hash":"24f8b954e1f3b500f","scope":{"mode":"global"},"operation":"takeover","id":"9RbK","stage":"build","session":{"client":"claude-code","sessionId":null,"host":null,"workingDirectory":"/work/repo"},"confirmation":{"executionId":"zyxwvutsrqponmlkjihgfe","userConfirmed":true}}}
```

- That answer comes only from the person, after your question. `yolo` never gives it, and
  neither does the launch itself, a "Resume runbook" phrase or an old last activity.
- `id` is the `rootItemId` of the hold that you showed. It is not always the requested item: a
  runbook is not free when another delivery holds one of its targets, and `takeover` on that
  runbook answers `NOT_FOUND`.
- It also covers the inner build and runbook reservations: the takeover has ended them and
  lists them in `releasedReservations`. Do not ask again for them.
- Then read the requested item again. When it does not show the hold just taken, add it with
  `extend` (section 5) before any other write. When `extend` is refused because the item or a
  part of it is held or reserved elsewhere, this section applies to that hold or reservation,
  with `extend` instead of `acquire` at the end. Release a second hold taken over this way just
  before that call: `extend` refuses an item that any other hold covers.
- Then find the starting point. An interrupted build continues at step 3 on its existing branch;
  a Task in review or with a `blockage` follows the suspended build of
  [code-rail.md](code-rail.md). A dirty worktree left by the old session stops the build: show
  what it contains, never discard it.

**Reserved without a hold.** An older plugin leaves a build or runbook reservation alone, and
`acquire` refuses with `details.reservations`. Show every reservation (item, session, date,
execution) and ask one question that names them all; `yolo` does not answer it. After a yes,
for each one in turn: `takeover` with its `executionId` (`manage_build` for a Task, a Plan or
a sub-plan, `manage_runbook` for a runbook), then `release` at once with the returned
ownership. Then call `acquire`. Without a yes, take nothing and stop. An empty list means that
this account cannot read the reserved work: say so and stop.

**Reserved under your own hold.** A build agent that can no longer be continued leaves its
reservation active. Show that reservation and ask the person; `yolo` does not answer. After a
yes, make the two calls above with `manage_build`: `takeover` also carries the `ownership` of
the hold, and `release` the one that `takeover` returned. Then start step 3 again on the same
branch.

## 4. Follow the stages

Record the stage each time it changes, and only then:

| Work | Stage |
| --- | --- |
| Specification | `spec` |
| Specification audit and its corrections | `spec_audit` |
| Build | `build` |
| Code audit and its corrections, `fix:` included | `code_audit` |
| Runbook | `runbook` |
| Non-code rail | `task` |

```json
{"tool":"manage_hold","arguments":{"version_hash":"24f8b954e1f3b500f","scope":{"mode":"global"},"operation":"stage","id":"9RbK","stage":"code_audit","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-hold-proof"}}}
```

With parallel sub-plans, the stage stays `build` until the end of the wave, then becomes
`code_audit`. On the runbook rail, it stays `runbook` during every step.

## 5. Extend the hold and pass the proof

Each new root item born from the held work joins the hold right after its creation, before any
other write on it: an autonomous code Task, a root Plan or a runbook, also when a defect found
during a runbook creates it. `spec` adds those that it creates.

```json
{"tool":"manage_hold","arguments":{"version_hash":"24f8b954e1f3b500f","scope":{"mode":"global"},"operation":"extend","id":"4W1R","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-hold-proof"}}}
```

The original Task stays held with the Plan or the runbook born from it, even when the
reference of the delivery changes.

- **Give the proof** to `spec`, to each agent that runs `build`, to the `merge` of a runbook step,
  which sends it with `close`, and to the `deliver` that delivers the target of a runbook step.
- **Never give it** to an auditor, an advisor or an agent that corrects the code. `add_link`
  and the audit note need no proof.

**A `deliver` that receives a proof** from its caller reads its target first:

- the target shows that same hold: work with the received proof, and never take the hold,
  change its stage or return it. Its caller does it, and a takeover made by its caller counts
  as its own;
- the target shows no hold, because the hold of a runbook does not cover a project that the
  person does not administer: take and return its own hold on that target;
- the target shows another hold: section 3 applies.

## 6. Keep or return the hold

**Keep it** while the delivery waits or fails: a pending question, a requested review (except an
acceptance that counts as completed, [code-rail.md](code-rail.md)), a human or technical wait of
a runbook, a draft pull request with an open question, a failed audit, a failed or blocked
build. End that message by saying that the item stays taken, and that « libère » / "release"
frees it.

**Return it** just before the final message:

- code: the pull request is ready and audited as asked; with sub-plans, every leaf is. The
  next step, `merge` or `ship`, finds the item free and asks for any acceptance that remains;
- non-code: the work is done and recorded in the Task;
- runbook: it is finished or cancelled, or `deliver` stops at the pull request without `ship`. In
  that last case, first release the reservation of the runbook ([runbook.md](runbook.md));
- the person stops or abandons the delivery: first stop the agents that you launched, return
  the hold at once, then say that the item is free.

**With the `ship` parameter:** on a runbook, keep the hold and the reservation: `ship` continues with
them in this conversation and returns the hold at the end. On the code rail, return the hold before
`ship` starts, because `merge` leaves out a Task that a delivery holds.

```json
{"tool":"manage_hold","arguments":{"version_hash":"24f8b954e1f3b500f","scope":{"mode":"global"},"operation":"release","id":"9RbK","ownership":{"executionId":"abcdefghijklmnopqrstuv","proof":"example-hold-proof"}}}
```

At that moment only, a hold that no longer exists (`NOT_FOUND`) does not prevent the end of the
delivery. Before it, a lost hold stops the delivery at once: write nothing more and push nothing
more.
