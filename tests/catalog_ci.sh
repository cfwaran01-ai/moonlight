#!/bin/sh
set -eu
dir=$(mktemp -d)
printf 'key,name,parent\nb,Child,a\na,Root,\n' > "$dir/categories.csv"
printf 'key,name,price,categories,description,photo\n01,Demo Tea,1.25,b,Hot,x.png\n02,Demo Tea,0,,,\n' > "$dir/products.csv"
python -c 'from PIL import Image; import sys; Image.new("RGB", (16,16)).save(sys.argv[1])' "$dir/x.png"
python tools/catalog.py "$dir" "$dir/catalog"
if [ "${1:-}" = "--fixture-only" ]; then exit 0; fi
chmod 755 "$dir/catalog"
docker compose run --rm -T -v "$dir/catalog:/tmp/catalog:ro" web odoo shell -d moonlight_dev --no-http < tests/catalog_odoo.py
