# Business summary and manual testing checklist

The business summary explains to a non-technical reader everything that is about to go in
production, and becomes the manual testing checklist in step 8. Write it in the user's language,
always using `in production` (never `online`, and in French « en production », never « en ligne »).

## Scope of the summary

- Cover **every pull request and commit merged since the version currently in production**, not
  only the latest PR.
- After an auto-deployment triggered on merge, cover `previousProductionVersion..targetVersion` (or
  the PRs in `mergedPrs` when `previousProductionVersion` is absent or unreadable).
- If the version currently in production cannot be read, start from the last known deployment when
  documented, or ask the user for the starting point.

## Sources

Gather facts from all three sources together:

1. **Merged pull requests** in the range between the production version and `targetVersion`.
2. **Nestor Tasks and Plans** named in each PR's `nestor tasks:` footer. Resolve the Nestor project
   once via `get_project` using `REPO` as exact `name`, then fetch slugs in batches of up to five
   via `get_item` with `{ "version_hash": "2aa7593911bf313b3" }`. Always ignore any
   `trailing agent attribution block` under the footer, as `nestor-beta` defines it.
3. **The real Git diff** across the full range. Never trust a PR description when the diff says
   something different.

## Presentation rules

Present the deployment report using this five-section English template (adapted to the user's
language on output):

```text
━━━ 1. WHAT'S NEW ━━━━━━━━━━━━━━━━━━━━━━━━━━

• <one new capability or change, from the user's point of view>

━━━ 2. RISKS ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

• Downtime: <what stops, and when>
• Migration: <which data changes, and whether anything is deleted>

━━━ 3. ROLLBACK ━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🟢 ROLLBACK POSSIBLE

• During the deployment: <automatic or manual rollback, to which version>
• After the deployment: <automatic or manual rollback, to which version>
• Data kept: <named data>
• Worst-case data loss: <named data, or none>

━━━ 4. MANUAL STEPS ━━━━━━━━━━━━━━━━━━━━━━━━

Before / During / After
1. <one action the user performs>

━━━ 5. GO / NO GO ━━━━━━━━━━━━━━━━━━━━━━━━━━

Deploy <version> to production?
Reply GO, NO GO or "details".
```

When the deployment is irreversible, open section 3 with this framed box in a fenced code block:

```text
╔════════════════╗
║  IRREVERSIBLE  ║
╚════════════════╝
```

followed outside the code block by `🔴 Permanent data loss: <named data>`.

When rollback is undocumented or cannot be proven, open section 3 with this framed box in a fenced
code block:

```text
╔═══════════════════════╗
║  ROLLBACK NOT PROVEN  ║
╚═══════════════════════╝
```

followed outside the code block by a `🔴` line stating what proof or documentation is missing.

Apply all thirteen rules:

1. **Language.** This skill defines one single English template. Output the entire message in the
   user's language, section headings included (including final status lines `DONE` /
   `ACTION REQUIRED` and closing section headings `MANDATORY`, `OPTIONAL`, `RECAP`, and `DETAILS`).
   `GO / NO GO`, `SHIP WORKFLOW`, the step names `MERGE`, `RELEASE`, `DEPLOY`, and `FINISH`, and
   the boxed rollback verdicts `IRREVERSIBLE` and `ROLLBACK NOT PROVEN` are never translated.
2. **Vocabulary.** Use standard software-industry terms: `release`, `deployment`, `rollback`,
   `migration`, `downtime`, `data loss`, `backup`, `smoke test`, `breaking change`, `allowlist`.
   In another language, keep those terms verbatim when developers in that language use them as-is
   (such as `rollback` and `downtime`). Keep user-facing language with no file names, no code
   identifiers, no table names, and no commands.
3. **Headings and layout.** Render each section heading as a bold line outside any code block,
   with one blank line before and after. Write section bodies in normal Markdown; each bullet
   carries one short idea. Put only the workflow header and any red rollback verdict box inside
   fenced code blocks.
4. **What's new.** Write one bullet per user-facing change, at most five bullets. Beyond five,
   group smaller changes onto one final bullet. Omit invisible internal changes (refactors, tests,
   tooling, maintenance): those belong in the reply to `"details"`.
5. **Risks.** Cover the full risk list without shortening it: database migration or data change,
   payment change, irreversible change, server configuration change, PR received in
   `mergedWithReservation`, unexplained change, `downtime`, and `breaking change`. For every
   migration, state which data changes and whether anything is deleted. If any part of the diff
   cannot be explained from the PRs, Nestor items, or diff itself, flag it explicitly as unexplained
   — never guess or invent an explanation. When there is no known risk, say so in one line.
