# Item-read examples

These are illustrative `search_items`, `get_relations` and `get_item` calls chaining
discovery, link previews and grouped reads.

## Links of an item

The user asks how to renew the TLS certificates, without naming an item. Search first:

```json
{"tool":"search_items","arguments":{"query":"certificate renewal","scope":{"mode":"global"},"version_hash":"107f01345003df9aa"}}
```

The search finds the task `teal_falcon`. Read its links before any content:

```json
{"tool":"get_relations","arguments":{"ref":"teal_falcon","scope":{"mode":"global"},"version_hash":"107f01345003df9aa"}}
```

The page holds three links and `hasMore: false`. Two `documents` links are `incoming`: the
notes `coral_heron`, the renewal procedure, and `amber_wren`, notes from the last renewal.
One `related-to` link is `undirected`: the task `olive_moose`, a commercial comparison of
certificate providers. Only the two notes answer the request, so read them together:

```json
{"tool":"get_item","arguments":{"ref":["coral_heron","amber_wren"],"known":[null,null],"scope":{"mode":"global"},"version_hash":"107f01345003df9aa"}}
```

The commercial task stays unread. The `version` of a preview never enters `known`: the
pair to retain for each note comes from its own `results` entry of this read.
