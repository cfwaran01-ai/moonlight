# Restaurant layout import

Keep both UTF-8 CSVs outside git. Use stable private keys (ASCII letters, digits or underscore).

- floors.csv — `key,name`
- tables.csv — `key,name,floor,seats,shape,position_h,position_v,width,height`

Name is the positive table number. Floor is the parent floor key. Shapes are square or round. Use integer pixel geometry from an authorized export. Run `python -m tools.layout SOURCE NEW_OUTPUT` from the repository root. Only for an isolated preview, add `--provisional` to substitute a grid for completely missing geometry. Never mix grid and measured rows in an accepted layout.

Test floors first, then tables, mapping id to External ID and floor_id/id to Floor / External ID. Link the appropriate floors to the staging restaurant manually. Verify per-floor numbers, seats and placement before use. Background images, rotation and service assignments require separate verification.

## Kitchen preview
Use tools.kitchen.tickets with one order's line dictionaries (id, product, qty, note, categories) and a category-ID to station-name mapping. Reserve REVIEW for unmatched, conflicting or nonpositive lines. Validate station rules privately against the source before connecting tickets to native printers. No printer or display is connected yet.
