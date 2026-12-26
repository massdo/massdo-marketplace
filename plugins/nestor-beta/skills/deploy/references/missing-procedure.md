# Missing, incomplete, or special deployment procedures

Never invent a deployment procedure or guess a missing instruction. Apply the exact case below,
always using `in production` (never `online`, and in French « en production », never « en ligne »).

## Boundary: nothing to deploy vs missing procedure (opt-out)

1. **Nothing to deploy (step not applicable):** ONLY when the repository positively demonstrates
   that it has no production environment — for example a pure library, static documentation, or
   specification repository with no service, app, hosting config, or deployment workflow.
   - When `called by ship`: skip cleanly with one status line and let `ship` continue.
   - When called alone: explain clearly that there is nothing to deploy and stop.
2. **No procedure or missing instruction (explicit opt-out):** whenever a production target exists
   (an app, service, deployment config, production workflow, or linked package/plugin to publish)
   or the user explicitly asked to deploy, yet the procedure or an instruction is absent or
   incomplete:
   - Opt out clearly without inventing any command or mechanism.
   - State exactly what is missing, offer to help document it in the repository, and ask the user
     how to proceed.

## All eight cases

| Case | What `deploy` does |
| --- | --- |
| No procedure or missing instruction | Opt out explicitly, invent nothing, offer to help write it in the repository, and ask the user how to proceed. |
| Contradictory procedures or multiple targets | Name every candidate procedure or target and ask the user which one to follow. |
| Merge already deploys or publishes automatically | Never relaunch it. Wait if still running, verify the version in production, and deliver the manual testing checklist (`previousProductionVersion..targetVersion` or `mergedPrs`). |
| Nothing to deploy (library, repository with no production) | In `ship`, skip cleanly in one line. Called alone, explain and stop. |
| Version in production unreadable | Say so explicitly. Build the business summary from the last known deployment if available, else ask for the starting point. At the end, announce `command succeeded, production version not verified` (in French: « commande réussie, version en production non vérifiée »), never a full success. |
| No rollback procedure documented | Announce it in the Rollback section with `ROLLBACK NOT PROVEN` before asking for agreement. On failure, state that no rollback procedure is documented, describe the state in production, and ask for the user's validation. |
| Step reserved for a human (password, biometric/fingerprint, approval, explicit human request) | Prepare everything possible, give the exact action to perform, and resume afterwards. Never bypass this protection, even in `yolo` or under `delegate`. |
| Command cannot run from this machine | State where to run it and stop. |
