---
name: spec
description: Prepare a Nestor code Task, Plan subtree, or runbook from an idea or existing item through an explicit one-question-at-a-time interview, choosing the right shape automatically. Once complete, save and approve the structured specification without asking for final confirmation unless a draft, stop, or later approval is requested. Use when the user or an agent asks to spec an idea, Plan, Task, or runbook; an agent invokes it on its own and receives its questions. Do not use to record a quick task or note without this interview.
argument-hint: "<idea… | id-or-slug> [project:<name-or-id>]"
---

# Nestor Spec

Interview the user, prepare the complete work, then save and approve it in Nestor. This
skill writes no code or files and starts no build. Conduct the interview and write the
specification in the user's language. Start only on an explicit invocation or request
for this process. That invocation authorises, by default, saving and approving the
requested scope as soon as the work is complete, with nothing displayed before; the full
detail stays available afterwards on request. An explicit request for a draft or a later
approval limits this to saving; an explicit stop ends the session without further writes.
Never ask for approval again to get around that choice.

An agent can also invoke the skill on its own, with the same arguments, when this process
is asked of it: by its user in plain words, by its instructions, or by the agent that
started it, as for a subagent. It then follows these steps itself. When another agent
asked, that agent stands for the user throughout this skill: it receives the questions and
the closing, answers from what it holds or asks its own user, and its request carries the
invocation's authority and any draft, stop or detail request. The language is then the one
it names, otherwise that of its request.

## Identify the plugin version

Pass `{ "version_hash": "215a6b6b30316d715" }` on every Nestor MCP call.

## Parameter frame

On direct launch by a human user (never when invoked by another skill or agent, such as
`deliver`), display the [parameter frame](../nestor-beta/references/parameter-frame.md)
immediately at launch before the interview or any write (title `SPEC`). Perform only minimal
read-only reads (`get_item` on a supplied reference, or Git `origin` / repository root folder
plus exact `get_project` lookup).

- Target line: `┃ <slug> (<short title>)` for an existing Nestor item (raw `┃ <ref>` if not
  found); omit for a free-text idea.
