# Moonlight Accounting

Install the technical module `moonlight_accounting` from the accounting branch. It depends on the existing Moonlight Restaurant bundle. Use a private staging copy, back up the database and matching filestore and keep the same addon path as the running service. For a local Compose environment with an initialized training database, stop the training web service before installation.

```sh
docker compose stop web
docker compose run --rm -T web odoo -d moonlight_dev -i moonlight_accounting --stop-after-init --no-http --max-cron-threads=0
docker compose start web
```

Use `-u moonlight_accounting` for upgrades. Do not run fixture scripts on operational databases. Refresh the web client after installation. Open **Moonlight Accounting → Dashboard**. Use the report selector or Statements menu and choose a date and Daily, Monthly or Yearly. Refresh after new postings. Calendar periods include the whole selected day, month or year. An annual report is a calendar year, even if the company's fiscal year differs.

## Starting fresh

Use new transactions only. Leave legacy balances and transactions in the source system. Do not load historical accounting exports, replay old POS sessions or post old purchases. Keep private backups and archives separate. Payments against new invoices still use native Odoo settlement.

## Access and workflows

- Native Accounting User or Accounting Manager membership controls dashboard access. Menu visibility alone does not grant accounting rights. Native journal, company, POS, Purchasing, Stock and Employee Expenses permissions still apply. A POS-only cashier cannot run the finance report. Select a single company when comparing standard document lists with statements.
- For a credit purchase, confirm the purchase order, receive stock where required, and create the vendor bill from that order. Verify quantities, taxes, account and date before posting. Do not enter a second bill manually. A purchase order alone does not create an expense.
- Open **Vendors → Vendor Bills**, select the posted bill and choose **Pay**. For a 74 total enter 40, the actual journal and the 10th, leaving the difference open. The amount due becomes 34. On the 12th register 34 against the same bill. The remaining amount becomes zero. Check payment history before retrying after a connection failure. Never post a second expense to record a payment.
- Use **Customers → Customer Invoices** for income and collections. Existing invoiced POS orders already have invoices. Apply receipts to those documents. POS receipts appear in the accounts when Odoo posts them, usually on session closing for non-invoiced orders. Open sessions may therefore differ from accounting totals.
- Use employee expenses for staff spending and the standard approval and posting steps. Open stock moves to inspect receipts. Valuation and cost recognition follow the product, accounting policy and localization configured in Odoo. Physical stock changes alone do not necessarily create journal entries.
- Standard journal entries support other income and expenses. The app installs no reconciliation workspace, Sahal connector, automated posting loop or duplicate ledger. Native payment matching stays active.

## Reading the reports

Posted items only, in company currency, excluding off-balance accounts. The app never adds imported historical snapshots to journal totals. Reports cover posted activity in this database. A period opening balance carries forward earlier entries from these new books.

- Profit and Loss uses activity in income and expense accounts, net of returns. The balance sheet carries all activity through the period end, including cumulative unallocated earnings. A nonzero difference needs investigation.
- Receivable and payable cards are net ledger balances at period end, including advances and credits. Customer and vendor lists show currently outstanding documents. A bill paid later can appear in an earlier ledger balance and be absent from today's open list.
- Trial Balance and General Ledger show debit-positive and credit-negative balances. Select an account for running totals or use Journal items for native search, grouping and export. Opening balances are cumulative. Odoo closing entries determine when income and expense accounts reset.
- Cash Flow uses net movements per posted entry on Cash and Bank accounts. Internal cash-to-bank transfers net to zero. Outstanding receipts and payments on clearing accounts settle documents but do not affect cash until a cash or bank posting. Never post a duplicate payment to make the cash report match.
- Classification uses counterpart types. Income, expense, receivable and payable default to operating, fixed and noncurrent assets to investing, and equity and long-term liabilities to financing. Ambiguous types go to review. Use **Classify cash movements** to correct an individual move, particularly an asset purchased on credit, financing through short-term accounts or a mixed transaction. One classification applies to the net movement. There is no allocation of a single move across several activities. Clearing the override restores automatic classification. Classification does not change debits, credits or settlements.
