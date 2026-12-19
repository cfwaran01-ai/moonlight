#!/bin/sh
set -eu
log=$(mktemp)
trap 'rm -f "$log"' EXIT
docker compose run --rm -T web odoo -d moonlight_finance_ci -i moonlight_accounting --without-demo=all --test-enable --test-tags /moonlight_accounting --stop-after-init >"$log" 2>&1 || { tail -180 "$log"; exit 1; }
grep -E '0 failed, 0 error\(s\) of [1-9][0-9]* tests' "$log"
if [ "${GITHUB_ACTIONS:-}" = true ]; then
    python -m pip install playwright
    export FINANCE_TEST_SECRET=$(openssl rand -hex 24)
    docker compose run -d --name moonlight-finance-browser -p 127.0.0.1:18071:8069 web odoo -d moonlight_finance_ci '--db-filter=^moonlight_finance_ci$' --no-database-list --max-cron-threads=0
    curl --retry 6 --retry-all-errors --fail -sSL http://127.0.0.1:18071/web/login >/dev/null
    python tests/finance_browser.py
fi
