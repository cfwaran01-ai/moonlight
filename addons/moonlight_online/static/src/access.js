/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { rpcBus } from "@web/core/network/rpc";
import { PosData } from "@point_of_sale/app/services/data_service";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { Navbar } from "@point_of_sale/app/components/navbar/navbar";
import "@pos_hr/app/components/navbar/navbar";
import { LoginScreen } from "@point_of_sale/app/screens/login_screen/login_screen";
import { CashierName } from "@point_of_sale/app/components/navbar/cashier_name/cashier_name";
import { NumberPopup } from "@point_of_sale/app/components/popups/number_popup/number_popup";
import { CashierSelectionPopup } from "@pos_hr/app/components/popups/cashier_selection_popup/cashier_selection_popup";
import { makeAwaitable } from "@point_of_sale/app/utils/make_awaitable_dialog";
import { FloorScreen } from "@pos_restaurant/app/screens/floor_screen/floor_screen";

const key = 'moonlight:login:' + odoo.pos_config_id;
const cashierKey = 'connected_cashier_' + odoo.pos_config_id;
let token = sessionStorage.getItem(key) || "";
let access = null;
let switching = false;
// The cache belongs to the original grant until this page unloads.
let cacheSuffix = "";
rpcBus.addEventListener("RPC:REQUEST", ({detail}) => {
    if (detail.url.startsWith("/web/dataset/")) {
        detail.settings.headers = {...detail.settings.headers, "X-Moonlight-Floor": token || "locked"};
    }
});
const status = orm => orm.call("pos.session", "ml_floor_status", [[odoo.pos_session_id]]);
const allowed = floor => !access || Boolean(access.employee && access.floors.includes(floor?.id));
function reload(grant) {
    if (grant) {
        sessionStorage.setItem(key, grant.token);
        sessionStorage.setItem(cashierKey, String(grant.employee));
    } else {
        sessionStorage.removeItem(key);
        sessionStorage.removeItem(cashierKey);
    }
    window.location.replace('/pos/ui/' + odoo.pos_config_id + (grant ? '/floor' : '/login'));
}
patch(PosData.prototype, {
    async setup(env, services) {
        if (odoo.pos_session_id) {
            access = await status(services.orm);
            cacheSuffix = access ? '-ml-' + odoo.pos_session_id + '-' +
                (access.employee || 'locked') + '-' + access.floors.join('_') : "";
            if (access) {
                if (access.employee) sessionStorage.setItem(cashierKey,String(access.employee));
                else sessionStorage.removeItem(cashierKey);
            }
        }
        return super.setup(...arguments);
    },
    get databaseName() {
        return super.databaseName + cacheSuffix;
    },
});

