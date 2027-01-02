# MCP fields and examples

Use these examples when preparing calls. They describe input shapes, not writes to run
verbatim: replace sample ids, repository, version and ETag with confirmed values. Each
JSON block names the tool and its arguments. Always send this skill's `version_hash`
and the resolved scope. Read the current catalogue if it differs from these examples.

Plans use `type: "plan"`, `parentPlanId` and the Plan specification fields. Code Tasks
use `type: "task"`, `template: "code"`, `planId`, the Task specification fields and
justified dependencies. `parentTaskId` is the historical ordinary Task hierarchy and
does not replace either Plan membership field. Type is immutable.

## Project inferred from Git

Without `project:`, the workspace's Git repository gives the name of the project:

1. Work from the repository root, not from the current directory — a subdirectory and a
   linked worktree must give the same answer as the root of the reference repository.
2. Read the `origin` remote and keep the last segment of its URL, without a `.git` suffix.
   Recognize the usual HTTPS, SSH and SCP forms, with or without the suffix.
3. With no `origin`, use the name of the repository root directory — never the arbitrary
   directory name of a linked worktree standing in for another project.

## Idea with one deliverable

Create an autonomous code Task in the backlog. Its repository belongs to the Task.

```json
{
  "tool": "create_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "type": "task",
    "title": "Reject invalid export dates",
    "template": "code",
    "backlog": true,
    "git": { "repository": "https://github.com/example/project" },
    "specification": {
      "context": "The CSV export accepts an invalid date; reject it before querying records.",
      "steps": [
        { "action": "Validate the export date and test the rejection path.", "verification": "pnpm test -- export-date" }
      ],
      "doneWhen": ["An invalid export date returns the documented validation error."]
    }
  }
}
```

Approve it next, with the pair this creation returned.

## Idea with several deliverables

Create the root Plan first. Plans accept no `backlog`, `scheduledAt` or `template`.
Keep a cohesive Plan that fits in one reviewable PR flat with direct code Tasks. When the
work warrants several PRs, create own-git sub-plans top-down with `parentPlanId` and
`git: {}` (without `repository`, which belongs only on the root Plan) on every
intermediate group and leaf. Respect non-mixed structure: a Plan holds either direct code
Tasks or own-git sub-plans, never both and never a mix of own-git and legacy sub-plans
(keep legacy mode by omitting `git` on an existing Plan that already has a completed
direct Task or completed legacy sub-plan). Each sub-plan fills the same six specification
fields for its own scope and inherits the root repository.

```json
{
  "tool": "create_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "type": "plan",
    "title": "Export dated records",
    "git": { "repository": "https://github.com/example/project" },
    "specification": {
      "objective": "Export the selected date's records to CSV.",
      "requirements": ["Reject invalid dates.", "Export only records on the selected date."],
      "architecture": "Validate the input in the export use case and serialize its selected records.",
      "dataHandling": "Read existing records; keep no additional persistent data.",
      "errorHandling": "Return the documented validation error before querying an invalid date.",
      "verificationPlan": ["pnpm test -- export-date", "pnpm test -- csv-export"]
    }
  }
}
```

For a multi-PR Plan, create each own-git sub-plan (groups and leaves) top-down with
`parentPlanId` and `git: {}` (no `repository` field):

```json
{
  "tool": "create_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "type": "plan",
    "title": "Validate export date input",
    "parentPlanId": "4W1R",
    "git": {},
    "specification": {
      "objective": "Reject invalid dates before querying records.",
      "requirements": ["Reject malformed or out-of-range dates."],
      "architecture": "Add date validation to the export input parser.",
      "dataHandling": "Validate input in memory without storing new state.",
      "errorHandling": "Return the documented validation error on invalid dates.",
      "verificationPlan": ["pnpm test -- export-date"]
    }
  }
}
```

Attach each complete code Task to the returned Plan id. New Tasks carry `backlog: true`;
attached Tasks inherit the repository and need no duplicate Git context. Save dependencies
once all ids are known:

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "id": "5X2T",
    "operation": "patch",
    "expectedVersion": 1,
    "expectedEtag": "0123456789abcdef0123456789abcdef",
    "patch": {
      "dependencies": [{ "taskId": "6Y3U", "justification": "Needs validated dates before selecting records for CSV." }]
    }
  }
}
```

Approve the root Plan once its whole subtree is saved.

## Existing Plan

Read the complete current subtree. `depth` is limited to six; read hidden subtrees until
`truncated` and `hiddenChildCount` no longer leave members unread. Then use `get_item`
for full member content and matched preconditions, including completed work to preserve.

```json
{
  "tool": "get_tree",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "rootItemId": "4W1R",
    "depth": 6,
    "verbose": true
  }
}
```

Patch the existing Plan's structured `specification` without changing its id or parent.
Prepare all remaining sub-plans and code Tasks before approval. Approval uses the latest
pair after all these writes; a child's change can invalidate its ancestor's approval.
An approved Plan keeps its approval until such a saved change: do not reset it first,
and approve the Plan again after the writes.

## Existing Task

Refine the same deliverable. This example specialises a `todo` ordinary Task with no
parent or subtasks, keeping its type and planning. For an attached code Task, keep its `planId`
and inherited repository instead of supplying the autonomous Git context below.

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "id": "5X2T",
    "operation": "patch",
    "expectedVersion": 3,
    "expectedEtag": "0123456789abcdef0123456789abcdef",
    "patch": {
      "template": "code",
      "git": { "repository": "https://github.com/example/project" },
      "specification": {
        "context": "The CSV export accepts an invalid date; reject it before querying records.",
        "steps": [{ "action": "Validate the export date and test the rejection path.", "verification": "pnpm test -- export-date" }],
        "doneWhen": ["An invalid export date returns the documented validation error."]
      }
    }
  }
}
```

