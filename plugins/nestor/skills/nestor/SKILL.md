---
name: nestor
description: Use the Nestor MCP server as the canonical source whenever the user asks to consult or change tasks, todos, action items, backlog, journal entries, notes, chat transmissions, memos, reminders, history, journal projects, tags, priorities, due dates, pending work, or next actions. Trigger even when the user does not mention Nestor or MCP, including equivalent requests in any language such as asking what to do next, recording something, adding or completing a task, logging progress, checking project status, or finding a past note. Do not trigger for generic software logs or unrelated project work unless the user asks to store or retrieve that information in the journal.
metadata:
  pluginVersion: "0.12.1"
---

# Nestor Journal

## Identify the plugin version

This plugin version is 0.12.1, hashed as `8cb132991d40db5b`.

Pass `version_hash` on every call to a Nestor MCP tool, like `{ "version_hash": "18cb132991d40db5b", ... }`. When another loaded skill handles the request, use its declared version_hash. Copy the value exactly, including its prefix.

- After every tool response, read `structuredContent.pluginUpdate` when present.
- If `pluginUpdate.status` is `update_available`, tell the user that an update is available for the Nestor plugin when `pluginName` is `nestor`, or for the Nestor Beta plugin when `pluginName` is `nestor-beta`. Without `pluginName`, tell the user that an update is available.
- When `pluginUpdate.action` is present, do what it asks.

Never block the requested journal operation. Never write on disk, except to run the plugin update the user accepted. Never invent a client identifier.

`/nestor:check-for-updates` always reports the probe result, including `unknown`.

## Cite items

Whenever a reply cites a task, note or transmission, put the entire reference in one Markdown inline-code
span: the slug followed by its short business description in parentheses. Apply this to
lists, prose, conclusions, answers about code, repeated mentions, and slugs supplied by the user.

- Wrong: "`purple_muskox` (similar projects) is complete."
- Right: "`purple_muskox (similar projects)` is complete."
- Never escape underscores inside backticks. Branch and file names containing a slug are not item citations.
- Write the description in the conversation's language from information already held; omit it when unavailable. Never call a tool only to obtain it, and never copy the whole title.
- This form names the item; it never replaces requested details such as its status or body.
- Keep server-rendered trees, tool arguments and pull request footers in their required formats.

## Use the MCP as the source of truth

- Use the `nestor` MCP server.
- Make at least one relevant MCP call before giving a substantive journal answer.
- Verify current data through the MCP instead of relying on conversation memory.
- Never bypass the MCP by reading or changing SQLite databases, journal files, exports, or repository data.
- Report MCP unavailability clearly. Never invent journal data or claim an unconfirmed mutation.

## Recognize journal intent

- Treat something to do later as a task.
- Treat a decision, idea, lesson, observation, or explicit request to record something as a note.
- Treat a completion, cancellation, start, or review request as a status change on an existing task.
- Read the journal for questions about pending work, progress, or previously recorded information.
- Preserve marker-prefixed text exactly. The default markers are `@@task`, `@@note`, `@@tags`, and `@@config`.
- Ignore passing mentions of tasks, notes, logs, or history during unrelated coding and debugging unless durable journal storage is intended.

## Execute the request

1. Classify the request as a read, search, creation, update, organization, history, or configuration operation.
2. Resolve missing project, item, or tag identifiers through MCP reads.
3. Pass an explicit scope to every scoped tool. Use global scope unless the user names a journal project or item creation infers one from the workspace's Git repository.
4. Ask a focused question only when MCP results leave multiple plausible targets or required mutation details remain unknown.
5. Perform the requested operation and summarize only MCP-confirmed results.

## Create items

- Use `create_item` with a non-empty title for a task or a non-empty body for a note.
- Preserve the user's wording and any marker. Do not translate or polish journal text.
- Use `backlog: true` for unscheduled someday work. Do not combine it with a non-null `scheduledAt`.
- When the user gives no timing, accept the server's current default and report the resulting schedule.
- Prefer an all-day date unless the user gives a time.
- Add known tags during creation with `tagNames`.
- `create_item` returns the new item's `item.version` and `etag`. Reuse that pair directly for the next mutation, exactly like the pair a mutation returns. A creation never needs a following `get_item`.

