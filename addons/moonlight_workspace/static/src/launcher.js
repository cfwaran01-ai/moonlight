/** @odoo-module **/
import { NavBar } from "@web/webclient/navbar/navbar";
import { patch } from "@web/core/utils/patch";
import { useRef, useState } from "@odoo/owl";

patch(NavBar.prototype, {
    setup() {
        super.setup(...arguments);
        this.mlDialog = useRef("mlDialog");
        this.mlSearch = useRef("mlSearch");
        this.launcher = useState({ query: "", sidebar: false });
    },
    get mlApps() {
        const term = this.launcher.query.trim().toLocaleLowerCase();
        return this.menuService.getApps().filter(app => app.name.toLocaleLowerCase().includes(term));
    },
    openMoonlight() {
        this.launcher.query = "";
        this.launcher.sidebar = false;
        this.mlDialog.el.showModal();
        this.mlSearch.el.focus();
    },
    handleMoonlightKey(event) {
        if (event.key === "Enter" && !event.isComposing) {
            event.preventDefault();
            return this.selectMoonlight(this.mlApps[0]);
        }
    },
    selectMoonlight(item) {
        if (!item?.actionID) return;
        this.mlDialog.el.close();
        return this.menuService.selectMenu(item);
    },
});
