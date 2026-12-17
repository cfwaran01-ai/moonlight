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

Select Print on one ticket and choose the printer and paper in the browser. Disable page headers and footers. The print stylesheet targets a 72 mm printable width on 80 mm paper. There is no automatic printing, hardware connection or category split. Browser printing and live POS synchronization need a device test. The board needs a network connection.

## Verification
Run tests/staging_kitchen.py through Odoo shell only on the idle training database after provisioning. Do not use a production register. The test rolls back its sample order and session. The role script does not regenerate forgotten passwords. The initial access file is created in the web container under /tmp and must be copied privately with mode 0600. Keep it out of git.

For the existing development instance the original administrator's newly assigned POS PIN is in private_data/original-pos.txt. Existing test credentials are unchanged. Never share these files with staff. Provide each tester only their own access.
