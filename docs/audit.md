# Read-only findings • 2026-12-16

General Settings → About confirms Odoo 19.0 Community. Rebuild configuration on the same major version. The launcher exposes Sales, Dashboards, Premium Accounting, POS, Purchase, Inventory, Employees and vendor extensions. Launcher labels alone cannot establish addon names or license terms.

| Observed | Target and verification still needed |
|---|---|
| Restaurant mode, presets, employee login, bill splitting, early printing, images and self-service invoicing enabled | Configure pos_restaurant and pos_hr in isolation. Test roles, transfers, splits, refunds and receipts. Both discount settings were off. Keep overrides restricted pending role checks. |
| QR menu + ordering, table service, English US | Test pos_self_order. Pay after each order carries an Enterprise warning. No online payment capability confirmed. |
| Vendor ticket title/footer and split kitchen printing controls, native preparation printers off | Inspect routing before implementing independent output. Display and order status behavior unknown. |
| Orders, Sales Details and Session Report menu entries | Validate totals privately. Premium Accounting parity and financial statements unverified. |
| Both POS product pages reviewed for labels and prices, category list, all floor table lists and payment journal mappings viewed | Reconcile external IDs against authorized exports. Do not merge duplicate labels, normalize account names or repair numbering automatically. |

## Private migration sequence
Use approved existing external IDs or a private crosswalk. Avoid source operations that generate new IDs. Import categories before templates and variants. Preserve currency, units, tax mappings, descriptions and image binaries. Resolve POS configuration before linking floors and tables. Verify coordinates, dimensions, shape, seats and rotation against the source. Compare export and destination by ID, including image hashes before resizing. Repeat in staging to check idempotence.

Outstanding evidence includes exact installed modules, private configuration export, physical layouts, images, permissions, print samples, stock rules, purchases and accounting. No customer or staff records are required. Never open a live cashier session to test.
