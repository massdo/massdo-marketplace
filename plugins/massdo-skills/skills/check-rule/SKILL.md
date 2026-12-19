---
name: check-rule
description: Check whether a business rule, given in plain words, is coded, tested and evaluated in this repository, one level at a time, with file and line evidence. Read-only except an opt-in mutation proof. Run only after a direct user invocation, such as /massdo-skills:check-rule or $massdo-skills:check-rule; never invoke it autonomously.
argument-hint: "<business rule>"
disable-model-invocation: true
---

# Check a business rule

Run only after the user explicitly invokes this skill. An agent, plan or other skill must
not invoke it. Reply in the user's language.

The arguments are the rule in plain words. Without one, ask for it and stop.

## Rule

Rewrite the rule as Given / When / Then and show it first in every report. Ask a question
only when two readings give opposite verdicts (for example "never unread again" against
"not unread without an explicit mark-unread"); otherwise state the reading you chose.

## Levels

Run one level per turn. Read only that level's file, and only when the level runs:

| Level | File |
| --- | --- |
| code | `references/code.md` |
| test | `references/test.md` |
| eval | `references/eval.md` |
| prove | `references/prove.md` |

Start with code. Levels are independent: a missing implementation does not stop the test
level. You may hand a large search to a subagent, but you ask the questions yourself.

## Verdicts

Each level ends with one verdict: confirmed, partial, absent, contradicted or
undetermined. Each verdict cites file and line; without evidence it is undetermined.

## Escalation

After a level, propose ONE next step from this table, or end:

| Situation | Next step |
| --- | --- |
| code confirmed or partial | test |
| code absent or contradicted | test: does a test require the rule or its opposite? Say whether the gap is an oversight or a decision |
| rule too vague | ask for a precision; no escalation |
| test done and the rule depends on an AI agent's behaviour | eval (never proposed otherwise) |
| a test confirms the rule | prove, last |
| prove done, or the user refused | end |

State the step and its cost in one line: read-only, temporary writes, commands run. Never
give a duration. Use the client's multiple-choice question tool when the current mode has
one, otherwise ask the same question in text, then end the turn.

## Consent

A "yes" covers one step only. A vague answer, another question or silence means no. A
refusal stops all proposals. Prove needs its own distinct "yes", given after you announce
its temporary writes and commands. Prove writes only in a throwaway worktree that it then
removes, never in the user's checkout; announce it that way.

## Scope

Read-only, except prove. Pure diagnosis: for each gap, give one follow-up line ready to
copy. Create no task and call no task-management or journal tool.

## Evidence log

End every report with an evidence log:

- rule: the Given / When / Then
- commit: output of `git rev-parse HEAD`
- files and lines cited
- verdict per level
- levels done

The next level starts from the log without rereading everything, after checking that the
commit has not changed. If it changed, say so and recheck the cited lines.
