import { Component, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import OrderPaymentValidation from "@point_of_sale/app/utils/order_payment_validation";
import { makeAwaitable } from "@point_of_sale/app/utils/make_awaitable_dialog";

class CreditApprovalDialog extends Component {
    static template = "moonlight_credit.CreditApprovalDialog";
    static components = { Dialog };
    static props = ["customer", "amount", "summary", "close", "getPayload"];

    setup() {
        this.state = useState({ pin: "" });
    }

    confirm() {
        if (!/^[0-9]{6,12}$/.test(this.state.pin)) {
            return;
        }
        const pin = this.state.pin;
        this.state.pin = "";
        this.props.getPayload(pin);
        this.props.close();
    }
}

function creditRequested(validation) {
    return validation.pos.config.moonlight_credit_enabled &&
        validation.paymentLines.some((p) => p.payment_method_id.type === "pay_later");
}

function alert(pos, body) {
    pos.dialog.add(AlertDialog, { title: _t("Customer Credit / Invoice"), body });
}

patch(OrderPaymentValidation.prototype, {
    async shouldHideValidationBehindFeedbackScreen() {
        if (!creditRequested(this)) {
            return super.shouldHideValidationBehindFeedbackScreen(...arguments);
        }
        const pos = this.pos;
        const order = this.order;
        if (pos.data.network.offline) {
            alert(pos, _t("Credit sales require an online administrator approval. Reconnect and retry."));
            return false;
        }
        if (!order.partner_id || order.priceIncl <= 0 || this.paymentLines.length !== 1 ||
            !pos.currency.isZero(this.paymentLines[0].amount - order.priceIncl)) {
            alert(pos, _t("Select a customer and use one Customer Credit payment for the full order. Collect partial payments later on the invoice."));
            return false;
        }
        if (pos.syncingOrders.has(order.uuid)) {
            alert(pos, _t("This order is synchronizing. Please retry in a moment."));
            return false;
        }
        pos.syncingOrders.add(order.uuid);
        let confirmed = false;
        let blocked = false;
        let pin;
        try {
            const orm = pos.env.services.orm;
            const summary = await orm.call("pos.order", "moonlight_credit_summary", [
                order.session_id.id, order.partner_id.id,
            ]);
            pin = await makeAwaitable(pos.dialog, CreditApprovalDialog, {
                customer: order.partner_id.name,
                amount: pos.env.utils.formatCurrency(order.priceIncl),
                summary,
            });
            if (!pin) {
                return false;
            }
            pos.env.services.ui.block();
            blocked = true;
            if (!(await pos.preSyncAllOrders([order]))) {
                alert(pos, _t("Could not prepare this order. Please retry."));
                return false;
            }
            const serialized = order.serializeForORM({ keepCommands: true });
            serialized.to_invoice = true;
            // Never mark a local order as paid or queue a PIN while offline.
            const response = await orm.call("pos.order", "moonlight_credit_checkout", [
                serialized, pin,
            ], { context: pos.getSyncAllOrdersContext([order], {}) });
            pin = undefined;
            if (response.error) {
                alert(pos, response.error);
                return false;
            }
            const serverOrder = response.data?.["pos.order"]?.find((o) => o.uuid === order.uuid);
            if (!serverOrder || !["done", "invoiced", "paid"].includes(serverOrder.state) || !serverOrder.account_move) {
                alert(pos, _t("An invoice was not confirmed. Reconnect and retry this same order."));
                return false;
            }
            confirmed = true;
            order.serializeForORM();
            const missing = await pos.data.missingRecursive(response.data);
            const connected = pos.models.loadConnectedData(missing);
            pos.device.removeUsedNumbers(connected["pos.order"]);
            await pos.postSyncAllOrders(connected["pos.order"]);
            pos.removePendingOrder(order);
            await this.afterOrderValidation(true);
            pos.navigate("ReceiptScreen", { orderUuid: order.uuid });
            return true;
        } catch {
            // Lost response may be a committed checkout. Retrying the same UUID
            // fetches its existing invoice; never create a replacement order.
            alert(pos, confirmed
                ? _t("The invoice was confirmed but the POS could not refresh. Reopen this order to recover the receipt.")
                : _t("Credit was not confirmed. Reconnect and retry this same order; do not create a replacement order."));
            return false;
        } finally {
            pin = undefined;
            pos.syncingOrders.delete(order.uuid);
            if (blocked) {
                pos.env.services.ui.unblock();
            }
        }
    },
});
