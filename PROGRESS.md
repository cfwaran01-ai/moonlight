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
- No Actions run returned for initial setup commit. Next verify installation, inspect kitchen routing, confirm role matrix and obtain private exports before staging migration.
