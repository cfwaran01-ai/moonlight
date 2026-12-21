# Moonlight integration
- [x] Inspect both main branches and isolate development.
- [x] Implement catalog producer and install checks.
- [x] Verify Worker, browser and Odoo tests and connected staging sync.
- [x] POS ordering and kitchen acceptance.
- [x] Synthetic Sahal verification and offline recovery tests.
- [ ] Target register, physical hardware and production approval.

GPS fallback approved by owner: require phone and verified Sahal for Takeaway. Do not enable unverified coordinates or merchant details.
Verified in GitHub Actions using disposable data. ERP run 50469177876 and connected menu run 50469550837. Live product matching remains subject to review.
Connected order test 50470356350 and ERP tests 50470421629 passed. Physical speakers and printers remain unverified.
Connected Sahal test 50470772873 passed with synthetic merchant data. Complete the release checklist before enabling live orders.


## 2026-12-20 migration rehearsal
- [x] Recheck source archive checksums and prior CI job results.
- [x] Prepare separate Railway app and database volumes and test archive validation.
- [ ] Transfer and verify restored data on Railway, including the separate history model.
- [ ] Verify a restart, permissions, POS, accounting and kitchen UI before linking Cloudflare.
- [ ] Verify backups and obtain owner approval before switching traffic.

See [restore and rollback](deployment/README.md).

- [x] Codespaces internal-only rehearsal using 6d57fad. Verified 1,431 stored files with zero checksum mismatches, 162 product images, 85,781 history rows, 96 tables, 7 employees and 5 orders after upgrade. All eight modules installed. Login GET 200 and unauthenticated POS 4 GET 303. No authenticated test yet. Native journal entries and stock moves were both empty in the source.

## 2026-12-20 • Connected staging verification

- [x] Isolated Cloudflare Worker https://moonlightcafe-menu-test.cfwaran01.workers.dev and D1 moonlight-menu-test. Verified five tables and three indexes. Deployment restricted to staging/railway-menu. No live account changes.
- [x] Railway moonlight-restore running private commit 3550daf on staging/private-menu-bridge. Original private volume and database retained. No public login. Restart verified 1,431 file-backed attachments.
- [x] Odoo matched 157 product IDs, names and prices, and 15 category IDs, names, parents and sequences. 117 product image mappings. Review remaining 40 placeholders and category exclusions before launch.
- [x] Search, cart and Takeaway fallback on deployed menu. Two Somali teas at $1.20 each. One unpaid test receipt pending. Odoo register 4 pending count changed from zero to one. No receipt was verified and no order accepted.
- [x] One configured Sahal payment method and three eligible employee verifiers under existing register permissions. No employee PINs or real payments used.
- [ ] Confirm staff login, POS notification and order identity on screen. Verify authorized decisions, inventory, kitchen devices and accounting before release. Confirm isolated staff backend and custom photo edits.
- [ ] Obtain separate production approval. This test deployment must never receive live payments.

### Rollback

Pause the private bridge by disabling ML_PRIVATE_STAGING_SYNC and redeploying the private service. Keep upload and bootstrap disabled. Retain the PostgreSQL and filestore volumes as a pair. Restore the previous private service source at 417cb6f if required. Back up D1 before changes and retain pending rows. Revert the Worker to the last verified staging version with its matching verifier. Never point the test database at the live Worker. Keep CHECK_RESTORED_COPY enabled during read-only migration verification and retire the fixed baseline check before legitimate POS transactions change record counts.

## POS idle artwork · 2026-12-20

- [x] Use the supplied full-color Moonlight Café photo with moving steam and a reduced-motion setting. Keep native idle, wake and clock behavior.
- [x] Verify identical decoded pixels after removing photo metadata. Run Python and client regression suites.
- [ ] Check idle and wake on a physical register before production rollout.

## Standard Sahal checkout · 2026-12-20

- [x] Keep regular checkout native. Takeaway uses the configured method, a displayed total and one confirmation. No receipt fields, verifier list or payment PIN.
- [x] Preserve existing payment records and legacy audit columns. Keep register, employee, amount, stock and order checks. Retain authorization for rejection, dine-in and credit.
- [x] Add double-click and payment payload tests plus disposable PostgreSQL/Odoo tests before the staging image can ship.
- [ ] Production requires approval, backup, module upgrade of moonlight_online and reload of POS clients. Roll back code and upgrade the previous module views together. Never replay a posted payment.

## Feature parity · 2026-12-21 · staging 4f626ca

- [x] Back up the restored staging database and filestore before changes. Verify dump readability and attachment checksums. See [recovery notes](docs/feature-parity.md).
- [x] Reproduce libsass incompatible px and % in finance.scss. Rebuild backend, print and POS bundles and check for CSS error markers.
- [x] Confirm Variants in Inventory settings and both POS product menus. Create a temporary two-variant template in the disposable database.
- [x] Confirm Dine-in as default and Takeaway as the other available preset. Verify online table assignment and simplified Sahal payment without closing register 4.
- [x] Confirm Flexible Pricelists and Moonlight · Standard (USD). All 157 menu prices matched. Test Worker reported 15 categories and 117 images.
- [x] Install native Sales and Inventory integration. Confirm Sales actions for two active settings administrators. One received basic Sales access. Verify customer, quotation, sale, picking and draft invoice in a disposable Odoo database.
- [x] Verify browser navigation, keyboard search opening Quotations, expanded sidebar, logo and 14 app icons. Register loaded through the employee login screen. Local suites passed 34 unit, 5 deployment and 5 client tests. Four online Odoo tests passed.
- [ ] Check physical tablet and phone layout, rehearse an off-volume restore and obtain approval before production.
