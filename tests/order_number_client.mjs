import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const file = new URL("../addons/moonlight_kitchen/static/src/order_number.js", import.meta.url);
const source = fs.readFileSync(file, "utf8").replace(/^import .*;$/gm, "");
class TicketScreen {
    _getSearchFields() {
        return {
            REFERENCE: { repr: order => order.getName(), modelFields: ["tracking_number", "floating_order_name"], displayName: "Reference" },
            RECEIPT_NUMBER: { repr: order => order.pos_reference, modelFields: ["pos_reference"], displayName: "Receipt Number" },
            INVOICE_NUMBER: { repr: order => order.invoiceName, modelFields: ["account_move.name"], displayName: "Invoice Number" },
        };
    }
}
function patch(target, extension) {
    Object.setPrototypeOf(extension, {...target, _getSearchFields: target._getSearchFields});
    Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
}
vm.runInNewContext(source, {TicketScreen, patch, _t: s => s});
const search = new TicketScreen()._getSearchFields();
const order = {ml_ticket_reference:"27.01.001", pos_reference:"276-4-000011", getName:()=>"T 51", invoiceName:"INV/123"};
assert.equal(search.REFERENCE.repr(order), "27.01.001 T 51");
assert.equal(search.RECEIPT_NUMBER.repr(order), "27.01.001 276-4-000011");
assert(search.REFERENCE.modelFields.includes("ml_ticket_reference"));
assert(search.RECEIPT_NUMBER.modelFields.includes("ml_ticket_reference"));
assert.equal(search.INVOICE_NUMBER.repr(order), "INV/123");
assert.equal(search.REFERENCE.repr({...order, ml_ticket_reference:false}), "T 51");
assert.equal(search.RECEIPT_NUMBER.repr({...order, ml_ticket_reference:false}), "276-4-000011");
console.log("SHARED_ORDER_NUMBER_SEARCH_PASS");
