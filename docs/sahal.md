> Archived. Standalone reconciliation is outside the current project scope. Moonlight Accounting does not install or call these tools.

# Sahal offline review

Use Python with openpyxl 3.1.x. Prepare two private XLSX copies for the same local business period, currency and timezone. Use only Sahal POS receipts and merchant activity. Exclude refunds for separate review. This normalized format has not been validated against the original workbooks.

Active worksheet headers in order
- POS — id, time, amount
- Merchant — id, time, amount, direction

Use unique ASCII alphanumeric text IDs, Excel date-time cells, positive amounts with at most two decimal places and CREDIT or DEBIT. Debits are excluded. No formulas.

Run `python tools/reconcile.py private_data/pos.xlsx private_data/bank.xlsx private_data/report.csv`. The output must be new. Only mutually unique exact amounts within five minutes qualify as candidates. Ambiguous entries require review on both sides. The time window is provisional. No entries are posted and no live API is contacted. A future adapter should supply verified credits to the same review step.

## Development database adapter

Use a private USD statement in Somalia local time for one calendar day. Install openpyxl in the isolated Odoo image if missing. Prepare a private directory containing bank.xlsx with write access for the container user. Set PRIVATE to its absolute path and METHOD_ID to the verified staging Sahal method ID. Run from the repository root with the staging database initialized. Change the sample date before use.

```sh
docker compose run --rm -T -v "$PWD/tools:/opt/review/tools:ro" -v "${PRIVATE:?}:/private" -e METHOD_ID="${METHOD_ID:?}" web odoo shell -d moonlight_dev --no-http <<'PY'
import os, sys
from datetime import date
sys.path.insert(0, '/opt/review')
from tools.sahal_pos import review
review(env, int(os.environ['METHOD_ID']), date(2026, 1, 2), '/private/bank.xlsx', '/private/review.csv')
env.cr.rollback()
PY
```

Review cross-midnight payments, refunds and ambiguous rows separately. No accounting entries or bank requests are made. ORM behavior awaits an Odoo environment.
