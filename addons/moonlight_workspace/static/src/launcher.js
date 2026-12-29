/** @odoo-module **/
import { browser } from "@web/core/browser/browser";
import { useBus } from "@web/core/utils/hooks";
import { WebClient } from "@web/webclient/webclient";
import { NavBar } from "@web/webclient/navbar/navbar";
import { patch } from "@web/core/utils/patch";
import { useRef, useState } from "@odoo/owl";

const OPEN_HOME = "MOONLIGHT:OPEN_APPLICATIONS_HOME";

// Bare backend URLs are the home entry point. Preserve deep links, scoped apps,
// legacy hash routes, and redirects requested before login.
function isBackendHome(location) {
    const path = location.pathname.replace(/\/+$/, "");
    if (!["", "/web", "/odoo"].includes(path) || (location.hash && location.hash !== "#")) {
        return false;
    }
    const homeParameters = new Set(["debug", "lang", "db", "cids"]);
    return [...new URLSearchParams(location.search).keys()].every(key => homeParameters.has(key));
}

patch(WebClient.prototype, {
    setup() {
        super.setup(...arguments);
        this.mlInitialHome = isBackendHome(browser.location);
    },
    async loadRouterState() {
        // Only the first load may be replaced; normal app navigation is unchanged.
        if (this.mlInitialHome) {
            this.mlInitialHome = false;
            const request = { opened: false };
            this.env.bus.trigger(OPEN_HOME, request);
            if (request.opened) {
                return;
            }
        }
        return super.loadRouterState(...arguments);
    },
});

patch(NavBar.prototype, {
    setup() {
        super.setup(...arguments);
        this.mlDialog = useRef("mlDialog");
        this.mlSearch = useRef("mlSearch");
        this.mlHeading = useRef("mlHeading");
        this.launcher = useState({ query: "", sidebar: false, home: false });
        useBus(this.env.bus, OPEN_HOME, ({ detail }) => {
            if (this.isScopedApp || this.currentApp || !this.mlDialog.el) return;
            this.launcher.home = true;
            detail.opened = this.openMoonlight();
            if (!detail.opened) this.launcher.home = false;
        });
    },
    get mlApps() {
        const term = this.launcher.query.trim().toLocaleLowerCase();
        return this.menuService.getApps().filter(app =>
            app.xmlid !== "mail.menu_root_discuss" && app.name.toLocaleLowerCase().includes(term)
        );
    },
    openMoonlight() {
        this.launcher.query = "";
        this.launcher.sidebar = false;
        const dialog = this.mlDialog.el;
        if (!dialog) return false;
        if (!dialog.open) dialog.showModal();
        // Avoid opening the mobile keyboard before the user chooses an app.
        const focusTarget = this.launcher.home ? this.mlHeading.el : this.mlSearch.el;
        focusTarget?.focus();
        return true;
    },
    handleMoonlightCancel(event) {
        if (this.launcher.home) event.preventDefault();
    },
    handleMoonlightKey(event) {
        if (event.key === "Enter" && !event.isComposing) {
            event.preventDefault();
            return this.selectMoonlight(this.mlApps[0]);
        }
    },
    selectMoonlight(item) {
        if (!item?.actionID) return;
        this.launcher.home = false;
        this.mlDialog.el.close();
        return this.menuService.selectMenu(item);
    },
});