async function unlock(view, pin) {
    const pos = view.pos;
    if (switching) return;
    if (pos.data.network.offline) return window.alert("Connect to verify a new employee PIN.");
    switching = true;
    try {
        let employee = false;
        if (!pin) {
            employee = await makeAwaitable(view.dialog || pos.dialog, CashierSelectionPopup, {
                currentCashier:pos.getCashier() || undefined,
                employees:pos.models['hr.employee'].filter(e => e._role && e.id !== pos.getCashier()?.id),
            });
            if (!employee) return;
            pin = await makeAwaitable(view.dialog || pos.dialog, NumberPopup, {
                title:"Employee PIN", formatDisplayedValue: x => x.replace(/./g,"•"),
            });
            if (!pin) return;
        }
        if (pos.getCashier()) {
            await pos.syncAllOrders();
            if (Object.values(pos.getPendingOrder()).some(list=>list.length) || pos.data.network.unsyncData.length) {
                return window.alert("Sync all orders before switching employees.");
            }
            await pos.mlRelease?.();
        }
        const grant = await pos.data.orm.call("pos.session","ml_floor_unlock",
            [[pos.session.id],String(pin),employee?.id || false]);
        if (!grant) return window.alert("Check your PIN and floor assignment. For a shared PIN, select your name first.");
        reload(grant);
    } catch(e) {
        window.alert(e.data?.message || "Could not verify employee. Check the connection.");
    } finally {
        switching = false;
    }
}
patch(LoginScreen.prototype, {
    async selectCashier(pin=false, login=false) {
        if (!access) return super.selectCashier(...arguments);
        if (!login) return false;
        this.state.pin = "";
        const field = document.querySelector('.screen-login input');
        if (field) field.value = "";
        return unlock(this, pin);
    },
    selectOneCashier(employee) {
        if (!access) return super.selectOneCashier(...arguments);
        return unlock(this,false);
    },
});
patch(CashierName.prototype, {
    onCashierClick() {
        if (!access) return super.onCashierClick(...arguments);
        return unlock(this,false);
    },
});
patch(Navbar.prototype, {
    get showBackend() {
        return access ? this.pos.mlBackendAllowed : super.showBackend;
    },
});
patch(PosStore.prototype, {
    get mlBackendAllowed() {
        return Boolean(access?.backend && access.employee && this.getCashier()?.id === access.employee);
    },
    async mlOpenBackend() {
        // Only the explicit Backend menu item uses this path; native Close
        // Register, forced exits, and non-Moonlight POS behavior stay unchanged.
        if (!access) return this.closePos();
        if (switching || !this.mlBackendAllowed) return;
        if (this.data.network.offline) return window.alert("Connect to open the backend.");
        switching = true;
        try {
            await this.syncAllOrders();
            if (Object.values(this.getPendingOrder()).some(list => list.length) ||
                this.data.network.unsyncData.length) {
                return window.alert("Sync all orders before opening the backend.");
            }
            await this.mlRelease?.();
            const exit = await this.data.orm.call("pos.session", "ml_floor_exit_backend", [[this.session.id]]);
            if (typeof exit?.reauthenticate !== "boolean") throw new Error("Backend exit not verified.");
            access = { employee: false, floors: [], online: false, backend: false };
            token = "";
            sessionStorage.removeItem(key);
            sessionStorage.removeItem(cashierKey);
            const destination = exit.reauthenticate
                ? "/web/session/logout?redirect=" + encodeURIComponent("/web/login?redirect=/odoo")
                : "/odoo";
            window.location.replace(destination);
        } catch (error) {
            window.alert(error.data?.message || "Could not open the backend. Check the connection.");
        } finally {
            switching = false;
        }
    },
    get mlOnlineAllowed() {
        return Boolean(access?.employee && access.online && this.getCashier()?.id===access.employee);
    },
    get firstPage() {
        if (!access) return super.firstPage;
        return {page:access.employee && this.cashier ? 'FloorScreen':'LoginScreen',params:{}};
    },
    setCashier(employee) {
        if (access && (!employee || employee.id!==access.employee)) return;
        return super.setCashier(...arguments);
    },
    async closePos() {
        if (switching) return;
        if (!access?.employee || !this.cashier) return super.closePos(...arguments);
        // Odoo resets the cashier before syncing. Keep the floor token for
        // that sync and let Odoo decide whether exit succeeded.
        switching = true;
        this.mlClosing = true;
        this.mlBackendRequested = false;
        try {
            await super.closePos(...arguments);
        } finally {
            try {
                await this.mlLockFloor();
                if (this.mlBackendRequested) super.redirectToBackend();
                else reload(false);
            } finally {
                this.mlClosing = false;
                switching = false;
            }
        }
    },
    redirectToBackend() {
        if (this.mlClosing) this.mlBackendRequested = true;
        else return super.redirectToBackend(...arguments);
    },
    mlLockFloor() {
        this.mlRelease?.();
        access = {...access, employee:false, floors:[]};
        sessionStorage.removeItem(key);
        sessionStorage.removeItem(cashierKey);
        const lock = this.data.orm.call("pos.session","ml_floor_lock",[[this.session.id]]);
        token = "";
        return lock.catch(()=>{});
    },
    resetCashier() {
        if (!this.mlClosing && access?.employee && this.cashier) {
            this.mlLockFloor();
            reload(false);
        }
        return super.resetCashier(...arguments);
    },
    async mlCheckAccess() {
        if (!access?.employee || this.data.network.offline || switching) return;
        const previous = access;
        const fresh = await status(this.data.orm);
        if (access !== previous) return;
        if (!fresh || fresh.employee!==access.employee || fresh.online!==access.online ||
            fresh.backend!==access.backend ||
            fresh.floors.join()!==access.floors.join()) {
            // A revoked grant must stop authorizing orders even if IndexedDB fails.
            access = {employee:false, floors:[], online:false};
            token = "";
            sessionStorage.removeItem(key);
            sessionStorage.removeItem(cashierKey);
            try {
                if (this.mlInbox) {
                    Object.assign(this.mlInbox, {orders:[], tables:[], selection:null, open:false});
                }
                await this.data.synchronizeLocalDataInIndexedDB();
            } finally {
                reload(false);
            }
        }
    },
    setTable(table) {
        if (table && !allowed(table.floor_id)) throw new Error('Floor access denied');
        return super.setTable(...arguments);
    },
    setOrder(order) {
        if (order?.table_id && !allowed(order.table_id.floor_id)) throw new Error('Floor access denied');
        return super.setOrder(...arguments);
    },
    transferOrder(uuid, table, order) {
        const src = this.models['pos.order'].getBy('uuid',uuid);
        for (const t of [src?.table_id, table, order?.table_id]) {
            if (t && !allowed(t.floor_id)) throw new Error('Floor access denied');
        }
        return super.transferOrder(...arguments);
    },
    getOpenOrders() {
        return super.getOpenOrders(...arguments).filter(o=>!o.table_id || allowed(o.table_id.floor_id));
    },
});
patch(FloorScreen.prototype, {
    selectFloor(floor) {
        if (allowed(floor)) return super.selectFloor(...arguments);
    },
});
