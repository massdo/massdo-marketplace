# MCP call examples

Use these input shapes as a reference and replace sample ids, project names, titles,
versions, and ETags with live values. Always pass `"version_hash": "2957dd8139e5d5d69"`
and the resolved scope. Follow the server's live tool catalogue if a field differs.

## Read the starting item

Only when the user supplies an existing item, read it first by the reference they gave:

```json
{
  "tool": "get_item",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "global" },
    "ref": "brown_turtle",
    "known": null
  }
}
```

For a plan or an ordinary task, list what it contains:

```json
{
  "tool": "get_tree",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "global" },
    "rootItemId": "7TxA",
    "depth": 6,
    "views": ["active"]
  }
}
```

Page its direct links to choose the notes about the need:

```json
{
  "tool": "get_relations",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "global" },
    "ref": "7TxA"
  }
}
```

Then read the members and the chosen notes together, five references at most per call:

```json
{
  "tool": "get_item",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "global" },
    "ref": ["8TyB", "9NzC"],
    "known": [null, null]
  }
}
```

## Resolve the target project

Look up a project by exact name (used for a named project or a Git-inferred repository
name):

```json
{
  "tool": "get_project",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "name": "client-billing"
  }
}
```

Look up a project by exact id when the user supplies one:

```json
{
  "tool": "get_project",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "projectId": "4W1R"
  }
}
```

Only when an exact lookup for a user-named project returns `NOT_FOUND`, search for active
candidates to present to the user for confirmation:

```json
{
  "tool": "search_project",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "query": "billing"
  }
}
```

## Create one ordinary task

Save the framed need as an ordinary task (`type: "task"`). Omit `template`,
`specification`, `git`, `planId`, and `parentTaskId`. Omit `backlog`, `scheduledAt`,
`dueAt`, and `priority` unless explicitly requested. Omit any empty section from `body`,
and include `To be decided by the requester` only for points the requester explicitly
chose to leave open.

```json
{
  "tool": "create_item",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "project", "projectId": "4W1R" },
    "type": "task",
    "title": "Send overdue invoice reminders",
    "body": "## Who and why\n\nThe accounting team spends half a day every week checking unpaid invoices manually.\n\n## Expected outcome\n\nClients with an overdue invoice receive a polite reminder email automatically.\n\n## Rules\n\n- Send a reminder 7 days after the due date when the invoice is unpaid; skip clients marked on hold, so only eligible overdue accounts receive a message.\n- Send reminders through Gmail (mandatory) so every message stays visible in the shared accounting inbox.\n\n## Out of scope\n\n- Changing invoice amounts or adding late fees.\n\n## Done when\n\n- Eligible overdue clients receive one reminder after 7 days and on-hold clients receive none.\n\n## To be decided by the requester\n\n- Number of reminders for unpaid invoices (explicitly left open by the requester). Options: One reminder only (keeps communication light, but more invoices may stay unpaid); Two reminders, adding a second email after 21 days (improves payment rate while staying polite); Two reminders plus a phone call after 30 days (recovers stubborn invoices faster, but takes extra staff time). Recommendation: Two reminders, adding a second email after 21 days, because it recovers more overdue payments without extra manual work.\n\n## Later\n\n- Monthly summary of unpaid balances for management."
  }
}
```

## Refine the same task in place

Update the title or full body of the task created in this interview, using the held
version and ETag pair returned by the previous write:

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "project", "projectId": "4W1R" },
    "id": "5X2T",
    "operation": "patch",
    "expectedVersion": 1,
    "expectedEtag": "0123456789abcdef0123456789abcdef",
    "patch": {
      "title": "Send 10-day overdue invoice reminders",
      "body": "## Who and why\n\nThe accounting team spends half a day every week checking unpaid invoices manually.\n\n## Expected outcome\n\nClients with an overdue invoice receive a polite reminder email automatically.\n\n## Rules\n\n- Send a reminder 10 days after the due date when the invoice is unpaid; skip clients marked on hold, so only eligible overdue accounts receive a message.\n- Send reminders through Gmail (mandatory) so every message stays visible in the shared accounting inbox.\n\n## Out of scope\n\n- Changing invoice amounts or adding late fees.\n\n## Done when\n\n- Eligible overdue clients receive one reminder after 10 days and on-hold clients receive none.\n\n## To be decided by the requester\n\n- Number of reminders for unpaid invoices (explicitly left open by the requester). Options: One reminder only (keeps communication light, but more invoices may stay unpaid); Two reminders, adding a second email after 21 days (improves payment rate while staying polite); Two reminders plus a phone call after 30 days (recovers stubborn invoices faster, but takes extra staff time). Recommendation: Two reminders, adding a second email after 21 days, because it recovers more overdue payments without extra manual work.\n\n## Later\n\n- Monthly summary of unpaid balances for management."
    }
  }
}
```

Move the task to another destination when the user asks to change its project (passing the
current `scope` and the resolved `targetScope`):

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "project", "projectId": "4W1R" },
    "id": "5X2T",
    "operation": "move",
    "expectedVersion": 2,
    "expectedEtag": "fedcba9876543210fedcba9876543210",
    "targetScope": { "mode": "global" }
  }
}
```

## Close a duplicate starting item

Before offering to close the starting item, check it again with the pair you hold:

```json
{
  "tool": "get_item",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "global" },
    "ref": "7TxA",
    "known": { "version": 4, "etag": "00112233445566778899aabbccddeeff" }
  }
}
```

After an explicit yes, close a task with its `status` alone. Send the same call first for each
subtask named in the question, with that subtask's own pair:

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "global" },
    "id": "7TxA",
    "operation": "patch",
    "expectedVersion": 4,
    "expectedEtag": "00112233445566778899aabbccddeeff",
    "patch": { "status": "cancelled" }
  }
}
```

Close a note, a plan, or a runbook with `archived` alone:

```json
{
  "tool": "update_item",
  "arguments": {
    "version_hash": "2957dd8139e5d5d69",
    "scope": { "mode": "global" },
    "id": "6PwD",
    "operation": "patch",
    "expectedVersion": 3,
    "expectedEtag": "ffeeddccbbaa99887766554433221100",
    "patch": { "archived": true }
  }
}
```
