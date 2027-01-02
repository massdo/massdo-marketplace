# Specifying a Runbook

Read this reference ONLY when the chosen shape is a runbook (hybrid work mixing code with
environment tests, human actions, waits, or production deployment; multiple repositories in
a forced order; multi-step non-code work; or a single action that spends money, deletes real
data, or commits to a third party).

Pass `{ "version_hash": "262c14f897a427839" }` on every Nestor MCP call.

## Required runbook content

- **Specification (`specification`):**
  - `objective`: clear business outcome.
  - `completionCriteria`: observable end criteria (`[{ key, text }]`).
  - `limits`: forbidden actions (`kind: "forbidden"`) and budget (`kind: "budget"`). Whenever
    the runbook spends money, declare a numeric maximum (`amount` and `currency`).
  - `humanNeeds`: complete list of user dependencies (`[{ key, text }]`), grouped upfront
    whenever possible (business questions, accesses, accounts, vault to open) so the agent
    can then proceed uninterrupted.
- **Preflight step:** make the first executable step verify actual accesses, tools, and
  required variables, and open every website the agent will need in the browser so per-site
  permissions are granted while the user is present.
- **Checks (`checks`), keys, and actions:** every step uses a kebab-case `key` (max 40 chars),
  a non-empty `action`, and `checks` stating what is observed, where, and the expected result.
- **Step kinds (`kind`):** `delivery`, `agent`, `verification`, `human`, `cleanup`.
  - Use `human` ONLY when the action requires the user's accounts, rights, or presence, or a
    production secret. An agent test using its own access (such as a staging payment with a
    test card) is never `human`.
  - **Isolated-journal rule:** in an isolated journal (`journal: "isolated"`), every
    `binding` step MUST use `kind: "human"` or approval fails (`binding_needs_human_kind`).
    Call `manage_runbook(operation: "inspect")` on the draft runbook before finalizing
    `binding` step kinds and approving so isolated journals get `kind: "human"` upfront.
  - For every `human` step, write `action` precisely enough for either the user or an agent
    operating the user's browser under YOLO: page, button, expected value, and check.
- **Code actions (`codeAction`):** set `codeAction` (`"merge"`, `"release"`, or `"deploy"`)
  on every `agent` or `human` step that acts on delivered code, staging deployments
  included. NEVER set `codeAction` on a `verification` step (the server rejects it).
- **Effects (`effect`):** `reversible`, `public`, or `binding`. When in doubt, pick the
  stronger effect because YOLO agreement displays this list to the user.
- **Production configuration (`server_config`):** every step without delivered code that changes the
  production configuration (a variable, a provider setting, DNS) carries `effect: "binding"` and the
  risk `server_config`. A staging configuration never carries `server_config`. The server relies on
  this classification to stop `deliver` at the pull request.
- **Before and after the pull request:** `deliver` stops at the audited pull request, once the tests
  before the merge have passed, and `ship` finishes the runbook. Order the steps for this stop:
  - the steps that change the production configuration or the production data come after it: before
    the merge step when the merge deploys to production, after the merge step otherwise;
  - the `cleanup` of the staging environment keeps its `requires` on the staging test. `deliver` and
    `ship` choose its moment: never move it to say when.
- **Paid resource creation vs deployment:** always use TWO steps (never one) to create a
  paid resource and deploy code to it; creation spends once while deployment repeats after
  fixes.
- **Secrets:** a production secret is always a `human` step (the agent never reads, creates,
  or moves it). A test or staging secret may be created by an `agent` step.
- **Merge, release, and deploy order:** read the order and rules from the repository's agent
  files and documentation; ask the user if missing instead of inventing an order. Check
  automatic triggers using `merge/references/auto-publish.md`: a merge that deploys to
  production automatically is `binding` and its protections precede it. If `release` adds a
  version commit changing the Git tree, `referenceCodeTrees` updates and invalidates prior
  staging verifications: either prepare the version commit in `delivery` before staging
  tests, or redeploy the release tree to staging and re-verify before `deploy`. If `release`
  publishes a package directly to users, it is `binding`, MUST carry risk `production`
  whenever it declares `usesCodeOf`, and the version commit is prepared in `delivery` before
  tests.
- **Environment tests:** every `verification` step on an environment declares `requires`
  pointing to its deployment step (which declares `usesCodeOf`), and its first check reads
  the version actually served by that environment.
