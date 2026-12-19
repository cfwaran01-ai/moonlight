# Development progress

## 2026-12-16 • Partial authenticated audit
- Verified app launcher, POS floor records and table lists, payment journals, category list and POS-filtered product count. Keep identifying labels and business data private.
- Preserve case-sensitive payment records and similar categories by external ID. Do not renumber nonconsecutive tables.
- Source version, module technical names, layout coordinates, full catalog, taxes, kitchen, receipts, permissions and operational behavior remain unverified.
- No production changes or exports. Next inspect settings and reporting, then validate isolated setup.

## Isolated environment
- Added Compose, local installation instructions, Community dependency addon and disposable installation check. YAML, shell syntax and manifest checked locally. Docker unavailable here. Verify CI before claiming installation.

## Settings review and offline reconciliation
- Source confirmed as Odoo 19 Community. See [audit](docs/audit.md) for settings, evidence limits and migration sequence. Both catalog pages checked for names and prices.
- [Sahal offline review](docs/sahal.md) passes four synthetic tests via python -m unittest discover -s tests. Actual export adapter and Odoo integration pending.
- User screenshot confirms Restaurant install #1 and #2 passed. Next inspect kitchen routing, confirm role matrix and obtain private exports before staging migration.

## Catalog staging
- Added [catalog converter](docs/catalog.md) and synthetic repeat-import check. Seven local tests passed including four Sahal tests. Fixture generation, shell and YAML syntax passed. Odoo ORM check awaits Actions.
- No real exports or production writes. Next check Actions, validate private mappings, and confirm layout coordinates and kitchen routing.

## Floor preparation
Ten local tests passed. Private preview generated with provisional positions. No actual coordinates, POS assignments or Odoo import verified. See [layout](docs/layout.md).

## Staging components
15 local tests passed including simulated ORM payment review and station grouping. Manifest path and CSS braces checked. No working local Chromium or Docker. Verify POS assets visually, real ORM fields and station mappings in staging. No printer, live API, private product export or persistent test host connected.

## Codespaces
Added postStart automation. JSON and Bash syntax plus mocked first boot and restart passed. Actual Codespace and login pending. Use private port 8069 only. Stop when idle. Rebuilds or deletion can lose Docker volumes. Use synthetic data.

## Staging import verified
- Codespace connected with private port forwarding. [Migration](docs/staging-import.md) passed rollback-only run, staging commit and independent ORM verification. Source geometry supersedes the provisional grid. Product photos, category links, prices, floor assignments and payment method links checked. No POS orders created.
- Private database and filestore archives checked within Codespaces. No private files tracked. 18 local tests passed. Production accessed through read-only exports.
- Next verify visual rendering, QR ordering, employee access, kitchen output, printer and receipt parity in staging. No live financial integration, staff credentials, opening balances or transaction history migrated.

## Kitchen and training roles
Standalone moonlight_kitchen backend app and staging-only role script added. 20 tests and JS/XML syntax checks passed locally. Odoo verification pending. No secrets in source.

## Training access
Installed kitchen module and provisioned isolated training identities with a POS-only waiter. Odoo role checks passed before and after provisioning. Test credentials remain private. Staging web service restarted. See [Kitchen guide](docs/kitchen.md). Ticket integration and browser printing still need verification.

## Kitchen verification
The Odoo shell integration test passed for sent orders, revisions, stale actions, service and cancellation. No test orders or sessions remained. Odoo registered the kitchen menu and all three assets. The client mock checks polling, status calls and browser print invocation. Physical print output and live UI remain unverified. Added missing-PIN protection for the original staging administrator.

## 2026-12-17 staging verification
Applied missing PIN protection on moonlight_dev. Rechecked the access matrix in a fresh shell. Both access files have mode 0600 and no private files are tracked. Repeated the ticket integration test after the change and confirmed zero residual orders and sessions. Browser dialog and physical paper output still require device testing.

