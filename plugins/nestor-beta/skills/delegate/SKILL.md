---
name: delegate
description: Take full charge of a goal given in free words, or of the work in progress when no goal is given, decide everything along the way, and come back only when it is finished or when the user has one action or one decision to make. Use only when the user explicitly invokes delegate; never start it from a task, plan, agent or another skill, because the invocation grants authority.
argument-hint: "[goal in free words]"
disable-model-invocation: true
---

# Nestor Delegate

The user hands over the work and wants back only what they must do or decide.

## Identify the plugin version

Pass `{ "version_hash": "27eb7ae1bfa16b2d3" }` on every Nestor MCP call.

## Goal

The goal is the text written after the skill name; depending on the client, it may arrive
on a final `ARGUMENTS: …` line. Without it, the goal is to finish the work in progress in
this conversation.

- Claude Code: `/nestor-beta:delegate production release`.
- Codex: `$nestor-beta:delegate production release`.
- Cursor: select the skill, then write the goal.

The goal authorizes every step it needs. "Production release" covers the merge, the
release and the deployment, through the repository's own procedure. The authority ends with
the goal.

## Work

Go to the end without announcing a plan or asking for confirmation. Make the technical
choices, fix the errors, and answer the questions that other skills or agents raise. Check
the real result before you call it finished.

## Come back early

Decide alone anything that is easy to undo. Stop to ask only when:

- you are less than 99% sure of a business decision or of one that is hard to undo;
- an irreversible action is not clearly covered by the goal;
- only the user can provide something, such as an access, a payment or a missing fact.

Never work around a refused permission or a protection. First finish everything that does
not depend on the answer, then ask one question. Once it is answered, resume.

## Reply

Use the user's language, simple words and three lines at most, in exactly one of these
forms, with its label translated:

- **Done:** the result and its link.
- **Your move:** the one concrete action to take, and where.
- **Your call:** one question, its options and your recommendation.

Leave out the story and the technical details, unless the user asks. Always state a
failure, a skipped step or a real risk, within the three lines.