- Canonical line: `🟨 PROJECT` (`🟨 PROJECT : <value>` when typed; default `⬜ project : <item's
  project or Git-inferred project> (<default>)` when resolved; otherwise `⬜ p̶r̶o̶j̶e̶c̶t̶`, keeping
  `spec`'s project question).

## Starting point

Read the idea or item reference and optional `project:<name-or-id>` from the arguments;
an invocation without them takes them from the request that asked for this process.
Preserve everything after the first colon in the project value. With no idea, ask for it
in one line.

A single token resembling an item identity is a reference. Read it with `get_item`,
passing the received value in `ref`, `scope: { mode: "global" }`, `known` (following the
`get_item` contract) and `version_hash`. Never choose an input field from the reference's
spelling. An unmistakable slug or full id that is not found ends the session. An
ambiguous short word not found can instead be a one-word idea.

Once an existing item's content is read, read its links. When the catalogue exposes
`get_relations`, read their first page with the item's id in `ref`, its scope and
`version_hash`, in the default `compact` projection and without `kinds`: an audit is
linked to a Task by `documents` and to a Plan by `related-to`. Otherwise, use the
`relations[]` of the full `get_item` response already held, without another call. Then
read in one grouped `get_item`, at most five refs with `known: null` unless their content
and pair are already held, only the linked notes whose title or excerpt bears on this
work, such as audit reports and recorded decisions; without previews, the most recent
linked notes, at most five. Leave linked Tasks, hidden neighbors and further pages
unread. These notes are interview material: the first question starts from the largest
unknown they leave, such as an open issue of an audit. A preview is not held content and
gives no pair. Read the links of the entry item only, not those of each member of a
Plan's subtree.

Read the published MCP contracts before preparing writes: `create_item` and `update_item`
must support Plans, structured code Tasks, and `type: "runbook"`, `update_item` must expose
`approve`, and `manage_runbook` must expose `inspect`.
If a required capability is unavailable, stop before writing and use the closing rule below. Read
[the MCP fields and examples](references/mcp-examples.md) when preparing the calls; read
[the runbook specification guide](references/runbook.md) ONLY when the work is a runbook. The
server's current catalogue takes precedence.

Keep an existing item's identity and matched pair. An entry Plan prepares that Plan's
entire current subtree, recursively, in this invocation. Read its mixed tree with
`get_tree` and every selected member with grouped `get_item` calls of at most five refs.
If the tree reports `truncated` or `hiddenChildCount`, read the hidden subtrees as well;
an incomplete read cannot justify declaring preparation complete. Preserve completed
work and identify the remaining work to prepare. A cancelled, archived or trashed code
Task in the subtree prevents its approval: explain the scope problem before any write and ask the user
for an explicit change of scope.

An entry Task refines that one deliverable, preserving its id and scheduling. Its type
cannot change into Plan, and a historical task hierarchy never becomes Plans implicitly.
For an ordinary Task, read its status and historical hierarchy as well: the server permits
conversion to code only for a `todo` Task with neither parent nor subtasks. If it is
ineligible, explain the reorganisation needed and obtain explicit instructions before
writes, without changing its status or detaching children to force the conversion.
A code Task may remain attached to its existing Plan; read its ancestor Plans to retain
the root repository and their approval state.

When a standalone Task holds several deliverables, prepare a new root Plan in its project
with the Task's repository, then attach the Task to it with `planId` as one of its code
Tasks, converting it with `template: "code"` when it is ordinary. The detail tree shows
this reorganisation; the new Plan then becomes the selection.
Ask the user first when you are less than 95% sure the Task holds several deliverables.
For an attached code Task or an ineligible Task, explain the need and obtain explicit
reorganisation instructions instead.

Runbook entry points:

- **Unstarted runbook** (`reservation === null`, not started, neither `done` nor `cancelled`):
  complete and re-approve it.
- **Started, reserved (`reservation !== null`), or closed (`done` or `cancelled`) runbook:**
  write nothing and say so. A started or reserved runbook can only change via `manage_runbook`
  `amend` during execution: point to `deliver` (`/nestor-beta:deliver <slug>`, or
  `$nestor-beta:deliver <slug>` in Codex). For a closed runbook, offer to create a new
  runbook if new work is requested.
- **Existing Task whose work is hybrid:** a Task never changes type. First read the Task's
  relations with `get_relations` (following `hasMore` pagination) to check whether a linked
  non-closed runbook (`type: "runbook"`, `status` neither `done` nor `cancelled`) already
  exists: if so, resume it (or refuse if already started or reserved) without creating a
  second one; otherwise create the runbook, link it to the Task via `related-to`, leave the
  Task untouched, and say so.

## 1. Interview

Ask one real question at a time, starting with the largest unknown in the material
already supplied. Follow the answers. Read repository facts instead of asking the user
for them. State technical choices with their reasons; ask about decisions that belong
to the user, including money, risk, priority and taste. Questions serve business and
technical decisions only: never ask a presentation question. Never ask for permission to
compile, save or approve.

Keep every question short and natural, one per decision the user must make. Do not
justify it with this skill's local path, a quoted rule or an account of internal
mechanics. When a higher-priority instruction requires citing the skill, follow it
without expanding the question around it.
[The exchange examples](references/confirmation-examples.md) illustrate this tone and
each closing.

Finish when no blocking decision remains (runbooks: verifiable requirements and checks;
for code work, let section 2 sort vague points without extra questions), then compile
without asking. Do not restart the interview or invoke this skill again for each child.

## 2. Prepare the complete work

Choose the shape yourself after the interview, without asking the user which shape to pick:

- **One code deliverable** from an idea produces one autonomous Task with `template: "code"`.
- **Several code deliverables** in one repository, even very complex (automated tests do not
  make work hybrid), produce a `type: "plan"` root and code Tasks. Keep a cohesive Plan
  that fits in one reviewable pull request flat with direct code Tasks; do not fragment a
  small Plan into sub-plans.
- **Hybrid or multi-step operational work** produces a `type: "runbook"` (read
  [references/runbook.md](references/runbook.md) ONLY for this shape): code mixed with agent
  tests on a real environment, human actions, waits, or production deployment; multiple
  repositories in a forced order; or multi-step non-code work.
- **One single non-code action** (outside spending money, deleting real data, or committing
  to a third party) belongs to `deliver`'s ordinary-Task non-code rail: write and create
  NOTHING in Nestor (no Task, no Plan, no runbook), return the gathered answers, and point
  to `/nestor-beta:deliver` (or `$nestor-beta:deliver` in Codex) so `deliver` creates the
  ordinary Task once without duplication — **exception:** a single action that spends money,
  deletes real data, or commits to a third party is a **runbook**, because only the runbook
  server enforces its protection and agreement.
- When the work warrants several pull requests, decompose the root Plan into own-git
  sub-plans, each delivering its own pull request targeting its parent Plan's branch. Size
  each own-git sub-plan qualitatively (without an arbitrary line-count threshold): it must
  carry one cohesive responsibility understandable on its own by a reviewer, leave the
  repository buildable and testable on its branch once its prerequisites are merged, and be
  split whenever it mixes independent features, unrelated layers, or two long independent
  tasks that can advance in parallel.
- Avoid a level containing a single task, with exactly two exceptions: (1) two long
  independent tasks become two own-git sub-plans so they advance and review in parallel;
  (2) shared cross-cutting work (an upfront foundation or a final integration/verification
  stage) inside a Plan of own-git sub-plans becomes its own sub-plan to respect the
  non-mixed structure below.
- Respect non-mixed structure: a Plan holds either direct code Tasks or own-git sub-plans,
  never both and never a mix of own-git and legacy sub-plans. Every sub-plan in an own-git
  tree (intermediate groups and leaves alike) takes `git: {}` without `repository`, created
  or patched top-down before approval. Legacy exception: on an existing Plan that already
  contains a `completed` direct code Task or a `completed` legacy sub-plan, stay in legacy
  mode and omit `git` on sub-plans so approval does not fail on mixed completed work.
- An existing Plan stays the selected Plan; an existing Task stays the selected Task.

A Plan holds the objective, requirements, architecture and documented choices, data
handling, error handling and verification plan in `specification`. Approval requires all
six fields on every Plan, sub-plans included: a sub-plan fills them for its own group.
Do not copy the whole tree into every Plan. There is no extra orchestrator Task: Plan
progress is calculated by the domain.

Every remaining code Task must stand alone for an executor who missed the interview:
write its context, ordered steps with an executable verification for each, and observable
completion criteria in `specification.context`, `steps[{action, verification}]` and
`doneWhen`. Include the relevant wiring and existing file/symbol anchors. Leave no open
decision, title-only placeholder or child to specify in a later session.

For code Tasks and Plans only (never runbooks, no extra questions), apply
[verification reflexes](references/verification-reflexes.md): one faithful rewrite (never
invent constraints) to `doneWhen`/`steps`, else `For human judgment` in `body`
(non-blocking note, outside `doneWhen`/`requirements`/`verificationPlan`, omitted if
empty, >=1 verifiable); falsifying cases in `doneWhen`/`steps`/`verificationPlan` only for
`access rights, money, data, or state transitions`.

Record dependencies on each Task as `dependencies[{taskId, justification}]`. Explain
the prerequisite result actually needed, with a non-empty justification, and show these
edges with the specification. Review their usefulness; structural acceptance by the
server does not prove their business relevance. Inside a flat Plan or inside each own-git
leaf sub-plan (leaving parallel waves across independent own-git sub-plans intact), order
code Tasks in a single sequential queue: each Task depends only on the preceding Task, builds
only on what already exists at that point (never on a later Task), verifies on its own, and
leaves the codebase working; merge any two Tasks that cannot be verified independently into
one Task. Express sub-plan order solely through Task
dependencies so the domain derives the sub-plan graph. If the server rejects a cycle
between sub-plans (`cyclePlanIds`, `edges`), re-split the sub-plans or extract the shared
prerequisite into an earlier sub-plan. Keep independent sub-plans from editing the same
files or sequential shared resources (such as two migrations claiming the same number);
when an overlap cannot be avoided, add an explicit Task dependency between them. Let the
domain validate the graph and build selection instead of inventing ordering or reservation
rules in this skill.

Keep one repository on the root Plan in `git.repository`; descendants inherit it. An
autonomous code Task records its own repository. Record the checkout's `origin` URL in
HTTPS form without `.git`, such as `https://github.com/owner/repo`, never a local path,
and retain existing Git references. Resolve an unknown repository during the interview.
Do not introduce a different repository in a descendant.

Compile all of this internally before saving. What is displayed never shortens the
specification: every Plan, sub-plan, code Task and dependency must be fully prepared and
saved, whatever level of detail is displayed.

## 3. Save, then report the status

Once the work is compiled (except for a single non-code action outside spending, real-data
deletion, or third-party commitment, where `spec` creates nothing in Nestor and returns
directly to `/nestor-beta:deliver`), save it as described below and approve it under section
4, in the same turn and without waiting for an answer. Display nothing before these writes
(aside from the launch parameter frame on direct user launch): no
summary, no presentation question and no write confirmation, since the invocation already
authorises them. An explicit draft or later approval saves without approving; an explicit
stop received before saving prevents every write.

After the writes, close under the rule below: the status of the saved work, then
"Type detail to see the detail." in the user's language. When the
user then answers `detail` or an equivalent, show the saved work without writing again:
every specification, the complete tree with each node's kind (Plan, sub-plan or code
Task), justified dependencies, any human-judgment list, the existing items changed and the
fields replaced. Any other answer, or none, changes nothing that is saved.

