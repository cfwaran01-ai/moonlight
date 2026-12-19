# Project specification

## Source and target
- Existing production POS: https://moonlight.sagalapps.com/pos/ui/1/login
- Target: **Odoo 19 Community Edition**, not a from-scratch ERP.
- GitHub repository: `cfwaran01-ai/moonlight` (public).
- Business: Moonlight Café, single location.
- UI language: English.
- Design: replicate existing workflow and floor layout, then apply premium black-and-white Moonlight branding subject to audit.

## Scope
- Restaurant POS: menus, ordering, floors/tables, payments, receipts, cashiers, waiters, kitchen workflows.
- Related inventory, purchasing, accounting/reporting, and employee access as supported by Odoo Community and approved addons.
- Product import: categories, names, prices, and photographs from authorized export.
- Desktop, tablet, and mobile usability.
- Offline POS with safe sync/conflict strategy where technically feasible; test against actual Odoo 19 POS behavior.
- Configurable native payments. Standalone reconciliation tools, including Sahal workflows and API integration, are outside the active scope. Keep internal Odoo matching and settlement intact.
- Test hosting: prefer a low-cost/free environment if reliable persistent PostgreSQL/storage is available; otherwise local Docker is the initial environment.

## Implementation rules
1. Audit the existing system read-only; do not guess current settings or data.
2. Reuse upstream Odoo 19 Community modules and compatible open-source additions, respecting licenses. Do not copy third-party proprietary code.
3. Develop version-specific custom addons only for missing requirements.
4. Use a separate development database; never modify the live production database.
5. Use short, targeted file inspection, incremental changes, and focused tests to control AI token use.
6. Keep `PROGRESS.md` current with completed tasks, blockers, and next steps.
7. Never publish credentials, customer data, real transaction exports, backups, or financial records.

## Audit checklist
- [ ] Confirm source Odoo edition/version and installed modules.
- [ ] Document POS login, screen flows, product categories, prices, photos, and payment methods.
- [ ] Document restaurant floors, table positions/names, splits/transfers, kitchen, and receipts.
- [ ] Identify current employee roles and access controls without exporting personal information.
- [ ] Identify inventory/accounting/reporting and custom integrations.
- [ ] Plan authorized data export and mapping to Odoo 19 Community.
- [ ] Record feature parity gaps and approvals before implementation.

## Additional acceptance criteria
- QR catalog and optional table orders, management dashboard, recipe consumption where needed and kitchen status display.
- Verify administrator, manager, cashier, waiter, kitchen and accountant privileges separately.
- Register supplier and customer payments against posted documents. Check residuals after partial and full settlement.

## Full historical restore
Extend the scope to historical records, accounting, user memberships, logo and print layouts. Use a separate isolated restore with a private Odoo backup and authorized compatible addons. Keep outbound mail, payment integrations and scheduled jobs off. Verify accounts and access, record counts, linked documents, inventory valuation, journal balances, tax totals and outstanding reconciliations before any cutover. Never publish backup contents or transfer active authentication secrets into the training system.


When a server backup is unavailable, preserve authorized read-only list exports privately with source database IDs and integrity checks. Treat the result as a review snapshot. Keep operational posting and any eventual cutover separate.


## POS credit and screensaver
Add optional Community addons for an online-only, administrator-approved Customer Credit / Invoice payment method with a posted unpaid invoice, native later payment registration, customer balance/history and immutable approval audit. Use a separate administrator approval PIN (not the shared staging login PIN). Retain native non-credit workflows, accounting and sync. Customize only the native idle overlay with the company logo, dark coffee colors and slow reduced-motion-aware smoke. Install and validate on a separate test database before enabling on any open register.

## Kitchen printing
Extend moonlight_kitchen with optional browser printing on one thermal device. Route Dinner and Breakfast to Kitchen, Cold Drinks and Hot Drinks to Barista. Separate pages, price-free tickets, confirmed incremental quantities, failure recovery and administrator reprints and cancellation tickets must coexist with the existing preparation board. Verify physical cuts and output on the target device before rollout.

## Moonlight Accounting
Use one Odoo 19 Community app on the restaurant database with a dedicated icon, accountant and manager access, native customer and supplier documents, employee expenses and operational links. Daily, monthly and yearly reports use posted journal items in the active company. Include Profit and Loss, Balance Sheet, Cash Flow Statement, General Ledger and Trial Balance. Do not duplicate POS or purchase entries. Verify that a 74 bill paid in installments of 40 on the 10th and 34 on the 12th leaves 34 then zero.