6. **Rollback — green verdict (`🟢 ROLLBACK POSSIBLE`).** Allowed ONLY when a documented rollback
   procedure on `REMOTE/main` exists AND all data present before deployment is preserved. Possible
   loss of data written after deployment starts does not remove the green verdict, as long as that
   data is named explicitly under `Worst-case data loss`.
7. **Rollback — `IRREVERSIBLE` box.** Show this framed box and `🔴 Permanent data loss: <named data>`
   whenever the deployment destroys existing data or produces an effect that neither the rollback
   procedure nor a backup can undo.
8. **Rollback — `ROLLBACK NOT PROVEN` box.** Show this framed box and a `🔴` line naming what is
   missing whenever no rollback procedure is documented on `REMOTE/main`, or whenever the diff and
   documentation do not allow concluding. The green verdict is never the default.
9. **Evidence for the rollback verdict.** Read the rollback and backup procedures on `REMOTE/main`
   and the real migration diff. Separate two cases explicitly: failure during the deployment
   (`During the deployment`) and failure discovered after (`After the deployment`). Name every
   affected data set; a vague phrase such as `recent writes` is forbidden.
10. **Manual steps.** Include ONLY actions the user must perform themselves, numbered consecutively
    and grouped under `Before`, `During`, and `After`. Omit any empty group. Never list what the
    agent does. Put required configuration and at most three smoke tests under `After`; the full
    checklist still arrives in step 8. When no manual step is required, say so in one line.
11. **GO / NO GO.** This section replaces any action-proposal block in `deploy`, and only in
    `deploy`. `GO` (or a clear yes) grants agreement for this exact version. `NO GO` stops without
    deploying. `"details"` shows invisible changes, PRs, sources, and the documented command, then
    asks the `GO / NO GO` question again.
12. **Workflow header.** When `called by ship`, `ship`'s workflow header precedes section 1. When
    invoked directly, `deploy`'s `DEPLOY WORKFLOW` title line precedes section 1.
13. **Closing report and silent deployments (`RECAP`).** Deciding whether to include a recap in
    step 8 rests on one single criterion: whether the pre-deployment report was already shown
    before deployment.
    - **Pre-deployment report already shown** (normal mode, any `yolo` stop before deployment —
      blocking gate, human-only step, unreadable production version, unexplained diff, or report
      audit `NO GO` — or a runbook step that already showed the report even without `GO / NO GO`):
      omit `RECAP` and never repeat `WHAT'S NEW`, `RISKS`, or `ROLLBACK` in the closing message
      (`DONE` or `ACTION REQUIRED`).
    - **Silent deployment with no pre-deployment report shown** (direct `deploy yolo` without a
      stop, silent `yolo` runbook step, or auto-deployment triggered on merge): add one single
      `**━━━ RECAP ━━━━━━━━━━━━━━━━━━━━━━━**` block in the past tense strictly between
      `OPTIONAL` and `DETAILS` (with the one-line audit summary inside `DETAILS` for `yolo`).
    - **When `called by ship`:** `RECAP` (when silent) and the one-line audit summary feed only the
      relay returned to `ship` — never displayed directly by `deploy`. `ship` keeps them hidden
      until requested on a simplified closing message, or displays them immediately on error /
      `failed`, blockage, `k < n` stop, or unverified production version.
    - The blocking rules of `yolo` stay unchanged: missing rollback documentation alone still does
      not block a code-only change; its `ROLLBACK NOT PROVEN` verdict appears in section 3 of the
      pre-deployment report if stopped before deployment, or inside `RECAP` on a silent deployment.

## Manual testing checklist (step 8)

Write the entire closing report outside any fenced code block so every link stays clickable (only
the workflow header and any red rollback verdict box sit inside fenced code blocks). Output all
status lines and section headings in the user's language, keeping `SHIP WORKFLOW`, `MERGE`,
`RELEASE`, `DEPLOY`, `FINISH`, `IRREVERSIBLE`, and `ROLLBACK NOT PROVEN` untranslated.

### Routing when `called by ship, step k/n`

