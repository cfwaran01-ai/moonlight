#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
if [[ ! -e .env ]]; then
    password=$(openssl rand -hex 32)
    (set -C; printf 'DB_PASSWORD=%s\n' "$password" > .env)
    unset password
fi
for attempt in {1..60}; do
    if docker info >/dev/null 2>&1; then break; fi
    sleep 2
done
docker compose up -d --wait db
state=$(docker compose exec -T db psql -U odoo -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='moonlight_dev'")
if [[ -z "$state" ]]; then
    sh tests/install.sh
fi
docker compose exec -T db psql -U odoo -d moonlight_dev -Atc "SELECT state FROM ir_module_module WHERE name='moonlight_base'" | grep -qx installed
docker compose up -d web
for attempt in {1..90}; do
    if curl -fsS --max-time 5 http://127.0.0.1:8069/web/login 2>/dev/null | grep 'name="login"' >/dev/null; then
        echo 'Moonlight login ready. Open private port 8069 in Ports.'
        exit 0
    fi
    sleep 2
done
echo 'Login check failed. Check docker compose logs web.' >&2
exit 1
