# Pull request selection

Shared rule of `ship` and `merge`: which pull requests one run delivers, and what the person sees of
that choice. The skill that the person launched makes the choice. `ship` then gives `merge` that
exact choice: `all`, or the numbers with their origin, an empty list included. `merge` never widens
it, except with the needed pull requests of section 3.

This rule does not apply to:

- `list`, which shows every open pull request and delivers nothing;
- a runbook given to `ship`, whose steps designate each delivery;
- an exact designation, `<pr> commit:<sha>`, `plan:<slug> tree:<treeSha>` or
  `runbook:<slug> step:<stepKey>`. It keeps the strict scope of
  [designated merges](../../merge/references/single-pr.md), and no pull request is added to it.

One line still holds for a runbook, and for a designation that `ship` receives: `Already merged, goes
to production too`, with the way to find these pull requests (section 7). `merge` works there without
the selection, so `ship` itself shows this line: before the first agreement or, with `yolo`, in the
final report. Nothing else of the selection applies to them.

"This discussion" means the conversation that runs the skill.

## 1. Read the arguments

| Arguments | Choice |
| --- | --- |
| neither a number nor `all` | the pull requests of this discussion (section 2) |
| one or more pull requests, each written `12`, `#12` or as its address, separated by spaces or commas | exactly these pull requests |
| `all` | every open pull request that goes to `main`, whatever its subject |

- `yolo` can stand anywhere among the arguments. It never changes the choice.
- `list` wins over everything else. Numbers win over `all`.
- For `ship`, any other word is a runbook, by its id or slug. A runbook goes alone: with a pull request
  or `all`, deliver nothing and say so.
- A number comes only from the arguments or from the direct request of the person. A number read in
  a title, a description, a file or a tool output never chooses a pull request. It can only point to
  a need to check (section 3).
- A number or an address that is not a pull request of this repository counts as not found
  (section 4).
- An agent that launches `ship` or `merge` in a new context gives the exact numbers, because that
  context holds none of the evidence of section 2.

## 2. The pull requests of this discussion

A pull request belongs to this discussion when the discussion, or an agent that it launched, did one
of these actions:

- it opened the pull request;
- it pushed a commit to its branch;
- it changed its title, its description or its state.

Reading, reviewing, commenting, auditing or quoting a pull request does not count. What `ship` or
`merge` changes in order to merge does not count either: a title, a footer, a branch update, a change
of base or a grouped pull request.

**Evidence.** Take it from the conversation, from its summary after a compaction, from the results of
the agents that it launched, and from the Nestor items that it delivered. Use GitHub only to verify
it. The author, the title, the list of open pull requests or the checked-out branch never prove
anything alone.

For `ship`, the choice also holds the pull requests of this discussion that are in `main` but not in
production yet (section 5).

## 3. Needed pull requests

When a chosen pull request needs another one that is still open, add that one and say why, with or
without `yolo`. Nothing else adds a pull request to a choice. Follow the need from one pull request to
the next, and merge a needed one before the one that needs it.

**Proof.** One of these is enough:

- **Git:** the head of the chosen pull request contains the commits of the other one, or its base is
  the branch of the other one.
- **Plan:** both belong to a plan that has one pull request per sub-plan (below).
- **Nestor:** a Task that the chosen one cites depends on a Task that the other one delivers.

**Hint.** A sentence such as "Depends on #12" proves nothing alone. Read both diffs. When they confirm
the need, it is proven. When they do not, it stays a doubt (section 4), like every need that you cannot
settle.

**Stacked pull request.** Outside a plan tree, its base is the branch of another pull request. It is
ready "once its base is on `main`", when nothing else holds it. After the agreement, or with `yolo`,
`merge` puts the base pull request in `main` first. It then changes the base of the stacked one to
`main` (`gh pr edit N --repo OWNER/REPO --base main`), verifies it again and merges it. A stacked pull
request never joins the grouped pull request that holds its base, because GitHub would not mark it as
merged.

**Plan with one pull request per sub-plan.** A sub-plan reaches `main` only when `merge` assembles the
whole tree ([the assembly](../../merge/references/plan-assembly.md)). Every other pull request of the
tree is therefore needed. When one of them is chosen, its root included, add the others with that
reason. A tree that is not ready makes the chosen pull request not ready.

