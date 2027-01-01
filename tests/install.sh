#!/bin/sh
set -eu
sh tests/finance_ci.sh
if [ "${GITHUB_ACTIONS:-}" = true ]; then python -m pip install pillow; fi
python tests/test_saver_settings.py
node tests/saver_settings_client.mjs
log=$(mktemp)
trap 'rm -f "$log"' EXIT
docker compose run --rm -T web odoo -d moonlight_saver_ci -i moonlight_pos_saver --without-demo=all --test-enable --test-tags /moonlight_pos_saver --stop-after-init >"$log" 2>&1 || { tail -120 "$log"; exit 1; }
grep 'Starting TestScreensaverSettings.test_' "$log"
grep -E '0 failed, 0 error\(s\) of [1-9][0-9]* tests' "$log"
if [ "${GITHUB_ACTIONS:-}" = true ]; then python tests/saver_browser.py; fi
docker compose config --quiet
sh tests/print_ci.sh
docker compose run --rm web odoo -d moonlight_dev -i moonlight_base --without-demo=all --stop-after-init
docker compose exec -T db psql -U odoo -d moonlight_dev -Atc "SELECT state FROM ir_module_module WHERE name='moonlight_base'" | grep -qx installed

sh tests/credit_ci.sh

