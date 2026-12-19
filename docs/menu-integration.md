# Digital menu catalog

Use a disposable USD company. Install moonlight_menu after moonlight_base on Odoo 19 Community. Keep the default development server private. In a dedicated integration environment allow one cron thread (the repository Compose server disables cron), inject ML_MENU_ORIGIN as a trusted HTTPS Worker origin without a trailing slash and ML_MENU_TOKEN as a random, environment-specific secret of at least 32 characters. Supply the same token to the staging Worker through Wrangler secret management. Never point a copy of the production database at a production Worker.

Open Point of Sale → Digital Menu Integration as a system administrator. Choose the company, select any excluded roots and enable sync. Sync Now schedules the next job. Refresh history to see acknowledgement or refusal. Every five minutes a full snapshot repairs missed changes. Product and category changes schedule an earlier run. Publication uses the history row ID as a strictly increasing revision. Pair one database with one Worker database. After an ERP restore, reconcile sequence numbers before resuming.

The Worker accepts PUT /api/integration/catalog with server-only Bearer authentication and JSON containing revision, categories (id, name, parent, sequence) and items (variant id, name, price, categories). A matching revision acknowledgement is required. Never publish images or customer data here. A product must be active, sellable, available in POS and in at least one included category. Prices use USD variant list prices, without customer-specific tax, fiscal position, inventory or pricelist rules. Confirm the register matches these assumptions before any launch.

Back up the database and filestore together outside Git and export the staging D1 database before changes. Disable publication before restoring. Preserve presentation mappings. Roll back the Worker to its prior build and retain all new records. Do not uninstall modules from a populated system to roll back.

## Online orders

Install moonlight_online and select one restaurant register in Digital Menu Integration. Enable employees and use individual PINs. Only basic and advanced employees should handle orders. Restrict access to this register to trusted restaurant operators. Use the POS header Online Orders control. The browser polls every five seconds while visible. Sound requires a browser interaction and playback permission. The server also retries every minute through its scheduled action.

Odoo sends POST /api/integration/orders with a decisions array through the same HTTPS and Bearer channel. The Worker acknowledges terminal states and returns pending orders. Only committed decisions travel upstream on a subsequent transaction. An interrupted exchange leaves an order Pending. Verify the POS record before retrying. Use Online Order Queue to check acknowledged status.

For Dine-in choose a free table, provide your PIN and accept. The server checks current products and prices. If the request no longer matches, reject and request a new order after confirming with the customer. A draft remains occupied even after kitchen service until normal POS settlement. Grouped tables are unavailable. Unsynchronized offline activity on another terminal cannot be observed by the server. Reconnect registers before assigning tables.

The kitchen board reads last_order_preparation_change on the POS order. A waiter can continue using existing section print controls. No physical printer is triggered from the Worker. Test the register's kitchen routing, open orders, tax configuration and devices before enabling customer traffic.

## Manual Sahal and recovery

Select the existing, non-split Sahal bank payment method belonging to this company and register. Select named Sahal verifiers from the authorized POS staff. No credentials for mobile money are needed. After checking the actual merchant receipt, choose the method, enter the exact amount, optionally enter the transaction reference, tick verification and accept with the employee PIN. Capture a reference whenever possible. Without a reference the system cannot tell whether a human reused the same real-world receipt for two different orders.

A successful verification records employee, time, amount, order and native payment. A failed verification rolls back the sale. A duplicate supplied reference is rejected. Settle the register through normal POS closure. Reconcile the trial payment with the test journal before launch. No automated payment confirmation or Golis API is used.

If disconnected, keep the Worker running and do not resubmit payments. Review last exchange and error in settings. Check pending records in the queue and restore connectivity to the same D1 database. An Odoo retry reads current prices again at acceptance. The Worker removes names and phones from terminal orders after one day during exchanges. Odoo removes them after acknowledgement and one day. Preserve financial records separately.

## Release checklist

- Verify GitHub CI, backup restoration and the paired revisions on a private staging copy.
- Confirm photos, price/tax policy, inventory behaviour, employee access, verified location and merchant display on the target register.
- Exercise two real waiter devices, audio, printers, network loss and recovery. Reconcile a test close and review any paid order rejected before preparation.
- Obtain owner approval before changing production. Keep the original release available and preserve pending records through any rollback.