## Full migration preparation
Company logo, A4 layout reference, font and colors committed and verified in training. Captured source receipt fields and internal user mappings privately. Receipt updates deferred due to active training register. No user provisioning from source or historical restore yet. Backup archive preflight added. 22 local tests passed. Awaiting private ZIP with database, filestore and compatible vendor modules. Inspect module parity before restoring into a separate environment.


## Private history snapshot, 2026-12-17
Read-only POS, financial, purchasing, contact and stock CSV exports packaged privately with earlier source exports and an offline SQLite copy. Verified archive checksums, database integrity and row counts. Run python tools/check_history.py /private/path/history with English CSV exports and keep output private. Three focused tests passed. Journal entries balance and payment sums match exported Paid values. Review order total differences before importing. An open register requires a fresh comparison at cutover. Historical posting, reconciliation reconstruction, attachment coverage and source account activation remain pending. No server backup available.

## Training history import, 2026-12-17
Created a pre-import training database dump. Installed moonlight_history and loaded the verified history CSV subset and order review rows in the isolated training database. The loader checked per-dataset counts before commit. Independently checked PostgreSQL totals, Odoo administrator search and view loading, restricted access and local login HTTP 200. External browser navigation remains untested. History is searchable and separate from operational tables. No source accounts activated or historical transactions posted.

## Training POS roster replacement
Imported a private reviewed employee roster. The training administrator employee retained the original user link and PIN; the remaining employees received basic POS access with separate test PINs and no new backend accounts. Archived dummy POS employees without deleting their records. Dry run passed and database backup completed before commit. Independent ORM verification confirmed the new roster, no active dummy employees, unchanged empty opening-control session and unchanged history row count. Actual browser PIN entry was not tested. No employee details or credentials committed.


## 2026-12-17 • Dedicated POS credit and screensaver branch
- Private staging database dump and filestore archive made in Codespaces. Archive contents and SHA-256 checks verified; a restore test is not yet performed. The POS had an open session, so no register settings or staging data were modified.
- Added optional `moonlight_credit` (native unpaid invoices, separate administrator PIN, online-only approval RPC, retry/audit, native later collections) and `moonlight_pos_saver` (native overlay branding and CSS motion). See [setup and acceptance tests](docs/pos-credit.md).
- 27 local unit tests passed, including the existing regression suite and new manifest/XML checks. Python bytecode, JavaScript syntax and shell syntax passed. Added disposable Odoo integration suite; CI, actual browser rendering and device workflow verification pending. Main remains untouched. Do not activate until the separate test passes.

- Initial isolated Odoo run discovered a fixture setup issue: test cashier lacked the standard internal User group. Both addons installed; one security test passed, two tests errored on fixture ACLs. Corrected the fixture, documented the required non-administrator POS backend login, and added a lightweight original smoke image. Re-run is required before release.

- Corrected Odoo integration run on isolated Codespace database: 3/3 tests passed (unauthorized sync, approval and idempotent retry, native partial/full collection, cash fallback and enrollment ACL). GitHub Actions Restaurant install #19 passed. Restored the database dump and filestore into a separate preview database, installed both addons there and verified that the original columns of eleven business tables were byte-equivalent by count and ordered JSON row hash, including floor/table, product, payments, sessions, orders and journal data. Restored company logo and registered POS assets verified. No change to active training or production registers.
- Added five mocked frontend scenarios (native delegation, offline credit, missing customer, lost connection, successful online credit). All five passed locally. Extended ORM tests for altered total, rate limiting, recorded payment history, immutable payment and session closure; re-run pending. Added CI guard against a zero-test false pass. Actual browser interaction, physical receipts and table transfers/splits remain to be verified.

- Expanded Codespace Odoo integration run: 5/5 passed, including rate limiting, untrusted amount rejection, payment history, edit restriction and native session close. Added compatibility for existing customer-account methods on an enabled register: all require the same online approval and remain usable. Added a dedicated test for this case; final rerun pending.

