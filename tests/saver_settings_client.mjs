import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const source = readFileSync(new URL("../addons/moonlight_pos_saver/static/src/saver_policy.js", import.meta.url), "utf8");
const { saverDelay, saverMedia, mayShowSaver, DEFAULT_LOGO } =
    await import("data:text/javascript;base64," + Buffer.from(source).toString("base64"));
assert.equal(saverDelay({}), 60000);
assert.equal(saverDelay({ ml_saver_enabled: false }), null);
assert.equal(saverDelay({ ml_saver_enabled: true, ml_saver_seconds: 90 }), 90000);
assert.equal(saverDelay({ ml_saver_seconds: 0 }), 60000);
assert.equal(saverDelay({ ml_saver_seconds: 3601 }), 60000);
assert.equal(saverDelay({ ml_saver_seconds: 5 }), 5000);
assert.equal(saverMedia({}).src, DEFAULT_LOGO);
const config = { id: 4, ml_saver_mime: "video/mp4", ml_saver_revision: "a".repeat(64) };
assert.deepEqual(saverMedia(config), { src: "/moonlight/screensaver/media/4/" + "a".repeat(64), video: true, custom: true });
assert.equal(saverMedia(config, true).src, DEFAULT_LOGO);
assert.equal(saverMedia({ ...config, ml_saver_mime: "text/html" }).src, DEFAULT_LOGO);
assert.equal(saverMedia({ ...config, ml_saver_revision: "../bad" }).src, DEFAULT_LOGO);
assert.equal(mayShowSaver("ProductScreen", false), true);
assert.equal(mayShowSaver("FloorScreen", false), true);
assert.equal(mayShowSaver("LoginScreen", false), true);
assert.equal(mayShowSaver("PaymentScreen", false), false);
assert.equal(mayShowSaver("ReceiptScreen", false), false);
assert.equal(mayShowSaver("ProductScreen", true), false);
console.log("17 screensaver policy checks passed");

// Execute the actual Chrome and PosStore patches against minimal Odoo doubles.
const listeners = new Map();
const timers = new Map();
let nextTimer = 0;
let mounted, unmounted, modal = false;
const pos = {
    config: { ml_saver_enabled: true, ml_saver_seconds: 5 },
    router: { state: { current: "ProductScreen" } },
    order: { uuid: "unchanged" },
};
class Chrome { setup() { this.pos = pos; } }
class SaverScreen { setup() {} }
class PosStore {
    constructor() { this.router = pos.router; this.locks = 0; }
    get idleTimeout() { return [{ timeout: 300000 }, { timeout: 120000 }]; }
    resetCashier() { this.locks++; }
    navigate(route) { this.router.state.current = route; }
}
const stubs = {
    onMounted: (fn) => { mounted = fn; },
    onWillUnmount: (fn) => { unmounted = fn; },
    useState: (v) => v, usePos: () => pos, useTime: () => ({ hours: "12:00" }),
    Chrome, SaverScreen, PosStore,
    patch: (target, extension) => {
        const old = Object.create(Object.getPrototypeOf(target), Object.getOwnPropertyDescriptors(target));
        Object.setPrototypeOf(extension, old);
        Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
    },
    saverDelay, saverMedia, mayShowSaver,
    window: {
        addEventListener: (event, fn) => listeners.set(event, fn),
        removeEventListener: (event) => listeners.delete(event),
    },
    document: { querySelector: () => modal ? {} : null },
    setTimeout: (fn) => { const id = ++nextTimer; timers.set(id, fn); return id; },
    clearTimeout: (id) => timers.delete(id),
};
const clientSource = readFileSync(new URL("../addons/moonlight_pos_saver/static/src/saver.js", import.meta.url), "utf8").replace(/^import .*;$/gm, "");
new Function(...Object.keys(stubs), clientSource)(...Object.values(stubs));
const chrome = new Chrome();
chrome.setup();
mounted();
const tick = () => {
    const [id, fn] = timers.entries().next().value;
    timers.delete(id);
    fn();
};
tick();
assert.equal(chrome.mlSaverVisible, true);
chrome.mlWakeSaver();
assert.equal(chrome.mlSaverVisible, false);
assert.equal(pos.order.uuid, "unchanged");
assert.equal(pos.router.state.current, "ProductScreen");
pos.router.state.current = "PaymentScreen";
tick();
assert.equal(chrome.mlSaverVisible, false);
pos.router.state.current = "ProductScreen";
modal = true;
tick();
assert.equal(chrome.mlSaverVisible, false);
modal = false;
tick();
assert.equal(chrome.mlSaverVisible, true);
let stopped = false;
listeners.get("keydown")({ type: "keydown", preventDefault() {}, stopImmediatePropagation() { stopped = true; } });
assert.equal(stopped, true);
assert.equal(chrome.mlSaverVisible, false);
pos.config.ml_saver_enabled = false;
listeners.get("pointerdown")({ type: "pointerdown" });
assert.equal(timers.size, 0);
unmounted();
assert.equal(listeners.size, 0);
const store = new PosStore();
pos.router.state.current = "PaymentScreen";
store.idleTimeout[0].action();
assert.equal(store.locks, 0);
pos.router.state.current = "ProductScreen";
store.idleTimeout[0].action();
assert.equal(store.locks, 1);
assert.equal(pos.router.state.current, "LoginScreen");
console.log("14 actual client patch checks passed");
