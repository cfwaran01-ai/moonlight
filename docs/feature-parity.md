# Moonlight staging review

The feature branch starts at 009bf4e, the restored service with simplified Sahal checkout. The staging bootstrap is restricted to moonlight_restore on restore-db with the test Worker. Keep production on its existing release until approval.

## Review

- Reload Odoo after saving any work. Use the applications button or Alt+H, search for Sales, and expand the current application's menu in the sidebar. On phones, use the menu button in the launcher. Escape closes it.
- Check Inventory Settings for Variants. Under POS Products check Product Variants and Pricelists. Check Configuration for Products → Attributes and Presets.
- Register 4 uses Dine-in by default. Takeaway has no customer identification requirement in the preset. The menu still requires a phone for takeaway. Neither preset sets a fiscal position, delivery, timing, or a special price. The standard register pricelist has no price rules. The Worker still receives the product sales price including variant extras.
- The one-time settings step uses Odoo group and POS configuration methods. It never closes sessions. If Odoo blocks an active-session change, seek owner approval before closing. Save and synchronize any pending POS work before refreshing a register.
- The disposable build database checks the active-session setup, online preset mapping, payments, CSS, visibility, variant creation and a customer quotation through picking and draft invoice. Build tests use no customer data. Run the local unit and client suites with python -m unittest discover -s tests, python -m unittest discover -s deployment and node --test tests/*client.mjs.

## Backup and rollback

The staging volume contains a private pre-change directory at /var/lib/odoo/pre-parity-20261221. The PostgreSQL custom dump, compressed filestore rooted at moonlight_restore, and SHA-256 manifest belong together. They are on the same persistent volume as the staging application. No copy goes into source control. Take a separate protected off-volume copy before any production work.

For rehearsal, provision an isolated PostgreSQL 16 instance and separate Odoo volume without outbound jobs. Verify both SHA-256 values against manifest.json. Restore database.dump using pg_restore with --exit-on-error --single-transaction --no-owner --no-acl into an empty database owned by the Odoo role. Extract files.tgz under the new volume's filestore directory and ensure the directory name matches the restored database. Start the prior Odoo image on that pair with the menu bridge disabled. Check attachment checksums, tax settings, payment history, products and session totals. Do not downgrade code alone against the upgraded database. Preserve any later transactions and obtain approval before changing active services.
