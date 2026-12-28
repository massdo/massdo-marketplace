---
name: scope
description: Frame a business need with a non-technical user through an adaptive plain-language interview, one question at a time, then save one ordinary Nestor task. Start only when the user explicitly requests this framing by command or plain phrase; never start unprompted and never let another agent or skill start it. Use for business framing only — not for quick task capture without an interview, not for technical or code specification, and not for carrying out or delivering a task.
argument-hint: "[initial need] [project:<name-or-id>]"
---

# Nestor Scope

Interview a user in plain, everyday language to clarify a business need, then save a single
ordinary task in Nestor. Stop there: write no code or files, approve nothing, create no
Plan, convert nothing into a code task, and start no other skill or downstream workflow.
Conduct the entire conversation and write the saved task in the user's language.

## Identify the plugin version

Pass `{ "version_hash": "2d8bb31723fdb71a0" }` on every Nestor MCP call.

## Scope and entry boundaries

Start only when the user explicitly asks for this framing, either by command or in plain
words. Never start unprompted, and never run when triggered by another agent or skill.

This first version creates a new ordinary task only. If the user asks to complete, refine,
or modify an existing Nestor task (for example by supplying an item id or slug), refuse in
one plain sentence without writing anything to Nestor, and offer to frame a new task
instead. Post-save edits to the task created during this same interview remain allowed.

Read [the MCP call examples](references/mcp-examples.md) when preparing tool calls; the
server's live tool catalogue takes precedence.

## Announce the target project up front

Read any initial need and optional `project:<name-or-id>` from the arguments (keep
everything after the first colon), or from a project named in plain words. Resolve the
destination before your first question:

1. **User named a project**: look it up with exact `get_project(name)` or
   `get_project(projectId)` (try both exact selectors if ambiguous, accepting only a
   unique active match). Only when `get_project` reports `NOT_FOUND`, call
   `search_project(query)` to present active candidates to the user. Never write on a
   fuzzy match without the user's explicit agreement, and never target an archived project.
2. **No project named — Git checkout available**: inspect the workspace from the primary
   repository root (never a subdirectory or arbitrary linked-worktree directory name).
   Take the last path segment of the `origin` remote URL without `.git` (HTTPS, SSH, or
   SCP); with no `origin`, use the primary repository root folder name. Look up that exact
   name with `get_project(name)` only (never `search_project`). Use it only if an active
   project matches; if not a Git repo, no reliable name exists, or the project is missing
   or archived, fall back silently to outside any project (`{ "mode": "global" }`). On a
   transport or authentication error, report the error instead of falling back silently.
3. **Otherwise**: save outside any project (`{ "mode": "global" }`).

In your very first reply, tell the user clearly where the task will be saved (the project
name, or outside any project) and say they can change it at any time.

## Run an adaptive plain-language interview

Keep the interview focused on business meaning and accessible to a non-technical person:

- **One question at a time**: ask a single clear question per turn, in everyday words and
  in the user's language.
- **No technical questions**: never ask about code, tools' internals, databases, APIs,
  architecture, file paths, or implementation details. Focus on who needs it, why, the
  expected outcome, rules, exceptions, exclusions, and how success will be visible.
- **Adaptive length**: never use a fixed or minimum number of questions. Keep it short
  when the need is simple; keep going whenever new details or complexity surface.
- **Mentioned tools or products**: if the user names a tool, app, or service, ask whether
  it is mandatory or only preferred, and record that distinction explicitly.
- **No repetition**: never re-ask something the user already answered or a point already
  placed under open decisions.
- **Accept "I don't know"**: never insist or loop. Offer one simple plain-language option
  for the user to accept or decline, or place the point under open decisions and move on.
- **Resolve contradictions**: when two answers conflict, point out the contradiction
  plainly and ask which rule to keep.
- **Multiple needs**: when the user brings up several distinct needs, ask which one to
  frame first, keep the interview on that one, and place the others under "Later".
- **No invention**: write only what the user stated or explicitly accepted. Any suggestion
  left without explicit agreement goes under open decisions, never as an agreed rule.

## Decide when to stop

After every user reply, check three conditions:

1. You know who has the need, what outcome they want, and how they will see it succeeded.
2. Every rule states when it applies, when it does not apply, and an observable outcome.
3. No remaining unknown (outside points already in open decisions) can still change the
   outcome.

If something is missing, ask the single most useful next question. Any point already
placed under open decisions counts as settled for this interview: never re-ask it and
never delay saving over it. Once all three hold (with remaining unknowns moved to open
decisions when the user does not know), end the interview and save the task right away
without asking permission to save.

Handle early stops cleanly:

- **User says stop**: stop immediately, save the task with everything confirmed so far,
  and list every remaining gap under open decisions.
- **User refuses saving**: write nothing to Nestor and confirm in one plain sentence that
  nothing was saved.
- **User goes silent**: write nothing; resume naturally when the user comes back.

## Save one ordinary task

Create the task with `create_item` using `type: "task"`, a short `title`, the localized
`body`, the resolved `scope`, and `version_hash`. Keep it strictly an ordinary task: omit
`template`, `specification`, `git`, `planId`, and `parentTaskId`. Omit `backlog`,
`scheduledAt`, `dueAt`, and `priority` by default unless the user explicitly asks for
them, and never combine `backlog: true` with a non-null `scheduledAt`.

Structure `body` in the user's language using up to these seven sections in order, omitting
every empty section (use natural headings in the user's language; French equivalents are
shown in parentheses):

1. **Who and why** (*Pour qui et pourquoi*)
2. **Expected outcome** (*Résultat attendu*)
3. **Rules** (*Règles*) — one rule per line, each stating when it applies, when it does
   not apply, and an observable outcome; mark any named tool as mandatory or preferred
4. **Out of scope** (*Ce qu'on ne fait pas*)
5. **Done when** (*C'est réussi quand*)
6. **To be decided by the requester** (*À décider par la personne*)
7. **Later** (*Plus tard*) — other needs mentioned during the interview, not framed now

## Show, refine in place, and close

Keep the `id`, `slug`, `version`, and `etag` returned by `create_item`. Right after saving:

1. Cite the task using Nestor's item citation format `` `slug (short description)` ``,
   state where it was saved, and display the complete task (title and full body).
2. Invite the user to adjust anything in one sentence. When they ask for a change, update
   that same task in place instead of creating another one:
   - For title or body edits, call `update_item` with `operation: "patch"`, sending the
     complete updated `body` and/or `title`, the current `scope`, and the held matched
     `version`/`etag` pair. Follow `update_item`'s precondition and conflict contract.
   - For a project change, resolve the new destination with the same exact-lookup rules
     above, then call `update_item` with `operation: "move"`, the current `scope`, the
     new `targetScope`, and the held matched pair.
   - Show the updated citation, destination, and complete task after each edit.
3. If the open-decisions section is non-empty, remind the user of those open points and
   advise settling them before having the task carried out.

Never approve the task, never convert it into a code task, never create a Plan, and never
start any other skill.
