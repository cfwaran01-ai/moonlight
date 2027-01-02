# Training access and kitchen tickets

Use only the private development Codespace. Open private_data/test-access.txt from Explorer for the unique test logins and POS PINs. Do not share that file, screenshots of it or terminal output containing it. Keep port 8069 private. Delete or rotate test access before any real deployment.

| Role | Training access |
| --- | --- |
| Administrator | Settings, POS management, accounting, stock, purchasing and HR |
| Manager | POS manager, kitchen and advanced POS PIN |
| Cashier | POS user and basic POS PIN |
| Waiter | Minimal POS employee PIN inside an opened register. No backend login |
| Kitchen | Kitchen app with a restricted view of sent orders |
| Accountant | Odoo accounting user, no kitchen board |

For a waiter, open the register with an authorized user and switch employees. Test the PIN in the POS. Employee tiers are separate from backend user permissions.

## Run service
Open Kitchen from the Odoo app menu in a second signed-in browser profile. Use the kitchen test account. Send an order from Restaurant POS. The board reads sent preparation data for the active company every five seconds. It includes orders from the last 24 hours. Draft changes that were never sent are excluded. Cancelled orders drop off the board. Preparation, ready and served are kitchen-only stages. They do not settle sales or notify a waiter. Served tickets disappear. A new revision brings back the entire ticket with an update warning. Check what has already been made.

Registers without Kitchen Print keep the original single-card board printing. When a paper width is configured, the POS handles printing and the board only manages preparation and service.

## Verification
Run tests/staging_kitchen.py through Odoo shell only on the idle training database after provisioning. Do not use a production register. The test rolls back its sample order and session. The role script does not regenerate forgotten passwords. The initial access file is created in the web container under /tmp and must be copied privately with mode 0600. Keep it out of git.

For the existing development instance the original administrator's newly assigned POS PIN is in private_data/original-pos.txt. Existing test credentials are unchanged. Never share these files with staff. Provide each tester only their own access.

## Section tickets on one browser printer

Use an isolated database and matching filestore. With all test registers closed, upgrade moonlight_kitchen to 19.0.1.3.0 using Odoo's module upgrade, restart and refresh the POS assets. Leave the paper field unset until the register is ready. Native preparation printers and this feature are mutually exclusive on one register.

1. In the POS configuration choose Kitchen Print paper (80 mm or 58 mm). Set Kitchen to Dinner and Breakfast, and Barista to Cold Drinks and Hot Drinks. Assign Moonlight categories searches exact names ignoring case. If a name is missing or duplicated, select the correct categories manually. Assign all relevant direct product categories. Items matching zero or both stations block the batch and identify products to review.
2. Use a POS user account for the shared register. Waiters and cashiers use the existing employee selector. Reserve the administrator backend for a separate private session. Do not share a Settings administrator login on the floor.
3. Choose the table, enter products and notes, then select Kitchen Print while online. Odoo sends the preparation snapshot and the server compares line UUIDs against the last submitted or confirmed quantities. New notes alone update the board. They do not trigger another preparation ticket. Use the normal Order flow for changes without printing.
4. Select one thermal printer in the browser. Match roll size, disable headers and footers, set margins to none, and test page cuts in the driver. A mixed batch opens two independent browser dialogs, Kitchen first and Barista second. The next dialog opens after the previous closes; if Safari does not emit afterprint, the visible Print Barista Ticket button continues without resending the first section. The ticket is rendered in the top-level document, not a hidden iframe. Browser printing cannot select the device silently, guarantee cutting or detect physical delivery.
5. The browser print request is automatically recorded as **Browser request sent**. No routine confirmation appears. An explicit unchanged Kitchen Print click creates a bold (COPY) ticket without changing preparation quantities; waiters can use this for missing paper. Updated stations show retained quantities crossed out and additions in bold. Table and order numbers share one line, with waiter centered below. A station with no additions is not sent as an update. Each station acknowledgement is recorded separately. When a failure is detected before printing starts, select **Retry Print**. A browser cannot detect physical paper delivery or cancellation of the system print dialog. If output is missing after a submitted request, ask an administrator to reprint from Kitchen Print History after checking the paper. If submission is uncertain (a thrown print call, closed tab, or lost acknowledgement), a new print is blocked until an administrator resolves the ticket; the client retries only the same acknowledgement, never the print.
6. For a sent reduction or a cancelled order, choose a submitted or confirmed original batch in Kitchen Print History. Review the current changes and approve the cancellation ticket. The operation records the administrator and prints CANCEL lines. It does not cancel the Odoo sale, change permissions on native POS cancellation or issue a refund. Retry failed cancellations from the original confirmed batch. Reprint reproduces a submitted or confirmed batch with (COPY) and never changes original quantities.
7. Check table transfers, splits and simultaneous terminals before rollout. Tracking follows the Odoo order and line UUID. A new order or recreated line is a distinct identity. Keep the draft open until the print request is recorded. The manual preset selection button is hidden without modifying configured presets or order classification. Use native order history to investigate a deleted or inaccessible order.

Run python -m unittest discover -s tests and node tests/kitchen_client.mjs locally. The GitHub Actions install job also runs tests/print_ci.sh with disposable PostgreSQL, Odoo and headless Chrome. Browser tests capture the document at the print boundary. Test with the actual printer before service.



### Shared order number

Every server-saved POS order receives a unique company/month reference
in the format `YY.MM.NNN`, e.g. `27.01.001`. The business month is
Africa/Mogadishu, and the sequence expands beyond 999 without truncation.
POS Orders (desktop/mobile), order search, kitchen board, kitchen/barista
tickets, customer receipts, backend orders and linked invoice forms use
the same reference. Odoo's native identifiers, original invoice/receipt
numbers, payment references and prior print payloads remain unchanged.
Receipts retain the separate native ticket identifier required by Odoo's
invoice-request portal; it is not the new order number.

On install or upgrade, existing POS orders with no compact number are
backfilled in date order within each company. Previously assigned numbers
remain fixed. Backfill does not rewrite archived source records. New
numbers are allocated atomically on the server; offline orders display
Pending sync until saved, then use the assigned number. Refresh an old
register after upgrade. Deleted or empty saved orders can leave gaps;
numbers are never recycled. The digital menu's external tracking token
remains distinct from an accepted order's POS number.
