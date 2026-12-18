#!/bin/sh
set -eu
node tests/kitchen_client.mjs
if [ "${GITHUB_ACTIONS:-}" = true ]; then
    google-chrome --headless --no-sandbox --allow-file-access-from-files --dump-dom "file://$PWD/tests/kitchen_browser.html" | grep -q '<body>KITCHEN_BROWSER_PASS'
fi
docker compose run --rm -T web odoo -d moonlight_print_ci -i moonlight_kitchen --without-demo=all --test-enable --test-tags /moonlight_kitchen --stop-after-init
