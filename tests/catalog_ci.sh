#!/bin/sh
set -eu
node tests/online_client.mjs
python tests/floor_scope_unit.py
node tests/backend_menu_client.mjs
dir=$(mktemp -d)
printf 'key,name,parent\nb,Child,a\na,Root,\n' > "$dir/categories.csv"
printf 'key,name,price,categories,description,photo\n01,Demo Tea,1.25,b,Hot,x.png\n02,Demo Tea,0,,,\n' > "$dir/products.csv"
python -c 'from PIL import Image; import sys; Image.new("RGB", (16,16)).save(sys.argv[1])' "$dir/x.png"
python tools/catalog.py "$dir" "$dir/catalog"
if [ "${1:-}" = "--fixture-only" ]; then exit 0; fi
chmod 755 "$dir/catalog"
docker compose run --rm -T -v "$dir/catalog:/tmp/catalog:ro" web odoo shell -d moonlight_dev --no-http < tests/catalog_odoo.py

docker compose run --rm -T web odoo -d moonlight_dev -i moonlight_menu,moonlight_online --without-demo=all --test-enable --test-tags /moonlight_menu,/moonlight_online --stop-after-init
docker compose exec -T db psql -U odoo -d moonlight_dev -Atc "SELECT state FROM ir_module_module WHERE name='moonlight_menu'" | grep -qx installed
if [ "${GITHUB_ACTIONS:-}" = true ]; then
    python -m pip install playwright
    export ML_CI_PASSWORD=$(openssl rand -hex 24)
    export ML_CI_CODE=$(python -c 'import secrets; print(100000+secrets.randbelow(900000))')
    docker compose run -d --name ml-online-browser -p 127.0.0.1:18075:8069 web odoo -d moonlight_dev '--db-filter=^moonlight_dev$' --no-database-list --max-cron-threads=0
    curl --retry 6 --retry-all-errors --fail -sSL http://127.0.0.1:18075/web/login >/dev/null
    python tests/online_browser.py
fi
