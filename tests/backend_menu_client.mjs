// Execute the production patch with mocked Odoo components and an isolated browser.
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const source = fs.readFileSync("addons/moonlight_online/static/src/access.js", "utf8")
    .replace(/^import .*;$/gm, "");

async function fixture({ backend = true, offline = false, pending = [], unsynced = [],
    reauthenticate = false, deny = false, scoped = true, cashier = 2, syncError = false } = {}) {
    class PosData { async setup() {} get databaseName() { return "test"; } }
    class PosStore {
        getCashier() { return { id: cashier }; }
        async closePos() { events.push("native-close"); }
        async syncAllOrders() {
            events.push("sync");
            if (syncError) throw Error("offline");
        }
        getPendingOrder() { return { orders: pending }; }
        async mlRelease() { events.push("release"); }
    }
    class Navbar { get showBackend() { return true; } }
    class LoginScreen {}
    class CashierName {}
    class FloorScreen {}
    const events = [];
    const storage = new Map([["moonlight:login:1", "test-token"], ["connected_cashier_1", "2"]]);
    const orm = { async call(model, method) {
        assert.equal(model, "pos.session");
        if (method === "ml_floor_status") return scoped ? { employee: 2, floors: [1], online: true, backend } : false;
        assert.equal(method, "ml_floor_exit_backend");
        events.push("exit");
        if (deny) throw Error("revoked");
        return { reauthenticate };
    } };
    const context = {
        odoo: { pos_config_id: 1, pos_session_id: 1 },
        sessionStorage: {
            getItem: k => storage.get(k),
            setItem: (k,v) => storage.set(k,v),
            removeItem: k => storage.delete(k),
        },
        rpcBus: { addEventListener() {} },
        PosData, PosStore, Navbar, LoginScreen, CashierName, FloorScreen,
        patch(target, extension) {
            Object.setPrototypeOf(extension, Object.create(
                Object.getPrototypeOf(target), Object.getOwnPropertyDescriptors(target)));
            Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
        },
        window: {
            alert: message => events.push("warning:" + message),
            location: { replace: url => events.push("navigate:" + url) },
        },
    };
    vm.runInNewContext(source, context);
    const data = new PosData();
    await data.setup({}, { orm });
    const pos = new PosStore();
    pos.session = { id: 1, state: "opened" };
    pos.data = { orm, network: { offline, unsyncData: unsynced } };
    const nav = new Navbar();
    nav.pos = pos;
    return { pos, nav, events, storage };
}

{
    const f = await fixture();
    assert.equal(f.nav.showBackend, true);
    await f.pos.mlOpenBackend();
    assert.deepEqual(f.events, ["sync", "release", "exit", "navigate:/odoo"]);
    assert.equal(f.pos.session.state, "opened");
    assert.equal(f.storage.size, 0);
}
{
    const f = await fixture({ reauthenticate: true });
    await f.pos.mlOpenBackend();
    assert.deepEqual(f.events, ["sync", "release", "exit",
        "navigate:/web/session/logout?redirect=%2Fweb%2Flogin%3Fredirect%3D%2Fodoo"]);
}
for (const options of [{ backend: false }, { cashier: 3 }]) {
    const f = await fixture(options);
    assert.equal(f.nav.showBackend, false);
    await f.pos.mlOpenBackend();
    assert.deepEqual(f.events, []);
}
for (const options of [{ offline: true }, { pending: [42] }, { unsynced: [42] }, { syncError: true }]) {
    const f = await fixture(options);
    await f.pos.mlOpenBackend();
    assert.equal(f.events.some(event => event.startsWith("warning:")), true);
    assert.equal(f.events.includes("exit"), false);
    assert.equal(f.storage.size, 2);
}
{
    const f = await fixture({ deny: true });
    await f.pos.mlOpenBackend();
    assert.equal(f.events.includes("exit"), true);
    assert.equal(f.events.some(event => event.startsWith("navigate:")), false);
    assert.equal(f.storage.size, 2);
}
{
    const f = await fixture({ scoped: false });
    assert.equal(f.nav.showBackend, true);
    await f.pos.mlOpenBackend();
    assert.deepEqual(f.events, ["native-close"]);
}
console.log("PASS: 10 Backend menu cases (administrator, reauthentication, waiter, stale cashier, offline, pending/unsynced/sync error, denied, native POS).");
