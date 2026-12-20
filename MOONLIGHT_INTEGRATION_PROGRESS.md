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