- **Every step `k/n` (including `n/n`, on verified success, `ACTION REQUIRED`, or `failed`):** do
  not frame `FINISH`, do not display `DONE`, and do not render the `ACTION REQUIRED` closing body.
  Always return
  `{ status: 'verified' | 'action_required' | 'failed', productionVerified, deployedVersion, mandatoryActions, optionalChecklist, recap, auditSummaryLine, usefulLinks, technicalProofs, openFollowUps }`
  to `ship` (`'verified'` when production is verified and `mandatoryActions` is empty;
  `'action_required'` strictly for rule 10 required user configuration with
  `productionVerified: true` or an unreadable production version after command success with
  `productionVerified: false`, `command succeeded, production version not verified` / « commande
  réussie, version en production non vérifiée », and the manual check in `mandatoryActions` —
  never on failure; `'failed'` on a failed deployment command or failed post-deployment check,
  rollback path, with `productionVerified: false`; `recap` populated ONLY on a silent deployment
  with no pre-deployment report shown, omitted otherwise; `technicalProofs` populated ONLY when
  `productionVerified` is `false` or `status` is `'failed'`; `openFollowUps` lists the follow-up
  Tasks left open by step 7). `ship` owns the final message and any error, blockage, or
  unverified-production report.

### Structured closing format (step 8)

This structured closing format applies strictly to standalone `deploy` (invoked directly, not
`called by ship`): keep the `DEPLOY WORKFLOW` title line and display `MANDATORY`, `OPTIONAL`,
silent `RECAP`, and `DETAILS` immediately.

1. **Bold status line:**
   - `**DONE · <version> is in production**` ONLY when `targetVersion` is verified in production
     AND `MANDATORY` is empty.
   - `**ACTION REQUIRED · <summary>**` when `MANDATORY` is non-empty. Reserve `ACTION REQUIRED`
     strictly for remaining required user configuration (rule 10) OR an unreadable production
     version after the deployment command succeeded (accompanied by `command succeeded, production
     version not verified` / « commande réussie, version en production non vérifiée »). Any failed
     deployment command or failed post-deployment verification check stays strictly on the step 8
     `On failure` rollback path — never `ACTION REQUIRED` and never `DONE`.
2. **`**━━━ MANDATORY ━━━━━━━━━━━━━━━━━━━**`** (bold uppercase heading, always displayed, even when
   empty with `None.`):
   - Include ONLY required configuration the user must perform themselves for the version to work
     (rule 10), and — when the deployment command succeeded but the production version could not be
     read — the manual action to verify the version in production (so `MANDATORY` is never empty
     under `ACTION REQUIRED`).
   - Manual tests are optional once production is verified and do not belong in `MANDATORY`.
   - List `openFollowUps` last under this heading, after `None.` or the actions: they never make
     `MANDATORY` non-empty and never change `DONE`.
3. **`**━━━ OPTIONAL ━━━━━━━━━━━━━━━━━━━━**`** (bold uppercase heading):
   - Present what to test by hand for each visible change and any optional checks as a Markdown
     checkbox list (`- [ ] …`) once production is verified.
4. **`**━━━ RECAP ━━━━━━━━━━━━━━━━━━━━━━━**`** (bold uppercase heading, translated into the user's
   language; **silent deployments only**):
   - Include ONLY when deployment ran silently with no pre-deployment report shown beforehand
     (direct `deploy yolo` with no stop, silent `yolo` runbook step, or auto-deployment triggered on
     merge).
   - Omit completely — and never repeat `WHAT'S NEW`, `RISKS`, or `ROLLBACK` — whenever the
     pre-deployment report was already shown before deployment (normal mode, any `yolo` stop on a
     blocking gate, human-only step, unreadable production version, unexplained diff, or report
     audit `NO GO`, or a runbook step that already showed the report even without `GO / NO GO`).
   - **Internal format:** one single section written in the past tense using plain Markdown bullets
     with bold labels (for example `**Deployed:**`, `**Risks:**`, `**Rollback:**`, translated into
     the user's language). Never use nested `━━━ … ━━━` sub-banners, separate `WHAT'S NEW`,
     `RISKS`, or `ROLLBACK` headings, `1. / 2. / 3.` numbering, or section 5 (`GO / NO GO`).
   - **Content rules:** keep rules 4 to 9 unchanged inside `RECAP` — at most five user-facing
     bullets for what was deployed, the complete risk list (including any PR received in
     `mergedWithReservation`, or one line when there is no known risk), and the applicable rollback
     verdict (`🟢 ROLLBACK POSSIBLE`, the framed `IRREVERSIBLE` box with `🔴 Permanent data loss:
     <named data>`, or the framed `ROLLBACK NOT PROVEN` box with a `🔴` line, separating `During
     the deployment` and `After the deployment` with every affected data set named).
5. **`**━━━ DETAILS ━━━━━━━━━━━━━━━━━━━━━**`** (bold uppercase heading):
   - Group useful links (production URL, release/deployment run URL, merged PR links) and, in
     `yolo`, the one-line report audit result.
   - Omit raw technical proofs (full commit SHA, service status, disk space) when production is
     verified; display technical proofs ONLY on failure or when the production version could not be
     verified.