If the user explicitly asked for the detail during the interview, still display nothing
before the writes: put that detail after the status sentence of the closing, without the
`detail` offer. See [the review examples](references/review-examples.md) for the three
entry points and their closings.

Resolve the project during the interview. An existing item keeps its own project, since
the server refuses writes from another one: when `project:` names a different project,
say so and ask whether to continue in the item's project before any write. Reuse an
already resolved project id. An explicit `project:` is authoritative: read no Git to
confirm or replace it. Without `project:`, infer the project of work started from an
idea from the workspace's Git repository:

1. Work from the repository root, not from the current directory — a subdirectory and a
   linked worktree must give the same answer as the root of the reference repository.
2. Read the `origin` remote and keep the last segment of its URL, without a `.git` suffix.
   Recognize the usual HTTPS, SSH and SCP forms, with or without the suffix.
3. With no `origin`, use the name of the repository root directory — never the arbitrary
   directory name of a linked worktree standing in for another project.

Resolve that inferred name with `get_project(name)` only. When Git yields no reliable
name or that read reports `NOT_FOUND`, ask for the project in one question, accepting
global scope when the user chooses none.
Resolve an explicit name with `get_project(name)` and an id with `get_project(projectId)`.
For an ambiguous `project:` value, try both exact selectors: proceed only when they
identify the same project or exactly one succeeds and the other reports `NOT_FOUND` or
invalid reference format. Ask one question for different matches or ambiguity. Other
errors leave resolution incomplete. Never choose a fuzzy match to authorise a write.

