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

- [x] Restored the source on separate Railway volumes. Both redeployed. All 1,431 file checks passed again. Login health check passed, public transfer domain removed. Original deployment unchanged.
- [x] Synthetic admin and employee used actual Chromium in an internal-only Codespaces rehearsal. Register 4 inbox opened at 1280, 820 and 390 px. Screensaver preview passed at 1280x720, 390x844, 844x390 and 768x1024. No live credentials tested.
- [ ] Verify real account access, kitchen hardware, receipts, accounting and integration before cutover.
