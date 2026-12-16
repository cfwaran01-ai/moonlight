# Sahal offline review

Use Python with openpyxl 3.1.x. Prepare two private XLSX copies for the same local business period, currency and timezone. Use only Sahal POS receipts and merchant activity. Exclude refunds for separate review. This normalized format has not been validated against the original workbooks.

Active worksheet headers in order
- POS — id, time, amount
- Merchant — id, time, amount, direction

Use unique ASCII alphanumeric text IDs, Excel date-time cells, positive amounts with at most two decimal places and CREDIT or DEBIT. Debits are excluded. No formulas.

Run `python tools/reconcile.py private_data/pos.xlsx private_data/bank.xlsx private_data/report.csv`. The output must be new. Only mutually unique exact amounts within five minutes qualify as candidates. Ambiguous entries require review on both sides. The time window is provisional. No entries are posted and no live API is contacted. A future adapter should supply verified credits to the same review step.
