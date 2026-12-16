# Private restaurant migration

The importer targets a fresh moonlight_dev database with moonlight_base installed and USD configured. It expects the selected Odoo 19 export layout only. Use database IDs and leave import-compatible export off to avoid creating external IDs in the source. Never commit the archive, exports, logs or backups.

## Input order
Each CSV starts with database ID. Use raw field values in this order, retaining blank continuation rows.

- categories.csv — name, sequence, color, image_512, parent_id/.id
- products.csv — name, list_price, description_sale, default_code, uom_name, type, product_variant_count, pos_sequence, image_1920, pos_categ_ids/.id
- extra.csv — available_in_pos, self_order_available, self_order_visible, is_storable, barcode, categ_id, taxes_id, supplier_taxes_id
- floors.csv — name, sequence, background_color, background_image, floor_background_image, then table_ids subfields .id, table_number, seats, shape, position_h, position_v, width, height, color, active
- methods.csv — name, is_cash_count, journal_id
- payments.csv — configuration ID followed by payment_method_ids subfields .id, name, is_cash_count, journal_id
- config.csv — name, currency_id, module_pos_restaurant, iface_splitbill, show_product_images, manual_discount, module_pos_discount, self_ordering_mode, self_ordering_service_mode, floor_ids/.id
- kitchen.csv — configuration ID then print group ID, name and category database ID

## Operation
Use a private directory and umask 077. Run python tools/source_bundle.py SOURCE OUTPUT.zip with Pillow installed. Check SHA-256 after transfer. Back up the database and filestore before applying. Copy the zip to /tmp/moonlight-staging.zip in the web container, readable only by odoo. Run from the repository root with the original archive digest in BUNDLE_HASH.

```sh
docker compose exec -T -e BUNDLE_HASH="${BUNDLE_HASH:?}" web /entrypoint.sh odoo shell -d moonlight_dev --no-http < tools/stage_import.py
```

Require DRY RUN PASSED before adding -e APPLY_STAGING=yes before web. Require STAGING COMMITTED, then repeat without the apply flag and check STAGING VERIFIED. An existing imported configuration triggers verification only. Do not use this script to update an existing POS or to import a different business. The QR table mode and early receipts reflect this site's audit. Images are checked for presence after Odoo processing, not byte identity. New journal definitions are for testing only. No bank credentials, staff, stock balances, accounting history or transactions are copied. Codespace backups share its deletion lifecycle.
