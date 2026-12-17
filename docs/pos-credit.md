# Customer Credit / Invoice and screensaver

The two optional addons extend Odoo 19 Community; neither replaces the POS.
Use a private development database only. Back up its database and filestore before installing. Do not enable credit with an active cashier session.

## Enable credit
1. Install `moonlight_credit` and `moonlight_pos_saver` in an isolated database.
2. As a system administrator, open Point of Sale > Configuration > Point of Sale; open the desired register's Configuration tab.
3. Click **Set my credit approval PIN** and choose a unique 6–12 digit PIN, different from all employee PINs. Existing employee login PINs are unchanged. The login PIN is not an approval credential. Never share an approval PIN with cashiers.
4. After closing the session normally, click **Enable Customer Credit / Invoice**. It adds a dedicated customer-account payment method, with no cash or bank journal. Verify existing methods and invoice journal.
5. Open a new session. Select/register a customer, select the credit method for the entire order, Validate, and ask the administrator to enter their approval PIN. The order must be online; five unsuccessful approvals lock credit on that register for five minutes.
6. The server posts a standard unpaid Odoo customer invoice. View the customer's net receivable balance and ten latest posted invoices/credit notes with reconciled payments in the approval dialog. Credit approval history is available from the register configuration.
7. In Accounting open the customer invoice and use the native Register Payment wizard, specifying the actual amount and cash/bank journal. Partial receipts reduce invoice residual; later receipts clear the balance. Do not create another POS sale or manually journal the original revenue. Match bank statements via native reconciliation as appropriate.

Existing customer-account (pay-later) methods on the enabled register also require administrator approval so they cannot bypass the new method. The initial sale cannot be split between credit and cash; mixed payments are rejected only for credit checkout. Use partial/full later payments on the invoice. Standard cash/bank, table split and transfer functionality is left to native POS. If a connection is interrupted, retry the **same** order UUID. Do not create a replacement sale. The server stores a unique order and invoice approval record; the order and invoice commit together. No approval PIN is included in order data or offline queues.

This is an administrator approval workflow, not a credit-limit or collections-policy engine. Accounting permissions for later payment registration remain the standard Odoo permissions. PINs are stored as salted PBKDF2 digests; use HTTPS and never enable RPC argument/body logging. Only trusted administrators should have system access. Shared terminals must use a non-administrator internal POS backend login (base User + POS User), then employee PIN switching. Never leave a privileged backend administrator web session on a shared terminal: Odoo backend permissions apply regardless of the employee selected in POS.

## Screensaver
The addon extends the native SaverScreen template and reuses the company's existing logo cached by POS. It assumes the current supplied dark logo on a white background; the monochrome filter renders white artwork against the dark coffee background. The clock/date, idle timeout and unlock mechanism remain native. An original 24 KB procedural smoke texture with layered CSS transform/opacity effects honor reduced-motion preferences. Confirm the actual logo, motion and unlock on mobile/tablet/desktop before release.

## Verification
`sh tests/credit_ci.sh` runs ORM tests on a new CI-only database; never run this script against a real database. The focused tests cover invalid PIN, attempted direct validation, approved unpaid invoice, unique retry, native partial/full payment, and cash checkout. Also verify the existing restaurant configuration through a browser on a private clone: photographs/categories/prices, table split and transfer, receipt printer, sessions, offline cash synchronization, offline credit refusal, and the idle/unlock flow.
