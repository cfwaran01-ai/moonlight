/** @odoo-module **/
import { FloorScreen } from "@pos_restaurant/app/screens/floor_screen/floor_screen";
import { patch } from "@web/core/utils/patch";
import { Navbar } from "@point_of_sale/app/components/navbar/navbar";
import { TicketScreen } from "@point_of_sale/app/screens/ticket_screen/ticket_screen";
import { useState, onMounted, onWillUnmount } from "@odoo/owl";

patch(Navbar.prototype, {
    setup() {
        super.setup(...arguments);
        this.ml = useState({orders: [], tables: [], selection: null, open: false, error: "", busy: false});
        this.pos.mlInbox = this.ml;
        this.pos.mlStart = item => this.startOnline(item);
        this.pos.mlReject = item => this.rejectOnline(item);
        this.pos.mlRelease = () => this.releaseSelection();
        this.pos.mlAssignTable = table => this.finishOnline(this.ml.selection, table);
        const enableSound = () => {
            if (window.AudioContext) {
                this.mlAudio ??= new AudioContext();
                this.mlAudio.resume().catch(() => {});
            }
        };
        onMounted(() => {
            if (!this.pos.config.module_pos_restaurant || !this.pos.config.module_pos_hr) return;
            window.addEventListener("pointerdown", enableSound, { once: true });
            this.refreshOnline();
            this.mlTimer = setInterval(() => this.refreshOnline(), 5000);
        });
        onWillUnmount(() => {
            clearInterval(this.mlTimer);
            this.releaseSelection();
            window.removeEventListener("pointerdown", enableSound);
            this.mlAudio?.close();
        });
    },
    async refreshOnline() {
        if (this.mlReading || this.ml.busy || !this.pos.getCashier() || document.hidden) return;
        this.mlReading = true;
        try {
            await this.pos.mlCheckAccess?.();
            if (!this.pos.mlOnlineAllowed || this.pos.data.network?.offline) return;
            const selection = this.ml.selection;
            const inbox = await this.pos.data.orm.call("moonlight.online", "inbox", [this.pos.session.id, selection?.key || false]);
            if (!this.pos.mlOnlineAllowed || this.ml.selection !== selection) return;
            if (this.ml.busy) return;
            const incoming = inbox.orders.some(x => !this.ml.orders.some(y => y.id === x.id));
            Object.assign(this.ml, inbox, {error: ""});
            if (this.ml.selection && !inbox.orders.some(o => o.id === this.ml.selection.id && o.mine)) {
                this.ml.selection = null;
                this.ml.open = true;
                window.alert("Reservation expired or order already handled.");
            }
            if (incoming) {
                if (!this.ml.selection) this.ml.open = true;
                const ctx = this.mlAudio;
                if (ctx?.state === "running") {
                    const tone = ctx.createOscillator(), gain = ctx.createGain();
                    tone.frequency.value = 740;
                    gain.gain.value = 0.1;
                    tone.connect(gain).connect(ctx.destination);
                    tone.start();
                    tone.stop(ctx.currentTime + 0.25);
                }
            }
        } catch (e) {
            this.ml.error = e.data?.message || "Online orders unavailable. Retrying…";
        } finally {
            this.mlReading = false;
        }
    },
    onlineTime(value) {
        return new Date(value).toLocaleString();
    },
    async releaseSelection() {
        const item = this.ml.selection;
        if (!item || this.ml.busy) return;
        this.ml.selection = null;
        try {
            await this.pos.data.orm.call("moonlight.online","release_online",[this.pos.session.id,item.id,item.key]);
        } catch {
            this.ml.error = "Could not release immediately. Reservation expires within two minutes.";
        }
    },
    async startOnline(item) {
        if (this.ml.busy || !this.pos.getCashier()) return;
        if (this.pos.isEditMode || this.pos.isOrderTransferMode) {
            window.alert("Finish editing or transferring before assigning an online order.");
            return;
        }
        if (!this.pos.mlOnlineAllowed || this.pos.data.network?.offline || this.ml.selection) return;
        this.ml.busy = true;
        const employee = this.pos.getCashier().id;
        try {
            const key = await this.pos.data.orm.call("moonlight.online","claim_online",[this.pos.session.id,item.id]);
            if (!this.pos.mlOnlineAllowed || employee !== this.pos.getCashier()?.id) return;
            this.ml.selection = {id:item.id, display_number:item.display_number, employee, key};
            this.ml.open = false;
            this.pos.navigate("FloorScreen");
        } catch(e) {
            window.alert(e.data?.message || "Cannot reserve order. Refresh the inbox.");
        } finally {
            this.ml.busy = false;
        }
    },
    rejectOnline(item) {
        if (!this.ml.busy && window.confirm("Reject online order " + item.display_number + "?")) {
            return this.finishOnline(item, null);
        }
    },
    async finishOnline(item, table) {
        if (!item || this.ml.busy || !this.pos.mlOnlineAllowed || this.pos.data.network?.offline) return;
        const cashier = this.pos.getCashier();
        if (!cashier || (table && cashier.id !== item.employee)) {
            this.ml.selection = null;
            this.ml.open = true;
            return window.alert("Cashier changed. Select the order again.");
        }
        this.ml.busy = true;
        let committed = false;
        try {
            const id = await this.pos.data.orm.call("moonlight.online", "assign_online",
                [this.pos.session.id, item.id, cashier.id, Boolean(table), table ? table.id : false, item.key || false]);
            committed = true;
            this.ml.orders = this.ml.orders.filter(o => o.id !== item.id);
            this.ml.selection = null;
            if (!table) return;
            const orders = await this.pos.data.loadServerOrders([["id", "=", id]]);
            const order = orders.find(o => o.id === id && o.table_id?.id === table.id && !o.finalized);
            if (!order) throw new Error("Draft unavailable");
            if (this.pos.getCashier()?.id !== cashier.id || this.pos.router.state.current !== "FloorScreen") return;
            this.pos.setOrder(order);
            this.pos.navigate("ProductScreen", {orderUuid: order.uuid});
        } catch (e) {
            window.alert(committed ? "Order assigned. Reload the floor to open it. Do not enter it again."
                : e.data?.message || "Connection lost. Check the queue and floor before retrying.");
        } finally {
            this.ml.busy = false;
            this.refreshOnline();
        }
    },
});

patch(FloorScreen.prototype, {
    setup() {
        super.setup(...arguments);
        onWillUnmount(() => {
            this.pos.mlRelease?.();
        });
    },
    mlBlocked(table) {
        return table.parent_id || !this.pos.mlInbox.tables.some(t => t.id === table.id)
            || this.pos.tableHasOrders(table)
            || this.pos.isOrderSyncing(table.getOrder(), false);
    },
    async onClickTable(table, ev) {
        const inbox = this.pos.mlInbox;
        if (!inbox?.selection) return super.onClickTable(...arguments);
        if (inbox.busy) return;
        if (this.mlBlocked(table)) return window.alert("Table unavailable. Select an empty table.");
        return this.pos.mlAssignTable(table);
    },
    cancelOnline() {
        const inbox = this.pos.mlInbox;
        if (inbox.busy) return;
        inbox.open = true;
        return this.pos.mlRelease();
    },
});

patch(TicketScreen.prototype, {
    setup() {
        super.setup(...arguments);
        this.mlInbox = this.pos.mlInbox && useState(this.pos.mlInbox);
    },
});
