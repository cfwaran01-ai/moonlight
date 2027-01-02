#!/bin/sh
set -eu
python tests/test_ticket_number.py
node tests/order_number_client.mjs
node tests/kitchen_client.mjs
node tests/kitchen_print_client.mjs
node tests/print_dispatch_client.mjs
if [ "${GITHUB_ACTIONS:-}" = true ]; then
    google-chrome --headless --no-sandbox --allow-file-access-from-files --dump-dom "file://$PWD/tests/kitchen_browser.html" | grep -q '<body>KITCHEN_BROWSER_PASS'
fi
rc=0
docker compose run --rm -T web odoo -d moonlight_print_ci -i moonlight_kitchen --without-demo=all --test-enable --test-tags /moonlight_kitchen --stop-after-init || rc=$?
if [ "${GITHUB_ACTIONS:-}" = true ]; then
    python -m pip install playwright
    export PRINT_TEST_SECRET=$(openssl rand -hex 24)
    docker compose run -d --name moonlight-print-browser -p 127.0.0.1:18070:8069 web odoo -d moonlight_print_ci '--db-filter=^moonlight_print_ci$' --no-database-list --max-cron-threads=0
    curl --retry 6 --retry-all-errors --fail -sSL http://127.0.0.1:18070/web/login >/dev/null
    python tests/print_browser.py || { docker logs moonlight-print-browser 2>&1 | grep -E "ERROR|ValueError|Traceback|WARNING.*assets" | tail -20; exit 1; }
fi
exit "$rc"