Write with the resolved scope and version hash:

1. Patch an existing Plan or Task with its held matched pair, preserving its identity,
   scheduling and unrelated content. A patched `specification` or `dependencies` replaces
   the stored value, so send it complete. An eligible ordinary Task becomes a code Task
   through `template: "code"`; this does not change its Task type. Create a new root only
   from an idea or for a reorganised standalone Task.
2. Create new sub-plans top-down using `parentPlanId` (passing `git: {}` without
   `repository` on every intermediate group and leaf of an own-git tree, or omitting `git`
   when preserving an already-started legacy Plan), and create code Tasks with `planId`.
   Use `backlog: true` on every new Task. Plans have no backlog or scheduling fields;
   omit those fields from Plan calls. Keep existing Tasks' planning unchanged.
3. Once all dependency ids exist, patch the concerned Tasks with their justified edges.
   Finish every remaining descendant in this invocation before approving.

Follow `update_item`'s optimistic-precondition and conflict contract for every mutation.
When an intervening change raises a decision the user has not settled, ask that one
question, then resume saving and approving; never replace it with a general confirmation.

If a write fails, stop; retain the confirmed identities and exact unfinished node or edge
for recovery, and use the closing rule below. A lost response has an unknown outcome; establish what exists before resuming.
Keep confirmed identities and resume there without recreating the root or children.
Never turn a blockage into a validation question.

