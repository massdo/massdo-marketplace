# Held deliveries

A delivery that a running `deliver` holds is one line of the report, whatever the status of
its item. For that delivery, these rules win over sections 3 and 4 of `SKILL.md`.
[The delivery hold](../../nestor-beta/references/delivery-hold.md) gives the words to use.

## 1. Read the holds

```json
{"tool":"manage_hold","arguments":{"version_hash":"24f8b954e1f3b500f","scope":{"mode":"project","projectId":"QYQi"},"operation":"list"}}
```

- Each entry of `holds[]` is one delivery: its `roots[]` and its `deliveryHold`. A root can be
  absent from the `active` view, such as a backlog Task or a completed Task whose code is
  being audited.
- Read every root as started work: grouped `get_item`, then `delivery` for a Plan and
  `inspect` for a runbook, then the GitHub cross-check of its pull requests.
- When the call fails, use the `deliveryHold` that the rows of `list_items` carry and mark the
  report partial.

## 2. One line per delivery

- Cite one root: its runbook when it has one, otherwise the last of `roots[]`, the item to
  which the delivery moved.
- Every other root, sub-plan, code task, runbook target, inner build and inner runbook with
  the same `deliveryHold.executionId` belongs to that line. None has its own line.
- A row whose `deliveryHold.executionId` is `null` has no entry in `holds[]`, because this
  account cannot read the held root. Keep its usual line, one per root Plan, and apply
  section 3 with the `deliveryHold` of the row.

## 3. Choose the group

Take the first case that applies:

1. **The delivery waits for the person -> 🔴 waiting (blocked):** a pull request with
   `**Open question:**`, a runbook `blocked` or with `needsHuman: true`, a non-null `blockage`,
   or a task in `need_review`, except an acceptance review that counts as completed (section 4 of
   `SKILL.md`): `deliver` goes on with its audit. Give the expected action and the command of the
   usual row in section 5 of `SKILL.md`, then the mention of the hold.
2. **`deliveryHold.lastActivityAt` is more than 24 hours old -> 🔴 waiting (stalled):** the
   threshold of a build. It applies to every held delivery, a runbook included.
3. **Every other case -> 🟡 in progress:** also when the item is `todo`, `ready_to_build` or in
   the backlog, and when its pull request is ready.

Never present a held delivery as unstarted, ready to build or ready to merge: `deliver`
returns the hold when its work is finished. `lastActivityAt` is the latest activity date that
orders the line.

## 4. Write the line

Use the short mention of the shared rule: the person, the time of the hold and the stage.

> 🔴 `green_heron (tri des factures)` : question ouverte sur la pull request → y répondre ; pris par `deliver`, session de Dorian, depuis 18 h 40, étape build.
> 🔴 `lavender_boa (jeu de test)` : pris par `deliver`, session de Dorian, depuis le 9 décembre à 14 h 05, étape audit du code ; rien n'a bougé depuis le 9 décembre → relancer `/nestor-beta:deliver lavender_boa` et répondre « reprends », ou dire « libère ».
> 🟡 `brown_turtle (export CSV)` : pris par `deliver`, session de Dorian, depuis 22 h 06, étape spec.

In English, the stalled action is: run `/nestor-beta:deliver lavender_boa` again and answer
"take over", or say "release". When the shared rule gives this person neither choice, name who
can act instead of the command.

## 5. Only read

`status` calls `manage_hold` with `list` and no other operation. It releases nothing and takes
nothing over. A « libère » / "release" that the person says after the report is a new request:
it follows section 4 of the shared rule, outside this report.