- **Risks and protections (`risks`, `provides`, `dataTarget`, `createsResource`):** write
  them proactively without waiting for server approval refusals:
  - A service that migrates its database on startup carries `data_loss` on production
    `deploy`.
  - Before any real-data deletion or migration (`data_loss`), add a `kind: "verification"`
    step with `provides: "tested_backup"` and matching `dataTarget` that creates a backup,
    restores it onto a copy, and reads it back (only `verification` steps may declare
    `provides`).
  - Before any spending (`spending` or `live_payment`), add a `kind: "verification"` step
    with `provides: "spending_cap"` confirming the spend limit (provider cap, limited card, or
    fixed price).
  - Any time-billed resource (`createsResource: { text, billedOverTime: true,
    cleanupWithinDays, ceiling }`) must state a real total-cost ceiling (`provider_cap`,
    `prepaid`, or `expires`). Search for a capped offer or existing paid machine; if none
    exists, make resource creation a `human` step grouped upfront while deployment stays
    `agent`.
  - Any real purchase carries `live_payment` alongside `spending` (so `maxAmount` is valid and
    agreement is required even in YOLO), and its last pre-payment check re-reads the price
    and terms.
- **Cleanup:** add a `cleanup` step (`cleansUp: "<resourceStepKey>"`) for every temporary
  resource.
- **External waits:** specify the source to check, when to check, and the `decideBy` date
  after which to ask for a decision.
- **Code `delivery` steps:** target an autonomous code Task or a root Plan — either a flat
  root Plan (exceptionally permitted to hold a single code Task strictly for a runbook
  `delivery` step so staging fixes join the same Plan and PR, without changing the general
  non-runbook Plan rule) or an own-git grouping root Plan when multiple PRs are warranted
  (tested in staging on an ephemeral assembly branch). Specify and approve every referenced
  Plan or code Task in this same invocation BEFORE approving the runbook.
- **Milestones (`milestone`):** group related steps into named parts (for example `"Preparation"`,
  `"Staging verification"`, `"Production rollout"`) so the step approval page shows runbook
  context, the current part, and parallel branches. Keep part names short and consistent across
  all steps in the same part.
- **Destructive flag (`destructive`):** set an explicit boolean on every step: `destructive: true`
  when the step permanently deletes or destroys data, copies, or resources, or commits an
  irreversible loss, and `destructive: false` otherwise. `destructive` drives the destructive or
  non-destructive color on the step approval page; it NEVER replaces or weakens `risks`,
  `tested_backup`, `spending_cap`, or any server safeguard.
- **Human summary (`humanSummary`):** for every step that may ask for human approval, write a
  plain-language `humanSummary` (`{ input, steps: [{ text, note? }], output, approveLabel? }`,
  with 1 to 10 non-blank entries in `steps`) for the human decision-maker instead of relying on
  agent instructions in `action`. State what enters the step (`input`), what it does (`steps`,
  using `note` when a consequence matters), what results (`output`), and an optional action-verb
  `approveLabel` for the confirmation button.

## Write order