### Verification checkpoint
- Final code revision `c49e2dc`: all **6 Odoo integration tests passed**, zero errors/failures on official Odoo 19.0 (20261215); **27 Python tests** and **5 client mock scenarios** passed locally. GitHub Actions #20 passed (previous code revision) and #21 passed for the final code revision.
- The restored staging clone's product image attachment checks passed for **810** checksums; the restored company logo loaded. Native production POS asset bundle successfully compiled JavaScript, XML templates and CSS with both addons present. Eleven existing business tables matched on all original columns; 4 restaurant floors and 96 tables preserved. No business records were changed by installing the addons on the clone.
- Release gate: verify interactive POS on a private preview (desktop/tablet/mobile saver and unlock, physical receipt, table transfers/splits, normal offline reconnection). Credit must be activated only after the staging register closes normally and a system administrator enrolls a distinct PIN. Shared terminals must have a non-administrator backend login. No merge, activation, or production write performed.

## December 18 • Preview artwork
Updated the idle overlay with the supplied logo and smoke photo. Added static/src/preview.html for standalone visual review. Local checks passed (27 Python, 5 client mock scenarios and JS syntax). The separate preview register had credit enabled on December 17. Authenticated POS testing and administrator approval PIN enrollment remain pending.


### December 18 • Transparent screensaver logo
Use an inline SVG alpha filter on the original artwork in the preview and idle overlay. 28 Python tests including alpha mapping and 5 checkout mock scenarios passed. No database or filestore changes. Docker unavailable locally. Live rendering, PIN enrollment, checkout and the interactive release checks above remain open.

## December 18 • Section printing on feature/kitchen-section-print
- Backed up the local workspace before edits. Both private Codespace database dumps and matching filestore archives passed archive listing and SHA-256 verification before any staging upgrade. No restore test or deployment performed.
- Extended moonlight_kitchen with per-register category mapping and 58/80 mm browser printing. Reused preparation snapshots and category routing. A server-side batch ledger tracks attempted, failed, partial and confirmed delivery. Administrator history supports review of reductions, cancellation tickets, recovery and marked reprints. See docs/kitchen.md.
- Passed 31 local Python tests, client mocks, XML and JS checks. Odoo integration passed cashier restrictions, incremental quantity changes, partial delivery, retry, administrator reprint and cancellation approval. Chrome rendered a mixed ticket in real POS. The first complete workflow test timed out waiting for network idle after printing. Updated it to wait for server acknowledgement and added a restaurant table test. See final test results below.
- The print boundary is simulated in Chrome. Physical output, automatic cutting, split/transfer identity changes and shared-device waiter PIN switching remain unverified. Native sale cancellation permissions are unchanged.

