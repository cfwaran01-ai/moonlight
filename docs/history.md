# Moonlight History

Sign in with the original training administrator. Open Moonlight History and expand a dataset. Search by Source ID or Parent Ref. Use Needs review within Pos Orders. Order Differences contains one matching comparison per flagged order. For Pos Lines and Pos Payments the parent reference is the source order ID. Purchases are individual lines grouped by parent order ID. Transactions and Ledger describe the same journal items. Never add the two together.

The standalone reader group initially contains only the training administrator. It grants access to the entire archive across companies. Keep it off shared and demo accounts.

For an empty training archive only, back up the database, install moonlight_history and privately stage a reviewed ZIP at /tmp/history.zip inside the web container. It must contain the flat CSV filenames listed by LABELS in tools/load_history.py, including order_differences.csv. The downloadable snapshot has a different directory structure. Verify a trusted SHA-256 digest and pass it as IMPORT_SHA to the Odoo shell running the loader on moonlight_dev. Remove the temporary container copy after verification. The loader refuses an already populated archive. Compare committed dataset counts with the source and check reader permissions before release.

No general ledger, stock, customer, payment or register postings are made. Source amounts remain text. Resolve discrepancies and missing reconciliation links before considering a separate operational migration.