## 4. Approve and close

Once the complete work is saved, approve it without asking, unless the user asked for a
draft or a later approval: then keep the work unapproved. Call `update_item` with
`operation: "approve"`, the selected item's id and its held matched pair. For a Plan,
this approves its current subtree atomically; do not approve each child separately to
bypass an incomplete descendant. The domain makes eligible remaining Tasks
`ready_to_build`; never patch that status or manufacture an approval.

A refusal names the blocking item and field: retain them for recovery and use the closing rule below.
When content is missing, ask only for a decision that belongs to the user, or read the
missing fact from the repository; then save the completion and approve again without a
validation question.

On approved work, never reset an approval at the start of the interview: a saved change
to planned work lets the domain revoke the approval of the changed item and of its
ancestor Plans. Approve the requested scope again after saving. Approve an ancestor again
only when its complete subtree is already within the requested scope and prepared;
otherwise leave the ancestor unapproved, without widening the scope. Its conflict
after your own change is expected and is not a concurrent edit.

Do not inspect or reserve the build afterwards. Pending external prerequisites belong to
build selection and reservation, not to a new validation of the specification. For an
approved Plan containing own-git sub-plans, you may call
`manage_build(operation: "delivery", id: rootPlanId)` (read-only, no reservation and no
unrequested `inspect`) right after `approve` to list the exact expected pull requests,
parallel groups and merge order in the closing message. Only when
the user explicitly asks to check build readiness, confirm that the catalogue exposes
`manage_build` with `operation: "inspect"`, call it on the selection and explain its
effect using the closing rule below; it writes nothing. Never acquire a reservation, execute the cascade, or invoke
Build.

## User messages

Close with one short message: cite the selection using Nestor's item citation rule, say
that it is saved and give its actual status in plain words, then — for a Plan with own-git
sub-plans — list the expected pull requests and their merge order (including parallel
groups, from `manage_build(operation: "delivery")`), then add "Type detail to see
the detail." in the user's language, unless the detail is already shown (in which case the
full detail includes that PR and merge-order list too). The statuses
are: ready to build (or ready to run for a runbook); draft, not approved; saved, approval
postponed. Add no business summary before the writes and no build command. For an approved
runbook, give the exact command `/nestor-beta:deliver <slug>` in the closing (in Codex,
`$nestor-beta:deliver <slug>`). This closing replaces Nestor's per-mutation report. When
the project was inferred from Git rather than named, name it in the status sentence.

When a write fails, say what was not saved or approved and the action needed. Never
present a failure as a success, duplicate work after it or ask for a replacement
validation.

Apply the same rule to intermediate messages, stops, refusals and conflicts: explain the
effect on the user's goal, the affected item and the action or decision needed, without
raw MCP diagnostics or hiding a real problem. A draft remains work to finish; a refusal or
failed write must not imply the work is ready to build. Apart from the status sentence, do
not narrate creation, saving, approval, revocation, inspection, reservation, statuses,
item counts, versions/ETags or technical identifiers beyond the citation. Keep recovery
details in the held state and MCP records. Interview questions retain their existing
rules.
