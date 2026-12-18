import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import vm from 'node:vm';

const src = readFileSync("addons/moonlight_kitchen/static/src/print/control.js", "utf8");
const alerts = [], calls = [];
let printed = 0;
class ControlButtons {}
vm.runInNewContext(src.replace(/^import .*$/gm, ""), {
    patch: Object.assign, ControlButtons,
    window: {alert: message => alerts.push(message)},
    dispatch: async (job, finish) => {
        printed++;
        await finish(job.id, job.token, true);
    },
});
const order = {id: 42, last_order_preparation_change: {lines: {}}};
const pos = {
    session: {id: 5},
    getOrder: () => order,
    sendOrderInPreparationUpdateLastChange: async () => { calls.push('send'); },
    data: {network: {offline: false}, call: async (model, method, args) => {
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
pos.data.network.offline = true;
await waiter.kitchenPrint();
assert.equal(printed, 1);
assert.match(alerts.pop(), /Connect/);
pos.data.network.offline = false;
pos.data.call = async () => { throw Error('RPC failed'); };
await waiter.kitchenPrint();
assert.equal(pos.mlPrinting, false);
assert.equal(printed, 1);
assert.equal(alerts.pop(), 'RPC failed');
console.log('Double click, offline and failed RPC checks passed');