An ordinary Task with a parent, children or an incompatible status cannot be converted
to code by this call. Report the domain restriction instead of clearing those fields.

An approved code Task takes only its changed fields, such as this `specification`, without
`template` or `git`. The saved change revokes its approval and that of its ancestor Plans:
approve the Task again, and an ancestor only when its complete subtree is within the
requested scope and prepared. Otherwise report the ancestor's revoked approval.

A standalone Task holding several deliverables keeps its type. Create the root Plan with
the repository first, then attach the Task to it; an attached Task sends no `git`.
Never patch `type` or migrate historical Task children automatically.

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "id": "5X2T",
    "operation": "patch",
    "expectedVersion": 3,
    "expectedEtag": "0123456789abcdef0123456789abcdef",
    "patch": {
      "template": "code",
      "planId": "4W1R",
      "specification": {
        "context": "The CSV export accepts an invalid date; reject it before querying records.",
        "steps": [{ "action": "Validate the export date and test the rejection path.", "verification": "pnpm test -- export-date" }],
        "doneWhen": ["An invalid export date returns the documented validation error."]
      }
    }
  }
}
```

## Item held by `deliver`

When `deliver` gave the proof of its hold, add that `ownership` to every `update_item` call
on the held work, approval included, and to every `create_item` call inside a held Plan. Keep
the proof as [the delivery hold](../../nestor-beta/references/delivery-hold.md) says.

A root item created from the held item is not held yet: an autonomous code Task, a root Plan
or a runbook. Add it to the hold right after its creation, before its approval, its members,
its steps, its links or the attachment of the Task:

```json
{
  "tool": "manage_hold",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "operation": "extend",
    "id": "4W1R",
    "ownership": { "executionId": "abcdefghijklmnopqrstuv", "proof": "example-private-proof" }
  }
}
```

Its later writes then carry the same proof, such as this member of the held Plan:

```json
{
  "tool": "create_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "type": "task",
    "title": "Serialize the selected records to CSV",
    "template": "code",
    "backlog": true,
    "planId": "4W1R",
    "ownership": { "executionId": "abcdefghijklmnopqrstuv", "proof": "example-private-proof" },
    "specification": {
      "context": "The export use case selects the records of one date; write them as CSV rows.",
      "steps": [{ "action": "Serialize the selected records and test the rows.", "verification": "pnpm test -- csv-export" }],
      "doneWhen": ["The export returns one CSV row per selected record."]
    }
  }
}
```

When `extend` is refused, stop the writes and close by the failure rule of `SKILL.md`: the new
item exists outside the hold.

## Approval after saving

Once the complete work is saved, approve the selected Plan's current subtree or the
autonomous Task without a question, using the latest pair:

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "id": "4W1R",
    "operation": "approve",
    "expectedVersion": 4,
    "expectedEtag": "0123456789abcdef0123456789abcdef"
  }
}
```

`approve` accepts no patch. It refuses incomplete work without partially approving the
subtree and names the blocking item in `details.id`: report it with the saved, unapproved
state, then approve again once the missing content is saved, without a validation
question. Use the returned pair directly for another mutation; no verification read is
required. This operation preserves completed work and makes eligible remaining Tasks
`ready_to_build`; it reserves and starts no build.

An explicit draft or later approval sends the same writes without `approve`. An explicit
stop sends no further call.

## Conflicts and failures

Follow `update_item`'s conflict contract on a stale pair. Ask the user first only when
the intervening change raises a decision they have not settled, then resume without a
general confirmation. A second refusal stops: report the confirmed ids and the exact
unfinished node or edge.

A failed or lost write keeps the writes confirmed before it. Establish what exists, then
resume from the confirmed identities without creating them again.

## Expected PR order and requested readiness check

After approving a Plan composed of own-git sub-plans, `spec` may call `delivery` (read-only,
no version or ETag) to list the exact expected pull requests, parallel groups and merge
order in the closing message:

```json
{
  "tool": "manage_build",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "id": "4W1R",
    "operation": "delivery"
  }
}
```

Only when the user explicitly asks whether the saved work can be built, inspect it:

```json
{
  "tool": "manage_build",
  "arguments": {
    "version_hash": "27ba4d24f51234785",
    "scope": { "mode": "global" },
    "id": "4W1R",
    "operation": "inspect"
  }
}
```

`inspect` writes nothing and needs no ownership proof or mutation precondition. On
refusal, report `details.id` and `details.dependencyId` when supplied. Spec stops at
preparation: it never calls `reserve`, `next` or a build skill.

## Reading links of an existing item

When the catalogue exposes `get_relations`, read their first page with the item's id in
`ref`, its scope and `version_hash`, in the default `compact` projection and without
`kinds`: an audit is linked to a Task by `documents` and to a Plan by `related-to`.
Otherwise, use the `relations[]` of the full `get_item` response already held, without
another call. Then read in one grouped `get_item`, at most five refs with `known: null`
unless their content and pair are already held, only the linked notes whose title or
excerpt bears on this work, such as audit reports and recorded decisions; without previews,
the most recent linked notes, at most five. Leave linked Tasks, hidden neighbors and
further pages unread. These notes are interview material: the first question starts from
the largest unknown they leave, such as an open issue of an audit. A preview is not held
content and gives no pair. Read the links of the entry item only, not those of each member
of a Plan's subtree.

## Resolving an explicit project

Resolve an explicit name with `get_project(name)` and an id with `get_project(projectId)`.
For an ambiguous `project:` value, try both exact selectors: proceed only when they
identify the same project or exactly one succeeds and the other reports `NOT_FOUND` or
invalid reference format. Ask one question for different matches or ambiguity. Other
errors leave resolution incomplete. Never choose a fuzzy match to authorise a write.
