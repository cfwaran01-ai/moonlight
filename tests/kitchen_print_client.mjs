import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import vm from 'node:vm';

const src = readFileSync("addons/moonlight_kitchen/static/src/print/control.js", "utf8");
const alerts = [], calls = [];
let printed = 0, failPrint = false;
class ControlButtons {}
vm.runInNewContext(src.replace(/^import .*$/gm, ""), {
    patch: Object.assign, ControlButtons,
    window: {alert: message => alerts.push(message)},
    dispatch: async (job, finish) => {
        if (failPrint) {
            const e = new Error('Could not open browser printing. Select Retry Print.');
            e.retryable = true;
            throw e;
        }
        printed++;
        await finish(job.id, job.token, 'submitted');
    },
});
const order = {id: 42, last_order_preparation_change: {lines: {}}};
const pos = {
    config: {id: 4, module_pos_restaurant: true},
    session: {id: 5},
    getOrder: () => order,
    sendOrderInPreparationUpdateLastChange: async () => { calls.push('send'); },
    data: {orm: {read: async (model, ids, fields) => {
        assert.equal(model, 'pos.config');
        assert.equal(ids[0], 4);
        assert.equal(fields[0], 'ml_paper');
        return [{ml_paper: '80'}];
    }}, network: {offline: false}, call: async (model, method, args) => {
        calls.push(method);
        assert.equal(model, 'moonlight.print.batch');
        if (method === 'claim') {
            assert.equal(args[0], 42);
            assert.equal(args[1], 5);
            return {id: 10, token: 'test'};
        }
        assert.equal(args[0], 10);
        return true;
    }},
};
const waiter = Object.assign(new ControlButtons(), {pos});
const otherButton = Object.assign(new ControlButtons(), {pos});
await Promise.all([waiter.kitchenPrint(), otherButton.kitchenPrint()]);
assert.deepEqual(calls, ['send', 'claim', 'finish']);
assert.equal(printed, 1);
failPrint = true;
await waiter.kitchenPrint();
assert.equal(pos.mlPrintRetryOrderId, order.id);
assert.match(alerts.pop(), /Retry Print/);
failPrint = false;
await waiter.kitchenPrint();
assert.equal(pos.mlPrintRetryOrderId, false);
assert.equal(printed, 2);
pos.data.network.offline = true;
await waiter.kitchenPrint();
assert.equal(printed, 2);
assert.match(alerts.pop(), /Connect/);
pos.data.network.offline = false;
pos.data.call = async () => { throw Error('RPC failed'); };
await waiter.kitchenPrint();
assert.equal(pos.mlPrinting, false);
assert.equal(printed, 2);
assert.equal(alerts.pop(), 'RPC failed');
pos.data.orm.read = async () => [{ml_paper: false}];
calls.length = 0;
await waiter.kitchenPrint();
assert.match(alerts.pop(), /register settings/);
assert.deepEqual(calls, []);
assert.equal(pos.mlPrinting, false);
console.log('Double click, offline and failed RPC checks passed');

