# Private staging catalog

Use a private folder outside the checkout. Normalize authorized exports to UTF-8 CSV, with headers exactly as below. Install Pillow in a virtual environment. Keep the same private source-to-key mapping for every run. Keys allow ASCII letters, digits and underscores. Use one stable key per record even for identical names.

- categories.csv — `key,name,parent` with an optional parent category key.
- products.csv — `key,name,price,categories,description,photo`. Use nonnegative decimal prices with up to two fractional digits. Separate category keys with |. Leave optional fields blank. Place JPEG or PNG files alongside these inputs using simple filenames such as p_01.jpg. Limit each to 8 MB and 16 megapixels.

Run `python tools/catalog.py /private/source /private/new-output` with an existing parent and a new destination. Keep generated files private. They include base64 photos and verbatim source text. Avoid opening these files in spreadsheets.

For a fresh staging database only, test the pos.category file before product.template using Odoo import. Map id to External ID, relation suffix /id to related External ID, and image_1920 to Image. Verify currency, taxes, units and defaults first. Blank fields may clear existing values on reimport. Compare IDs, hierarchy, prices, category sets and images with source after import. This converter targets simple products only. Hold variants, special tax rules and custom fields for separate mapping.

The CI fixture checks two passes through Odoo's ORM on disposable data and rolls back. It does not exercise browser upload limits.
