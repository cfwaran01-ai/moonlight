#!/bin/sh
# Execute only on a disposable CI database, never on staging or production.
set -eu
node tests/credit_client.mjs
log=$(mktemp)
trap 'rm -f "$log"' EXIT
docker compose run --rm -T web odoo -d moonlight_credit_ci -i moonlight_base,moonlight_credit,moonlight_pos_saver --without-demo=all --test-enable --test-tags /moonlight_credit --stop-after-init >"$log" 2>&1 || { cat "$log"; exit 1; }
cat "$log"
grep -E '0 failed, 0 error\(s\) of [1-9][0-9]* tests' "$log"
docker compose exec -T db psql -U odoo -d moonlight_credit_ci -Atc "SELECT count(*) FROM ir_module_module WHERE name IN ('moonlight_credit','moonlight_pos_saver') AND state='installed'" | grep -qx 2
