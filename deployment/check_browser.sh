set -eu
export PATH="/usr/lib/postgresql/16/bin:$PATH"
work=$(mktemp -d)
trap 'pg_ctl -D "$work/db" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$work"' EXIT
initdb -D "$work/db" --auth-local=trust --auth-host=reject --no-locale -E UTF8 >/dev/null
pg_ctl -D "$work/db" -o "-F -k $work -c jit=off -c listen_addresses=''" -w start >/dev/null
export ML_CI_PASSWORD=$(python3 -c 'import secrets;print(secrets.token_urlsafe())') ML_CI_CODE=538201
export ML_WORK="$work"
odoo --db_host="$work" --db_user=odoo -d moonlight_dev --data-dir="$work/data" --addons-path=/mnt/extra-addons --max-cron-threads=0 --no-http -i moonlight_workspace,moonlight_credit,moonlight_accounting --without-demo=all --stop-after-init >"$work/init" 2>&1 || { tail -30 "$work/init"; exit 1; }
odoo --db_host="$work" --db_user=odoo -d moonlight_dev --data-dir="$work/data" --addons-path=/mnt/extra-addons --max-cron-threads=0 --http-interface=127.0.0.1 --http-port=18075 >"$work/web" 2>&1 &
server=$!
python3 /tmp/browser.py || { tail -35 "$work/web"; exit 1; }
kill "$server"
