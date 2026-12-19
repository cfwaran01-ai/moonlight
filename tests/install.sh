#!/bin/sh
set -eu
sh tests/finance_ci.sh
if [ "${GITHUB_ACTIONS:-}" = true ]; then python tests/saver_browser.py; fi
docker compose config --quiet
sh tests/print_ci.sh
docker compose run --rm web odoo -d moonlight_dev -i moonlight_base --without-demo=all --stop-after-init
docker compose exec -T db psql -U odoo -d moonlight_dev -Atc "SELECT state FROM ir_module_module WHERE name='moonlight_base'" | grep -qx installed

sh tests/credit_ci.sh

