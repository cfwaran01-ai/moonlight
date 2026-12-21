/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { Navbar } from "@point_of_sale/app/components/navbar/navbar";
import { useState, onMounted, onWillUnmount } from "@odoo/owl";

patch(Navbar.prototype, {
    setup() {
        super.setup(...arguments);
        this.ml = useState({orders: [], tables: [], methods: [], open: false, error: "", busy: false, rejecting: null});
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
            if (incoming) {
                this.ml.open = true;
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
    async decideOnline(event, item, accept) {
        const form = event.target.closest("form");
        if (this.ml.busy || !form.reportValidity()) return;
        const values = new FormData(form);
        const table = accept && item.mode === "dine" ? Number(values.get("table")) : false;
        const paying = accept && item.mode === "takeaway";
        const cashier = this.pos.getCashier();
        if (!cashier) return;
        if (accept && item.mode === "dine" && !table) return window.alert("Choose a table.");
        const method = Number(values.get("method"));
        if (paying && !method) return window.alert("Choose a payment method.");
        const args = [this.pos.session.id, item.id, cashier.id];
        if (paying) {
            args.push({method, amount: (item.total / 100).toFixed(2)});
        } else {
            args.push(values.get("pin"), accept, table);
        }
        this.ml.busy = true;
        try {
            const id = await this.pos.data.orm.call("moonlight.online", paying ? "pay_takeaway" : "decide", args);
            if (id?.error) return window.alert(id.error);
            this.ml.orders = this.ml.orders.filter(o => o.id !== item.id);
            if (id && table) await this.pos.data.loadServerOrders([["id", "=", id]]);
        } catch (e) {
            window.alert(e.data?.message || "Check the order status before retrying.");
        } finally {
            form.reset();
            this.ml.rejecting = null;
            this.ml.busy = false;
            this.refreshOnline();
        }
    },
});
