import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import vm from "node:vm";
const src = readFileSync("addons/moonlight_workspace/static/src/launcher.js", "utf8")
    .replace(/^import .*;$/gm, "");
const browser = { location: new URL("https://example.test/odoo") };
let opened = false, focused = false, selected, defaultLoads = 0, activeView;
const allowed = [{ id: 1, name: "Sales", actionID: 6 },
    { id: 2, name: "Moonlight Accounting", actionID: 12 }];
const hiddenDiscuss = { id:3, name:"Discuss", actionID:22, xmlid:"mail.menu_root_discuss" };
const dialog = {
    get open() { return opened; },
    showModal() { opened = true; },
    close() { opened = false; },
};
const refs = {
    mlDialog: dialog,
    mlSearch: { focus() { focused = "search"; } },
    mlHeading: { focus() { focused = "heading"; } },
};
class NavBar { setup() {} }
class WebClient {
    setup() {}
    loadRouterState() { defaultLoads++; return "native"; }
}
function patch(base, value) {
    const old = Object.create(Object.getPrototypeOf(base), Object.getOwnPropertyDescriptors(base));
    Object.setPrototypeOf(value, old);
    Object.defineProperties(base, Object.getOwnPropertyDescriptors(value));
}
vm.runInNewContext(src, {
    NavBar, WebClient, browser, URLSearchParams, patch,
    useState: x => x,
    useRef: name => ({ el: refs[name] }),
    useBus: (bus, name, listener) => bus.addEventListener(name, listener.bind(activeView)),
});
function start(path, { scoped = false, attachNav = true } = {}) {
    browser.location = new URL(path, "https://example.test");
    opened = false; focused = false; selected = undefined;
    const bus = new EventTarget();
    // Simulate Odoo's EventBus.trigger.
    bus.trigger = (name, detail) => {
        const event = new Event(name);
        Object.defineProperty(event, "detail", { value: detail });
        return bus.dispatchEvent(event);
    };
    const web = new WebClient();
    web.env = { bus };
    web.setup();
    const view = new NavBar();
    view.env = { bus };
    view.isScopedApp = scoped;
    view.menuService = { getApps: () => [hiddenDiscuss, ...allowed], selectMenu: entry => selected = entry };
    if (attachNav) {
        activeView = view;
        view.setup();
    }
    return { web, view };
}
for (const path of ["/odoo", "/odoo/", "/web", "/odoo?debug=1&lang=en_US", "/"]) {
    const { web, view } = start(path);
    const before = defaultLoads;
    await web.loadRouterState();
    assert.ok(opened, "A normal backend entry must open Applications: " + path);
    assert.equal(defaultLoads, before, "Do not load another app behind the launcher");
    assert.equal(focused, "heading", "Do not autofocus the search keyboard at login");
    assert.equal(view.launcher.home, true);
    let prevented = false;
    view.handleMoonlightCancel({ preventDefault() { prevented = true; } });
    assert.ok(prevented && opened, "Home cannot be dismissed to an empty screen");
    assert.deepEqual(view.mlApps, allowed);
    view.selectMoonlight(allowed[0]);
    assert.equal(selected, allowed[0]);
    assert.equal(opened, false);
    assert.equal(view.launcher.home, false);
    browser.location = new URL("/odoo/sales", "https://example.test");
    await web.loadRouterState();
    assert.equal(defaultLoads, before + 1, "Later navigation stays native");
    assert.equal(opened, false);
}
for (const path of ["/odoo/point-of-sale", "/web#action=6", "/odoo?menu_id=1",
    "/odoo?action=6", "/odoo?redirect=%2Fodoo%2Fsales", "/pos/ui/2", "/scoped_app/point-of-sale"]) {
    const { web } = start(path);
    const before = defaultLoads;
    await web.loadRouterState();
    assert.equal(opened, false, "Do not intercept deep links: " + path);
    assert.equal(defaultLoads, before + 1);
}
for (const options of [{ scoped: true }, { attachNav: false }]) {
    const { web } = start("/odoo", options);
    const before = defaultLoads;
    await web.loadRouterState();
    assert.equal(opened, false);
    assert.equal(defaultLoads, before + 1, "Fall back if the launcher cannot open");
}
const { view } = start("/odoo/sales");
view.openMoonlight();
assert.ok(opened && focused === "search");
assert.deepEqual(view.mlApps, allowed);
view.launcher.query = "  ACCOUNT ";
assert.deepEqual(view.mlApps, [allowed[1]]);
view.handleMoonlightKey({ key: "Enter", preventDefault() {} });
assert.equal(selected, allowed[1]);
assert.equal(opened, false);
view.openMoonlight();
assert.equal(view.launcher.query, "");
allowed.pop();
view.launcher.query = "account";
assert.equal(view.mlApps.length, 0);
view.handleMoonlightKey({ key: "Enter", preventDefault() {} });
assert.ok(opened);
console.log("Default applications home, deep links, scoped app fallback, search, navigation, and permission changes passed.");
