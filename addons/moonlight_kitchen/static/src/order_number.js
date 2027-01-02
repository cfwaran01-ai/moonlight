/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { TicketScreen } from "@point_of_sale/app/screens/ticket_screen/ticket_screen";
import { _t } from "@web/core/l10n/translation";

patch(TicketScreen.prototype, {
    _getSearchFields() {
        const fields = super._getSearchFields(...arguments);
        for (const key of ["REFERENCE", "RECEIPT_NUMBER"]) {
            const field = fields[key];
            if (!field) continue;
            const original = field.repr;
            fields[key] = {
                ...field,
                repr: (order) => [order.ml_ticket_reference, original(order)].filter(Boolean).join(" "),
                modelFields: [...new Set([...field.modelFields, "ml_ticket_reference"])],
                ...(key === "RECEIPT_NUMBER" ? { displayName: _t("Order / receipt number") } : {}),
            };
        }
        return fields;
    },
});