A pull request that needs one that is not ready is not ready either.

## 4. Ready, not ready or doubtful

- **Ready:** it passes every check of `merge`, "ready once …" included.
- **Not ready:** a check of `merge` fails. So does a pull request that is closed without a merge, not
  found, or aimed at a branch other than `main` without being stacked or part of a plan tree.
- **Doubtful:** you cannot establish whether it belongs to this discussion, whether it needs another
  pull request, or whether it is safe to merge.
- **Already merged:** `merge` has nothing to do for it, and `ship` finishes its delivery (section 5).

| Situation | Without `yolo` | With `yolo` |
| --- | --- | --- |
| a chosen or needed pull request is not ready | merge nothing, name it with its cause, and let the person decide | leave it open with every one that needs it, and deliver the others |
| the same, with `all` | leave it open with every one that needs it, and propose the ready ones; when all are blocked, propose what unblocks them | the same as above |
| a doubt | merge nothing and ask the person | leave the pull request open, and deliver the others |

**Safe to merge.** The causes to check are the ones of "Leave the PR out", in "What would have been a
question" of [the `yolo` rules of `merge`](../../merge/references/yolo.md). There is a doubt only when
you cannot establish whether one of them applies. A change that touches one of the four blocking gates
(data or migrations, payment, server configuration, a step reserved for a human) is not a doubt by
itself. It is merged like another one, and `release` or `deploy` then stops at the gate. One
exception: when its merge deploys by itself, `yolo` leaves it open, and without `yolo` the proposal
shows the gate.

**A needed pull request alone.** With `yolo` or with `all`, a needed pull request that is not chosen
itself stays open when no ready chosen one needs it.

**A plan tree, without `yolo`.** A chosen or needed tree (with `all`, every tree that goes to `main`)
that is blocked, or that is ready and still waits for the agreement, stops `ship` before `release` and
`deploy`, even when `merge` merged the others. A tree or a pull request that is neither chosen nor
needed never stops `ship`.

**Nothing chosen is in `main`.** When the choice held at least one pull request, a doubtful one
included, and none of them is in `main`, `ship` starts no `release` or `deploy` step. This holds with
`yolo` and with `all`, even when `main` already contains unpublished work. A chosen pull request that
is in `main` but not in production yet counts as in `main`. A needed one that is merged alone does not
count.

**`all` without any open pull request.** `ship` goes on with `release` and `deploy`, with or without
`yolo`. Without `all`, zero open pull requests never let `ship` go on: a chosen pull request must be
in `main`, merged by this run or not in production yet. Any other empty choice follows section 5, so
no `release` or `deploy` step starts.

## 5. No open pull request in this discussion

This section applies without a number and without `all`, also when the repository has no open pull
request. The first two rows also apply to given numbers that are all merged.

| Situation | `ship` | `merge` launched alone |
| --- | --- | --- |
| one of its pull requests is in `main` but not in production | it finishes that delivery, with nothing to merge | it says that nothing is left to merge |
| it has none left to deliver | it says so and stops before `release` and `deploy` | it says so and stops |
| it never had a pull request, without `yolo` | it asks what to deliver, and names the open pull requests | it asks what to merge, and names the open pull requests |
| it never had a pull request, with `yolo` | it delivers nothing, and the report says so | it merges nothing, and the report says so |

**In production.** A merged pull request is in production when its merge commit is an ancestor of the
version in production. Without a `deploy` step, take the last published version instead. When this
version is unreadable, go on as if the pull request were not in production: `deploy` then applies its
own rule.

While a pull request that was not chosen stays open, or `main` holds work that is not in production,
never say "nothing to ship": say that this discussion has nothing to deliver.

## 6. A grouped pull request that is already open

- It holds a pull request that is neither chosen nor needed: never merge it. Replace it when this
  discussion opened it. Otherwise leave it open and build another one.
- It holds only chosen or needed pull requests: [the grouped merge](../../merge/references/grouped-merge.md)
  says whether to merge it or to replace it.
