/** @odoo-module **/
import { FloorScreen } from "@pos_restaurant/app/screens/floor_screen/floor_screen";
import { patch } from "@web/core/utils/patch";
import { Navbar } from "@point_of_sale/app/components/navbar/navbar";
import { useState, onMounted, onWillUnmount } from "@odoo/owl";

patch(Navbar.prototype, {
    setup() {
        super.setup(...arguments);
        this.ml = useState({orders: [], tables: [], selection: null, open: false, error: "", busy: false});
        this.pos.mlInbox = this.ml;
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
            window.removeEventListener("pointerdown", enableSound);
            this.mlAudio?.close();
        });
    },
    async refreshOnline() {
        if (this.mlReading || this.ml.busy || !this.pos.getCashier() || document.hidden) return;
        this.mlReading = true;
        try {
            const inbox = await this.pos.data.orm.call("moonlight.online", "inbox", [this.pos.session.id]);
            if (this.ml.busy) return;
            const incoming = inbox.orders.some(x => !this.ml.orders.some(y => y.id === x.id));
            Object.assign(this.ml, inbox, {error: ""});
            if (this.ml.selection && !inbox.orders.some(o => o.id === this.ml.selection.id)) {
                this.ml.selection = null;
                this.ml.open = true;
                window.alert("This order has already been handled.");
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
    startOnline(item) {
        if (this.ml.busy || !this.pos.getCashier()) return;
        if (this.pos.isEditMode || this.pos.isOrderTransferMode) {
            window.alert("Finish editing or transferring before assigning an online order.");
            return;
        }
        this.ml.selection = {id: item.id, display_number: item.display_number, employee: this.pos.getCashier().id};
        this.ml.open = false;
        this.pos.navigate("FloorScreen");
    },
    rejectOnline(item) {
        if (!this.ml.busy && window.confirm("Reject online order " + item.display_number + "?")) {
            return this.finishOnline(item, null);
        }
    },
    async finishOnline(item, table) {
        if (!item || this.ml.busy) return;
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
                [this.pos.session.id, item.id, cashier.id, Boolean(table), table ? table.id : false]);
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
            if (this.pos.mlInbox) this.pos.mlInbox.selection = null;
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
        inbox.selection = null;
        inbox.open = true;
    },
});
