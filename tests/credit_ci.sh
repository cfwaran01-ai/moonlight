#!/bin/sh
# Execute only on a disposable CI database, never on staging or production.
set -eu
docker compose run --rm -T web odoo -d moonlight_credit_ci -i moonlight_base,moonlight_credit,moonlight_pos_saver --without-demo=all --test-enable --test-tags /moonlight_credit --stop-after-init
docker compose exec -T db psql -U odoo -d moonlight_credit_ci -Atc "SELECT count(*) FROM ir_module_module WHERE name IN ('moonlight_credit','moonlight_pos_saver') AND state='installed'" | grep -qx 2
