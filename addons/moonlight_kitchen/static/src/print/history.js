/** @odoo-module **/
import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { dispatch } from "./ticket";

class History extends Component {
    static template = "moonlight_kitchen.History";
    static props = ["*"];
    setup() {
        this.orm = useService("orm");
        this.state = useState({ rows: [], offset: 0, busy: false });
        onWillStart(() => this.load(0));
    }
    async load(offset) {
        this.state.rows = await this.orm.call("moonlight.print.batch", "history", [offset]);
        this.state.offset = offset;
    }
    async run(row, mode) {
        if (this.state.busy) return;
        this.state.busy = true;
        try {
            const call = (method, args) => this.orm.call("moonlight.print.batch", method, args);
            let job = await call("action_admin_print", [[row.id], mode]);
            if (job?.review) {
                const lines = Object.entries(job.payload.pages).flatMap(([section, items]) =>
                    items.filter(i => !i.previous).map(i => section + (i.cancel ? " CANCEL " : " ADD ") + i.qty + " × " + i.product));
                if (!window.confirm("Approve changes for " + job.payload.order + "?\n" + lines.join("\n"))) return;
                job = await call("action_admin_print", [[row.id], mode, job.review]);
            }
            await dispatch(job, (...args) => call("finish", args));
        } catch (e) {
            window.alert(e.data?.message || e.message || "Check Kitchen Print History.");
        } finally {
            this.state.busy = false;
            await this.load(this.state.offset);
        }
    }
}
registry.category("actions").add("moonlight_kitchen.history", History);


