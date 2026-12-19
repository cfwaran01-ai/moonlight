#!/bin/sh
set -eu
log=$(mktemp)
trap 'rm -f "$log"' EXIT
docker compose run --rm -T web odoo -d moonlight_finance_ci -i moonlight_accounting --without-demo=all --test-enable --test-tags /moonlight_accounting --stop-after-init >"$log" 2>&1 || { tail -180 "$log"; exit 1; }
grep -E '0 failed, 0 error\(s\) of [1-9][0-9]* tests' "$log"