1. Create/patch and approve every referenced code Plan or autonomous code Task first.
2. Create or patch the draft runbook (`type: "runbook"`), linking it via `related-to` if
   originating from an existing hybrid ordinary Task (never converting that Task). When
   `deliver` holds that Task, each new root item of steps 1 and 2 first
   [joins the hold](mcp-examples.md#item-held-by-deliver).
3. Call `manage_runbook(operation: "inspect")` on the draft runbook to check
   `journal: "isolated" | "shared"`. If `"isolated"`, ensure every `binding` step uses
   `kind: "human"`. When the runbook has a `delivery` step, read `afterPullRequest` on each step too.
   A step that changes production with `false`, or a staging step with `true`, has a wrong
   `codeAction`, `effect` or `risks`: correct it, then inspect again.
4. Approve the runbook with `update_item(operation: "approve")` unless a draft or later
   approval was requested.

## MCP examples

```json
{"tool":"create_item","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"type":"runbook","title":"Enable billing on staging and production","specification":{"objective":"Deliver billing feature, verify on staging, and deploy to production","completionCriteria":[{"key":"prod-ok","text":"Production serves the tested Git tree and checkout succeeds"}],"limits":[{"key":"cap","kind":"budget","text":"Staging server maximum spend","amount":15,"currency":"EUR"},{"key":"no-prod-secret","kind":"forbidden","text":"Never read or write production secrets in chat"}],"humanNeeds":[{"key":"vault","text":"Unlock staging vault before preflight"}]},"steps":[{"key":"preflight","milestone":"Preparation","title":"Check accesses and browser permissions","action":"Verify staging CLI, credentials, and open staging URL in the browser","kind":"agent","effect":"reversible","destructive":false,"checks":[{"key":"access-ok","text":"Staging CLI and browser site permissions verified"}]},{"key":"deliver-code","milestone":"Code delivery","title":"Deliver billing Plan","action":"Run deliver on the billing Plan with staging-pending","kind":"delivery","requires":["preflight"],"effect":"reversible","destructive":false,"target":{"itemId":"4W1R","outcome":"pull_request_open"},"checks":[{"key":"pr-open","text":"Pull request is open in draft with Staging verification pending"}]},{"key":"cap-check","milestone":"Staging infrastructure","title":"Verify staging spend cap","action":"Inspect prepaid balance and verify hard cap <= 15 EUR","kind":"verification","requires":["preflight"],"effect":"reversible","destructive":false,"provides":"spending_cap","checks":[{"key":"cap-set","text":"Prepaid credit balance capped at 15 EUR"}]},{"key":"create-staging","milestone":"Staging infrastructure","title":"Provision temporary staging host","action":"Create temporary staging host under prepaid balance","kind":"agent","requires":["cap-check"],"effect":"binding","destructive":false,"risks":["spending"],"maxAmount":15,"createsResource":{"text":"Temporary staging host","billedOverTime":true,"cleanupWithinDays":2,"ceiling":"prepaid"},"humanSummary":{"input":"Prepaid staging account capped at 15 EUR","steps":[{"text":"Create a temporary staging server","note":"Billed from the 15 EUR prepaid balance and removed within 2 days"},{"text":"Confirm SSH access to the new server"}],"output":"Temporary staging server ready for test deployment","approveLabel":"Create staging server"},"checks":[{"key":"host-up","text":"Staging host reachable by SSH"}]},{"key":"deploy-staging","milestone":"Staging verification","title":"Deploy PR branch to staging","action":"Deploy deliver-code PR branch onto temporary staging host","kind":"agent","requires":["deliver-code","create-staging"],"effect":"reversible","destructive":false,"usesCodeOf":"deliver-code","codeAction":"deploy","checks":[{"key":"staging-rev","text":"Staging health endpoint serves deliver-code Git tree"}]},{"key":"verify-staging","milestone":"Staging verification","title":"Verify checkout with test card on staging","action":"Run fresh-agent browser checkout using test card on staging","kind":"verification","requires":["deploy-staging"],"effect":"reversible","destructive":false,"usesCodeOf":"deliver-code","checks":[{"key":"version-match","text":"Served revision matches deliver-code tree"},{"key":"checkout-ok","text":"Test card payment succeeds on staging"}]},{"key":"merge-pr","milestone":"Production rollout","title":"Merge tested PR into main","action":"Run merge for the tested PR at the verified commit","kind":"agent","requires":["verify-staging"],"effect":"public","destructive":false,"target":{"itemId":"4W1R","outcome":"merged"},"usesCodeOf":"deliver-code","codeAction":"merge","humanSummary":{"input":"Staging-verified billing pull request","steps":[{"text":"Merge the verified billing pull request into main"}],"output":"Tested billing code merged on main","approveLabel":"Merge pull request"},"checks":[{"key":"merged","text":"PR merged with exact tested tree"}]},{"key":"backup-db","milestone":"Production rollout","title":"Take and restore-test production DB backup","action":"Take production DB backup, restore onto isolated copy, and query rows","kind":"verification","requires":["merge-pr"],"effect":"reversible","destructive":false,"provides":"tested_backup","dataTarget":"production-db","checks":[{"key":"restore-ok","text":"Backup restored onto isolated copy and queried"}]},{"key":"deploy-prod","milestone":"Production rollout","title":"Deploy tested commit to production","action":"Run deploy for the merged revision on production","kind":"agent","requires":["merge-pr","backup-db"],"effect":"binding","destructive":true,"risks":["production","data_loss"],"dataTarget":"production-db","usesCodeOf":"deliver-code","codeAction":"deploy","humanSummary":{"input":"Merged billing revision and verified production database backup","steps":[{"text":"Deploy the merged billing release to production"},{"text":"Run the billing database migration on startup","note":"Modifies production database schema after the restore-tested backup"}],"output":"Production serves the billing release and passes health checks","approveLabel":"Deploy to production"},"checks":[{"key":"prod-rev","text":"Production health endpoint matches merged tree"}]},{"key":"cleanup-staging","milestone":"Cleanup","title":"Destroy temporary staging host","action":"Delete temporary staging host and confirm zero active billing","kind":"cleanup","requires":["verify-staging"],"effect":"reversible","destructive":true,"cleansUp":"create-staging","checks":[{"key":"host-gone","text":"Host deleted and billing stopped"}]}]}}
```

```json
{"tool":"manage_runbook","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"inspect","id":"9RbK"}}
```

```json
{"tool":"update_item","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"approve","id":"9RbK","expectedVersion":1,"expectedEtag":"example-runbook-etag"}}
```

```json
{"tool":"update_item","arguments":{"version_hash":"262c14f897a427839","scope":{"mode":"global"},"operation":"add_link","id":"9RbK","expectedVersion":1,"expectedEtag":"example-runbook-etag","kind":"related-to","sourceId":"9RbK","targetId":"7TxA"}}
```
