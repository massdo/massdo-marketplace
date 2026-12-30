# Pull request inventory and verification details

Read this reference when inspecting open pull requests, checking GitHub rules and local
worktrees, or verifying PR titles and Nestor footers.

## Inventory commands

1. **Repository.** Run `gh repo view --json nameWithOwner,url,isFork,parent,defaultBranchRef`
   and `git remote -v`. Pass `--repo OWNER/REPO` to every later `gh` call and use the remote
   whose URL points at it (`REMOTE`, not always `origin`: in a fork clone, `origin` is
   usually the fork). A fork or remotes on different repositories leave the target ambiguous:
   name the candidates and ask. Not a GitHub repository, no matching remote, or `gh` not
   authenticated: say so and stop.
2. **Baseline.** Run `git fetch --prune REMOTE`, then compare `refs/remotes/REMOTE/main`
   with `gh api repos/OWNER/REPO/branches/main --jq .commit.sha`; refresh until they match
   and keep the full SHA. No `main` on the remote: explain the blocker and stop.
3. **Every open PR.** Walk every page (`gh pr list` silently stops at 30):
   `gh api --paginate "repos/OWNER/REPO/pulls?state=open&per_page=100" --jq '.[] | [.number, .base.ref, .draft, .head.sha[0:7], .title] | @tsv'`.
4. **This machine.** For each worktree of `git worktree list --porcelain`,
   `git -C <path> status --porcelain=v1 --branch` shows uncommitted changes and
   `git -C <path> log --oneline HEAD --not --remotes` shows unpushed commits;
   `git log --oneline --branches --not --remotes` covers branches checked out nowhere. A
   missing upstream proves nothing. You do not see another machine or an unpushed session:
   state so where reporting local work.

## Pull request checks

```bash
gh pr view N --repo OWNER/REPO --json number,title,url,body,isDraft,baseRefName,headRefName,headRefOid,headRepository,headRepositoryOwner,mergeable,mergeStateStatus,reviewDecision,latestReviews,reviewRequests,statusCheckRollup
gh pr checks N --repo OWNER/REPO
gh pr checks N --repo OWNER/REPO --required
gh pr diff N --repo OWNER/REPO
```

- **Pinned evidence.** Keep full `headRefOid` and baseline; reread head, base, and `main`
  before reporting and reassess from scratch if any changed.
- **Draft, conflicts, and state.** `isDraft` true is not ready (except a designated runbook
  PR carrying `Staging verification pending` per [single-pr.md](single-pr.md)). `mergeable`
  must be `MERGEABLE` (re-poll `UNKNOWN` briefly; still `UNKNOWN` blocks).
  `mergeStateStatus` must be `CLEAN` outside "ready once" conditions; report `BEHIND`,
  `BLOCKED`, `DIRTY`, `UNSTABLE`, and `UNKNOWN` accurately.
- **Checks.** Read `gh pr checks --required`,
  `gh api repos/OWNER/REPO/branches/main/protection` (404 means no classic protection,
  rulesets still apply; other errors mean unknown), and all pages of
  `gh api --paginate "repos/OWNER/REPO/rules/branches/main?per_page=100"`. Every required
  check must succeed **on `headRefOid`**. Distinguish no CI configured, no check required, a
  required check not green, and unknown requirements.
- **Reviews, dependencies, and local work.** `CHANGES_REQUESTED` or `REVIEW_REQUIRED`
  blocks; approvals must match `headRefOid`. Track PR dependencies, overlapping lines, or
  version bumps. Report uncommitted or unpushed local work in State and ask before merging
  when it blocks.
- **Diff.** Check what the title omits (workflows, releases, deployments, migrations,
  payments, server config). Separate verified commands/reads from unverified PR claims.

Unknown, inconclusive, or missing never passes outside "ready once" conditions. For
checkout-based checks, use a clean temporary worktree outside the user's tree and remove it
afterwards; local CI waits for agreement.

## Title and Nestor footer details

- **Title:** in the language that `CLAUDE.md`, `AGENTS.md`, or `CONTRIBUTING.md` sets for
  commits, PRs, or all written texts explicitly; otherwise in English. No Nestor id or slug.
- **Footer:** exact slugs (no ids), comma-space separated, none repeated, on the last line
  once any `trailing agent attribution block` is ignored as `nestor-beta` defines it; any
  other line after the footer (including a second `nestor tasks:` line) invalidates it.
- **Existence and correspondence:** resolve the Nestor project once with `get_project` using
  `REPO` as `name`, then fetch slugs in batches of up to five via `get_item`. Each must be a
  Task or Plan in that project and the diff must contribute to it (dependencies alone do not
  belong; own-git sub-plan PRs list only that sub-plan and its tasks; grouped or assembled
  PRs keep every slug of their child footers once).
- A failing title or footer blocks the PR until fixed. A missing footer alone does not
  block: report it and let the user confirm no Task or Plan applies. When Nestor does not
  answer or has no project of that name, a PR that cites Tasks is blocked, because its
  Tasks cannot be confirmed.
