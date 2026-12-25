# Tracking unread messages during a conversation

In a shared journal, successful structured tool responses include `structuredContent.unreadStatus`:
either `{ status: "ok", unreadCount, eventCursor, action? }` (including `0`) or `{ status: "unavailable" }`
on a read error.

- When `unreadStatus.action` is present, follow it once per conversation, regardless of cursor changes.
- Never treat `status: "unavailable"` as zero unread messages.
- In a new conversation, initialize `localCursor` to the first successful `eventCursor` without replaying past events.
- On subsequent responses, compare `eventCursor` and `localCursor` as integers:
  - When `eventCursor > localCursor`, catch up with `read_messages` (`operation: "events"`, `sinceCursor: localCursor`). Advance `localCursor` to `nextCursor` after each page while `hasMore` is `true`, and fall back to `unreadCount` if `truncated` is `true`.
  - When `eventCursor < localCursor` (for example after a backup restore), recalibrate `localCursor` silently without announcing the cursor change.
- Marking messages read with `mark_read` updates `unreadCount` without changing `eventCursor` and produces no event.