### Infer project from Git on creation

When creating a task or note without an explicit project, infer the target project from the workspace's Git repository. An explicit project name or an explicit request for global scope (no project) is authoritative — do not read Git to confirm or replace it. Never silently reuse a project named in an earlier conversation.

1. Work from the repository root, not from the current directory — a subdirectory and a linked worktree must give the same answer as the root of the reference repository.
2. Read the `origin` remote and keep the last segment of its URL, without a `.git` suffix. Recognize the usual HTTPS, SSH and SCP forms, with or without the suffix.
3. With no `origin`, use the name of the repository root directory — never the arbitrary directory name of a linked worktree standing in for another project.

Resolve the inferred name with `get_project` by exact `name` only — never call `search_project` or fuzzy-match to authorize a write:

- When `get_project` returns an active (non-archived) project, use its id as the scope for `create_item` and report the project in the confirmed result.
- When the workspace is not a Git repository, yields no reliable name, `get_project` returns `NOT_FOUND`, or the matched project is archived, fall back silently to global scope and create the item without asking.
- When `get_project` fails with a transport or authentication error, report the error instead of silently falling back.

## Find items and projects

- Use `get_item` when id or slug is known, whatever the read is for. For a single item, pass the received reference as a string in `ref`, together with `known`, `scope` and `version_hash`. Never send `id`, `slug` or `refs` as input keys to this tool. A single field, a status check, and a full read all take the same tool; apply the conditional-read rules below.
- When several known items need reading or a freshness check, pass an array of 1 to 5 references in `ref` in one `get_item` call, together with `known`, `scope` and `version_hash`. Pass a `known` array of the same length as `ref`, with a matched pair or null at each position. An array always returns `results`, even with one reference. Match `results[i]` with the input `ref[i]` and check the echoed `ref`. Preserve repeated entries. An entry with `error` concerns that position only. Leave out held items that need no freshness check; handle each remaining position's full or unchanged response separately.
- Use `get_relations` to find the items linked to a known item, such as the notes that document a task or related work. Pass the item's reference in `ref` with the same `scope` and `version_hash`, without `known`, and keep the default `compact` projection. From each neighbor's `type`, `title` and `excerpt`, choose only the neighbors the request needs, then read them in one grouped `get_item` of at most 5 references, with `known: null` at each position unless their content and matched pair are already held from an earlier response. Never read every neighbor in full to find the relevant one. See [the link-reading example](references/item-reads.md#links-of-an-item).
- `related-to` links are `undirected`. For `documents`, `incoming` on a task is a note that documents it, and `outgoing` on a note is the task it documents.
- A `hidden` neighbor is archived or trashed and comes as `{id, type}` only. Read it only when the user asks for that work, with `include` naming its state.
- When the catalogue does not expose `get_relations`, use the `relations[]` of the item's full `get_item` response, without reading the item again when that response is already held. They give each link's kind, ends and types, without title or excerpt. Read the chosen neighbors with the same grouped `get_item`.
- Use `get_tree` for a hierarchy: a plan with its sub-plans and code tasks, or a task with its subtasks. Never use `get_relations` for it: it reads `related-to` and `documents` links only.
- Use `search_items` only when the user describes content and no id or slug is known.
- When locating one specific item by its exact title or distinctive literal words, pass `mode: "deterministic"` and a small `limit` such as `5` to keep the response compact; if the item is not among the results, follow the cursor or search again without those restrictions before concluding it is absent. Keep the defaults for descriptive or exploratory searches.
- Use `list_items` for views and unfiltered lists.
- Treat `recent` as the default view. Query backlog, completed, cancelled, or trashed work only when requested.
- Use `get_project` to resolve a project the user names: it reads by exact `name` as well as by id. Keep `search_project` for browsing every project, called without a `query`, or for proposing candidates when the given name matches none, called with that name as `query`. Never guess a project identifier.
- Report incomplete results whenever a response has `hasMore: true` when listing or browsing; a targeted lookup that found its item has nothing to report.

## Conditional item reads

- Always send `known`: the matched `{ version, etag }` pair held with the necessary item content, or `known: null` when that content is absent or incomplete, or no matched pair is held. Never omit `known`, send an incomplete pair, or mix values from different responses.
- Never use `known: null` to re-read content already held with its matched pair. A freshness check uses that pair, including when a task is already in context and the user asks an actionable yes/no question about it.
- A pair from `create_item` or `update_item` identifies the state that operation produced. Send it in `known` only when that state is known; otherwise send null. A retained pair alone, for example after context compaction lost the body, is insufficient for a conditional read.
- With `unchanged: true`, keep the held item content and matched pair and refresh the project name from the response. This short response supplies no content or ETag; do not follow it with a full read.
- A full response replaces the held item content and matched pair with `item`, `tags`, `relations` and `etag` from that response. A changed or stale pair normally produces this full response, not a mutation conflict.
- A `get_relations` preview is never held content: its `excerpt` is not the body, and the `version` of a neighbor or of `item` comes without an ETag. Never send it in `known`, `expectedVersion` or `expectedEtag`, and never complete it with an ETag from another response. Decide on a neighbor's content only after reading it with `get_item`.
- A `read_text` pair comes from a partial read: it serves as the precondition of the following `edit_text`, but it is never held content for `known` in `get_item`. A `search_items`, `list_items` or `get_tree` result supplies no ETag and never provides a matched pair for `known` or `update_item`.
- `item.version` is the item's revision. `version_hash` identifies the plugin release and never substitutes for that revision or the item's ETag.

For first reads, unchanged or changed items and mixed grouped reads, see
[the conditional-read examples](references/item-reads.md).

## antipattern

An `antipattern` is an action the agent must avoid at all costs. The first three entries govern reads; the others protect optimistic mutations:

- `search_for_known_identity`: never call `search_items` or `list_items` to reach an item whose id or slug is already known, not even to read a single field or to avoid a long body. `get_item` is the only deterministic access to a known item. Search matches the title and body, which the user rewrites at any time, so a renamed item stops matching a query that worked yesterday. The entries below forbid several `get_item` calls; none of them makes a search the substitute.
- `search_project_for_named_project`: never call `search_project` to resolve a project the user names. `get_project` reads a project by exact `name`, so a named project is a deterministic read, exactly like an item whose slug is known. `search_project` matches names loosely and returns candidates, so a close name comes back for a project the user never meant, and it pages once the journal holds more projects than a page. Call it only when the user wants to see all the projects, without a `query`, or when the exact read finds nothing and the candidates have to be proposed, with the failed name as `query`. A fuzzy result never authorizes a write on its own: the user confirms the project first.
- `get_item_burst`: never issue avoidable separate `get_item` calls for known references that one call with an array in `ref` can read. Use at most 5 references per call. Smaller groups are allowed for known large content, client output limits, different scopes, or reads that depend on earlier results.
- `preventive_get_item_before_update`: never call `get_item` immediately before `update_item` when a matched `version` and `etag` pair is already held. Send that pair directly. A `create_item` or `update_item` response already holds that pair, as does a conflict's `details.current`, so a mutation right after a creation, another mutation, or a conflict with that field needs no `get_item`. When no matched pair is held, for example after `search_items` or `list_items`, that one `get_item` is required, not preventive.
- `post_success_get_item`: never call `get_item` after a successful `update_item` only to verify the change. Trust the confirmed mutation result. A transport HTTP 502 is not a confirmed success; report the uncertain outcome instead of using a verification read to infer it.
- `stale_version_etag_pair`: never reuse the pair you already sent to a mutation. After a conflict, discard the rejected pair; the next held pair is `item.version` and `etag` from `details.current` when that field is present, from a targeted `read_text` (without `get_item`) after a lightweight `edit_text` conflict, or from one fallback `get_item` when neither applies. A successful `create_item` or `update_item` returns a fresh pair; use that one for the next change. A pair belongs to the item, not to the operation that returned it: the pair handed back by a status `patch` is the one the next `add_link`, `add_tags`, `remove_tags`, `append_body`, `edit_text` or `move` on that same item must send. Treating a different operation as a fresh start is how a held pair gets dropped and a `get_item` gets paid for nothing. If the server rejects an invalid or stale precondition, examine the current state, adapt the change, and retry the same operation once with the new pair. Never replay the rejected patch unchanged.
- `mixed_version_etag_reads`: never combine `version` from one response with `etag` from another. Use both values from the same response, whether it comes from `get_item`, `read_text`, `create_item`, `update_item`, or a conflict's `details.current`. After a read with an array in `ref`, take both values from the same `results` entry. After mutating an item, reuse the mutation's returned pair. Another previously read entry for that item cannot replace it.
- `update_without_held_pair`: never call `update_item` without `expectedVersion` and `expectedEtag`. When no valid pair is held (for example after `search_items`, `list_items`, `get_tree` or `get_relations`), read the item first with `get_item` and `known: null` — or read only the target lines with `read_text` before a targeted `edit_text` when the catalogue exposes it — then pass the returned `version` and `etag`.

## Update items

- Pass `expectedVersion` and `expectedEtag` directly when a matched pair from an earlier `get_item`, `create_item`, `update_item`, or a conflict's `details.current` is still held. Never refresh a held pair immediately before the mutation. For a targeted `edit_text`, the pair returned by a `read_text` of the target lines also counts.
- When no matched pair is held for the item (for example after `search_items`, `list_items`, `get_tree` or `get_relations`), read it once with `get_item` and `known: null` — or read only the target lines with `read_text` before a targeted `edit_text` when the catalogue exposes it — then send that response's `version` and `etag`. Never call `update_item` without `expectedVersion` and `expectedEtag`: the server rejects it with `MISSING_PRECONDITION` and no `details.current`.
- If the server rejects the mutation for an invalid or stale precondition, examine the current item, adapt the change to that state, and retry the same operation once with that item's pair. Never replay the rejected patch unchanged onto the new pair.
- Take that current item from `details.current` when the conflict includes it. That object has the same shape as a `get_item` response: `item.version` and `etag` come from there, so no extra `get_item` is needed. Call `get_item` once only when the rejection has no `details.current`, as with older servers that still return an empty conflict. Exception: a stale `edit_text` returns a lightweight conflict whose `details` carry only `version`, `etag` and `contentTrust`; re-read only the target lines with `read_text` and retry `edit_text` once using the `version` and `etag` returned by that `read_text` response, without `get_item`.
- Never combine values from different responses. After a conflict, discard the pair that was just rejected. After a successful mutation, use the pair that response returns for the next change on that item, whatever operation that change performs.
- Repeat a rejected mutation only once. Report the conflict when the second attempt also fails.
- Use `append_body` only for new information that replaces nothing already written.
- When a decision replaces one already written in the body, rewrite the body with a `patch` of `body`: remove the passage stating the replaced decision, keep the new decision with its date and the user's wording, and leave the rest of the body as it is. A request to reword the body also goes through `patch`, with the complete text. This applies to the body of every task, code task, note and plan.
- Rewrite from the body held with its matched pair. When the body is not held, one `get_item` to obtain it is legitimate. Never read an item only to resend an unchanged body.
- Use `update_item` only for requested fields and operations.
- Treat `need_review` as active work. Use it for review requests and return it to `in_progress` when changes are required.

## Use other journal tools

- Use `item_history`, `list_events`, or `project_history` for history.
- Use `list_tags` and `manage_tag` for tags.
- Use `get_project`, `search_project`, `manage_project`, and `project_history` for projects.
- Use `configure_journal` only for journal configuration. Read the current configuration before changing it.
- Treat `@@tags` as a tag consultation and `@@config` as a configuration request. Do not create items from them.

## Protect mutations

- Never turn a read request into a mutation.
- Mutate only the requested records and fields.
- Obtain explicit user confirmation before trashing an item or confirming deletion of a tag or project.
- After each mutation, report the confirmed result, affected identifier, and any warning.
