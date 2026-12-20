#!/bin/sh
# Disposable, socket-only PostgreSQL for the Railway staging image build.
set -eu
export PATH="/usr/lib/postgresql/16/bin:$PATH"
work=$(mktemp -d)
trap 'pg_ctl -D "$work/db" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$work"' EXIT
initdb -D "$work/db" --auth-local=trust --auth-host=reject --no-locale -E UTF8 >/dev/null
pg_ctl -D "$work/db" -o "-F -k $work -c jit=off -c listen_addresses=''" -w start >/dev/null
odoo --db_host="$work" --db_user=odoo -d payment_test --data-dir="$work/data" \
    --addons-path=/mnt/extra-addons --max-cron-threads=0 --http-interface=127.0.0.1 \
    -i moonlight_online,moonlight_credit --without-demo=all --test-enable \
    --test-tags /moonlight_online --stop-after-init >"$work/result" 2>&1 || {
    tail -100 "$work/result"; exit 1;
}
grep 'Starting TestOnline.test_' "$work/result"
grep -E '0 failed, 0 error\(s\) of [1-9][0-9]* tests' "$work/result"