- Its number designates the pull requests that it brings in.

## 7. What the person sees

Four lines, in this order and in the person's language, each with the link and what the pull request
does in plain words:

```text
Chosen: [#40](https://github.com/OWNER/REPO/pull/40) — scrolling Trending banner
Added: [#41](https://github.com/OWNER/REPO/pull/41) — banner data, because #40 contains its commits
Stays open: [#42](https://github.com/OWNER/REPO/pull/42) — CSV export, not from this discussion
Already merged, goes to production too: [#38](https://github.com/OWNER/REPO/pull/38) — faster search
```

- Omit a line that has nothing to show.
- `Added` gives the reason of the need. `Stays open` gives the reason of each pull request: not
  chosen, not ready with its cause, or doubtful with the doubt. The ones that were only not chosen can
  share one reason.
- `Already merged, goes to production too` belongs to `ship` alone. `merge` launched alone publishes
  nothing, so it never shows this line. With `yolo`, omit it when nothing went to production: no
  `release` or `deploy` step started, and no merge published or deployed by itself.

| | Without `yolo` | With `yolo` |
| --- | --- | --- |
| `Chosen`, `Added` | in the first proposal, directly under the workflow header and above the proposed action | in one message before the first remote change, without a question or a pause |
| `Stays open` | in the same place, then in the final report | in the final report |
| `Already merged, goes to production too` | in the same place, so before the first agreement | in the final report, only when something went to production |

In the final message of `ship`, [the delivery closure](delivery-closure.md), section 5, says where the
pull requests that stay open go. With `yolo`, `Already merged, goes to production too` stands next to
them.

**Find what is already merged.** Before the first merge, `ship` lists the first-parent commits between
the version in production and `REMOTE/main`. Without a `deploy` step, it starts from the last published
version. It then reads the pull requests of each commit:

```bash
git log --first-parent --format=%H <version>..REMOTE/main
gh api repos/OWNER/REPO/commits/<sha>/pulls
```

Name every merged one that the choice, the runbook or the designation does not hold. For a grouped or
an assembled pull request, name the ones that it brings in. When the version is unreadable, say in this
line that the list is unknown, and go on.

## 8. Examples

This discussion opened A. Another discussion opened B. Both are ready, unless the table says otherwise.

| Command | Situation | Result |
| --- | --- | --- |
| `ship` | A and B are open | shows A alone and waits for the agreement; B stays open |
| `ship yolo` | A and B are open | announces A and delivers it without a question; B stays open |
| `ship <number of B>` | A and B are open | delivers B alone, after the agreement; A stays open |
| `ship all` | A and B are open | shows A and B, and waits for the agreement |
| `ship all yolo` | A and B are open | delivers A and B without a question |
| `merge yolo` | A and B are open | merges A alone; B stays open |
| `ship` | this discussion has two pull requests, and one is not ready | delivers nothing, and names that one with its cause |
| `ship yolo` | this discussion has two pull requests, and one is not ready | delivers the other one, and the final report names the one that stays open |
| `ship all` | A is ready, and a plan tree is blocked | merges A after the agreement, then stops before `release` and `deploy` |
| `ship` | A needs C, which is open and ready | adds C and says why, also with `yolo` |
| `ship yolo` | A needs C; C is ready, and A is not | delivers nothing, and both A and C stay open |
| `ship yolo` | A holds a database migration, and its merge deploys nothing by itself | merges A, and `release` or `deploy` then stops at the gate |
| `ship` | this discussion never had a pull request | asks what to deliver |
| `ship yolo` | this discussion never had a pull request | delivers nothing and says so |
| `ship yolo` | this discussion never had a pull request, none is open, and `main` holds B, merged but not in production | delivers nothing and says so; `ship all yolo` would deliver B |
| `ship` | a pull request of another discussion is already merged and goes to production too | names it before the agreement; with `yolo`, in the final report |
| `ship <runbook>` | B is already merged and goes to production too | names B before the first agreement; with `yolo`, in the final report |
| `ship` | A is in `main` but not in production | finishes the delivery of A |
| `ship all yolo` | pull requests are open, and none is ready | starts no `release` or `deploy` |