### Verified kitchen printing checkpoint
[GitHub Actions 50337875180](https://github.com/cfwaran01-ai/moonlight/actions/runs/50337875180) passed on 640ea7d. The isolated Odoo 19 kitchen test and all six credit tests passed. Playwright drove Chrome against the actual Odoo restaurant POS, selected Table 1, added two products, checked both pages and server acknowledgement, repeated the action without a new print, then increased food and drink separately and verified one additional unit on only the correct page. The browser fixture simulated print failure and retry, checked notes and the REPRINT label. Chrome captured the print documents in memory. No physical printer, staging upgrade, or production access was involved.

### Register 4 Kitchen Print visibility — 2026-12-18

- Added Kitchen Print before Customer Note in Actions alongside the existing desktop toolbar shortcut. The first Chrome assertion timed out despite both labels being rendered. Added an accessible label and targeted the menu button directly. [Run 50340782003](https://github.com/cfwaran01-ai/moonlight/actions/runs/50340782003) passed on e363e8c, including the visible and enabled menu check, browser print workflow, kitchen integration and six credit tests.
- Verified a new private preview database dump catalog and filestore archive listing. Upgraded only the port 8070 preview from 2657231 to e363e8c. Enabled 80 mm browser printing on register 4 for Breakfast and Dinner (Kitchen), Cold Drinks and Hot Drinks (Barista). Verified the open session, saved routes, POS asset entries and Odoo login redirect. Wait for sync before hard refresh.
- FLAVOURS remains unassigned pending routing guidance. An order containing an unmapped item requires review. Authenticated staging UI and physical printing remain unverified. Production unchanged.

### Restaurant button visibility after upgrades — 2026-12-18

Register 4 returned 80 mm through the POS loader and the prior bundle contained the action. The cause on the user's device remains unconfirmed. Both buttons previously depended on the local paper value. Commit cb8364f keeps them visible for restaurant registers and checks paper configuration online before sending to preparation. A disabled register displays a setup message. Server authorization remains unchanged.

31 Python tests and client checks passed. [Run 50356876370](https://github.com/cfwaran01-ai/moonlight/actions/runs/50356876370) passed with stale paper data injected in Chrome, both buttons visible, print workflow, kitchen integration and six credit tests. Verified private preview dump catalog and filestore archive before deploying the JS/XML change on 8070. Register 4 remained open. Verified the served asset 4cd6c0e contains both controls and the settings guard. Login redirect verified. Signed-in staging display and physical printer remain unverified. Sync before reloading and retain browser storage.

### Register 4 category routing — 2026-12-19

Backed up the preview and added Cold Juice, Cold Juices and Flavours to Barista alongside Cold Drinks and Hot Drinks. Kitchen retains Breakfast and Dinner. Verified the saved settings in a fresh Odoo shell. The reported pair produced one Barista group and all POS products in these seven categories routed without conflicts. Configuration only. No physical print or production changes. The original four-category setup helper would reset these additional mappings if rerun.

### Moonlight Accounting — 2026-12-19

Installed revision 439c4fd on the existing private 8070 preview after checking the database dump catalog and matching filestore archive. The new app uses native posted journal items and payment settlement. No parallel posting, standalone reconciliation or Sahal feature. See [accounting guide](docs/accounting.md) for access, timing and cash classification limits.

- 34 local tests passed. [CI run 50439896608](https://github.com/cfwaran01-ai/moonlight/actions/runs/50439896608) passed all eight accounting integration tests, six credit tests, kitchen test and accounting and POS browser checks. Isolated fixtures covered the 74 vendor bill, 40 on the 10th and 34 on the 12th, customer collections, purchase billing, repeated POS sync and closing, cash, credit notes, periods, company isolation and permissions.
- Installation preserved counts of moves, journal items, payments, POS orders, purchases and stock moves. Verified the app icon and administrator menu, all 18 report and period combinations in Odoo shell, open register and login redirect. The preview company had no posted entries. Historical financial completeness and nonzero preview balances remain unverified. Browser tests used the isolated database. No production changes.

### Accounting scope decision — 2026-12-19

Historical accounting migration is excluded and no longer pending. This supersedes earlier full accounting restore plans. Use new entries only and retain native settlement. Checked Compose, staging import and installation scripts for automatic history loading. The separate archive loader was not run. No database, backup, archive or POS changes.

### Amber POS screensaver — 2026-12-19

Updated the native saver styling and standalone preview with the existing brand and steam assets. Three CSS layers drift behind a stationary warm logo. Reduced motion keeps a still background. No change to authentication, unlock handling or idle timing.

34 local tests and [CI 50443652041](https://github.com/cfwaran01-ai/moonlight/actions/runs/50443652041) passed. Chrome checked animation frames, centering, clock/date and reduced motion at 1280×720, 390×844, 844×390 and 768×1024. Verified the private preview backup catalogs before deploying 95c5c3e. Confirmed the live preview and compiled POS bundle 5f93ea0. Register 4 remained open. Signed-in idle activation and unlock were not exercised. Sync orders before reloading an existing tab. No production changes.
