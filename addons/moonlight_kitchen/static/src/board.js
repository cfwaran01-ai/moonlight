/** @odoo-module **/
import { Component, onMounted, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class Board extends Component {
    static template = "moonlight_kitchen.Board";
    static props = ["*"];
    setup() {
        this.orm = useService("orm");
        this.state = useState({rows: [], busy: true, error: "", updated: ""});
        this.labels = {new: "New", working: "Preparing", ready: "Ready"};
        this.next = {new: "Start preparing", working: "Mark ready", ready: "Mark served"};
        onMounted(() => {
            this.refresh();
            this.timer = setInterval(() => this.refresh(), 5000);
        });
        onWillUnmount(() => clearInterval(this.timer));
    }
    async refresh(row) {
        if (this.pending) return;
        this.pending = true;
        try {
            if (row) {
                await this.orm.call("moonlight.kitchen.progress", "advance", [row.id, row.revision, row.stage]);
            }
            this.state.rows = await this.orm.call("moonlight.kitchen.progress", "tickets", []);
            this.state.updated = new Date().toLocaleTimeString();
            this.state.error = "";
        } catch {
            this.state.error = "Could not confirm the latest tickets. Refresh before continuing.";
        } finally {
            this.pending = false;
            this.state.busy = false;
        }
    }
    printTicket(ev) {
        const card = ev.currentTarget.closest("article");
        card.classList.add("ml-print");
        window.addEventListener("afterprint", () => card.classList.remove("ml-print"), {once: true});
        window.print();
    }
}
registry.category("actions").add("moonlight_kitchen.board", Board);
