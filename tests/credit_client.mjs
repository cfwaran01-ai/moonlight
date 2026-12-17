// Exercise the production patch with mocked OWL/network/POS dependencies.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../addons/moonlight_credit/static/src/credit.js", import.meta.url), "utf8")
    .replace(/^import .*;\s*$/gm, "");
class OrderPaymentValidation {
    async shouldHideValidationBehindFeedbackScreen() { return "native"; }
}
class Component {}
const pin = "not-a-real-approval-pin";
const sandbox = {
    Component, Dialog: class {}, AlertDialog: class {},
    useState: (state) => state, _t: (text) => text,
    OrderPaymentValidation,
    patch: (target, extension) => {
        // Preserve the native method for actual super resolution.
        Object.setPrototypeOf(extension, Object.create(null, Object.getOwnPropertyDescriptors(target)));
        Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
    },
    makeAwaitable: async () => pin,
};
vm.runInNewContext(source, sandbox);

function fixture({ offline = false, credit = true, missingCustomer = false, fail = false } = {}) {
    const alerts = [], calls = [], routes = [];
    const order = {
        uuid: "test-uuid", session_id: { id: 2 }, state: "draft", priceIncl: 12,
        partner_id: missingCustomer ? null : { id: 3, name: "Synthetic Customer" },
        serializeForORM: () => ({ uuid: "test-uuid", state: "draft" }),
    };
    const validation = new OrderPaymentValidation();
    let blocked = false;
    Object.assign(validation, {
        order, paymentLines: [{ amount: 12, payment_method_id: { type: credit ? "pay_later" : "cash" } }],
        afterOrderValidation: async () => { calls.push("receipt"); },
        pos: {
            config: { moonlight_credit_enabled: true }, currency: { isZero: (n) => n === 0 },
            data: { network: { offline }, missingRecursive: async (data) => data },
            models: { loadConnectedData: (data) => data },
            dialog: { add: (_comp, props) => alerts.push(props.body) },
            syncingOrders: new Set(), device: { removeUsedNumbers() {} },
            preSyncAllOrders: async () => [order], postSyncAllOrders: async () => {},
            removePendingOrder: () => calls.push("remove"),
            getSyncAllOrdersContext: () => ({}),
            navigate: (page) => routes.push(page),
            env: {
                utils: { formatCurrency: (n) => "$" + n },
                services: {
                    ui: { block: () => { blocked = true; }, unblock: () => { blocked = false; } },
                    orm: { call: async (_model, method, args) => {
                        calls.push(method);
                        if (method === "moonlight_credit_summary") return { balance: 0, invoices: [] };
                        assert.equal(order.state, "draft"); // not marked paid before online confirmation
                        assert.equal(args[0].to_invoice, true);
                        assert.equal(args[0].state, "draft");
                        assert.equal(args[1], pin);
                        if (fail) throw new Error("connection lost");
                        return { data: { "pos.order": [{ uuid: order.uuid, state: "done", account_move: 41 }] } };
                    }},
                },
            },
        },
    });
    return { validation, order, alerts, calls, routes, blocked: () => blocked };
}
let f = fixture({ credit: false, offline: true });
assert.equal(await f.validation.shouldHideValidationBehindFeedbackScreen(), "native");
f = fixture({ offline: true });
assert.equal(await f.validation.shouldHideValidationBehindFeedbackScreen(), false);
assert.equal(f.calls.length, 0);
assert.equal(f.order.state, "draft");
assert.equal(f.routes.length, 0);
f = fixture({ missingCustomer: true });
assert.equal(await f.validation.shouldHideValidationBehindFeedbackScreen(), false);
assert.equal(f.calls.length, 0);
f = fixture({ fail: true });
assert.equal(await f.validation.shouldHideValidationBehindFeedbackScreen(), false);
assert.equal(f.order.state, "draft");
assert.equal(f.routes.length, 0);
assert.equal(f.blocked(), false);
assert.equal(f.validation.pos.syncingOrders.size, 0);
f = fixture();
assert.equal(await f.validation.shouldHideValidationBehindFeedbackScreen(), true);
assert.deepEqual(f.routes, ["ReceiptScreen"]);
assert.deepEqual(f.calls, ["moonlight_credit_summary", "moonlight_credit_checkout", "remove", "receipt"]);
assert.equal(f.blocked(), false);
console.log("Moonlight POS credit client mock: 5 scenarios passed.");
