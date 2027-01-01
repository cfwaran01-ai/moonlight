/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { dispatch } from "./ticket";

patch(ControlButtons.prototype, {
    async kitchenPrint() {
        const pos = this.pos;
        const order = pos.getOrder();
        if (pos.mlPrinting || !order) return;
        pos.mlPrinting = true;
        try {
            if (pos.data.network.offline) throw new Error("Connect before printing.");
            // A register opened before installation can have stale local fields.
            // Check the current register before changing preparation state.
            const [cfg] = await pos.data.orm.read("pos.config", [pos.config.id], ["ml_paper"]);
            if (!cfg?.ml_paper) {
                throw new Error("Select Kitchen Print paper in the register settings before printing.");
            }
            await pos.sendOrderInPreparationUpdateLastChange(order, {});
            if (!Number.isInteger(order.id)) throw new Error("Synchronize the order first.");
            const call = (method, args) => pos.data.call("moonlight.print.batch", method, args);
            const job = await call("claim", [order.id, pos.session.id, order.last_order_preparation_change.lines, pos.mlPrintRetryOrderId === order.id]);
            await dispatch(job, (...args) => call("finish", args));
            if (pos.mlPrintRetryOrderId === order.id) pos.mlPrintRetryOrderId = false;
        } catch (e) {
            if (e.retryable) pos.mlPrintRetryOrderId = order.id;
            window.alert(e.data?.message || e.message || "Check Kitchen Print History before retrying.");
        } finally {
            pos.mlPrinting = false;
        }
    },
});


