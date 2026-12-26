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
   via `get_item` with `{ "version_hash": "292d1a30d36c43aa4" }`. Always ignore any
   `trailing agent attribution block` under the footer, as `nestor-beta` defines it.
3. **The real Git diff** across the full range. Never trust a PR description when the diff says
   something different.

## Presentation rules

- **User language only:** no file names, no code identifiers, no internal technical jargon.
- **Visible changes:** one line per visible change describing what changes for the user and **what
  to test by hand** after deployment.
- **Invisible changes:** group internal-only work (refactors, tests, tooling, maintenance) into
  **one single line**.
- **Risks (isolated section):** list separately any database migration or data change, payment
  change, irreversible change, server configuration change, PR passed in `mergedWithReservation`,
  and any missing documented rollback procedure.
- **Unexplained changes:** if any part of the diff cannot be explained from the PRs, Nestor items,
  or diff itself, flag it explicitly as unexplained — never guess or invent an explanation.

## Manual testing checklist (step 8)

After verifying the version in production (or reporting that it could not be verified), present the
same visible changes as a concise checklist of what to test by hand, together with the useful links
(production URL, release/deployment run URL, merged PR links).
