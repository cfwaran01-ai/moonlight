/** @odoo-module **/

import { onMounted, onWillUnmount, useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { useTime } from "@point_of_sale/app/hooks/time_hook";
import { usePos } from "@point_of_sale/app/hooks/pos_hook";
import { Chrome } from "@point_of_sale/app/pos_app";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { SaverScreen } from "@point_of_sale/app/screens/saver_screen/saver_screen";
import { saverDelay, saverMedia, mayShowSaver } from "./saver_policy";

// Separate the visual saver from the native five-minute cashier lock.
// Do not let a short display timeout reset the cashier or change the order.
patch(PosStore.prototype, {
    get idleTimeout() {
        return super.idleTimeout
            .filter((step) => step.timeout !== 120000)
            .map((step) => step.timeout !== 300000 ? step : {
                ...step,
                action: () => {
                    if (["PaymentScreen", "LoginScreen", "SaverScreen"].includes(this.router.state.current)) {
                        return false;
                    }
                    // Preserve the native security lock, including Moonlight's floor grant cleanup.
                    this.resetCashier();
                    this.navigate("LoginScreen");
                    return false;
                },
            });
    },
});

patch(Chrome.prototype, {
    setup() {
        super.setup(...arguments);
        this.mlSaver = useState({ visible: false, failed: false });
        this.mlSaverTime = useTime();
        let timer;
        const activityEvents = ["pointerdown", "pointermove", "touchstart", "keydown", "wheel", "scroll"];
        const schedule = () => {
            clearTimeout(timer);
            if (this.mlSaver.visible) return;
            const delay = saverDelay(this.pos.config);
            if (delay !== null) {
                timer = setTimeout(() => {
                    const dialogOpen = Boolean(document.querySelector(".modal.show, .o_dialog, .o_popover"));
                    if (mayShowSaver(this.pos.router.state.current, dialogOpen)) {
                        this.mlSaver.failed = false;
                        this.mlSaver.visible = true;
                    } else {
                        schedule();
                    }
                }, delay);
            }
        };
        const activity = (event) => {
            if (!this.mlSaver.visible) {
                schedule();
            } else if (!this.mlSaverVisible) {
                this.mlSaver.visible = false;
                schedule();
            } else if (event.type === "keydown") {
                event.preventDefault();
                event.stopImmediatePropagation();
                this.mlWakeSaver();
            }
        };
        this.mlScheduleSaver = schedule;
        onMounted(() => {
            for (const event of activityEvents) window.addEventListener(event, activity, true);
            schedule();
        });
        onWillUnmount(() => {
            clearTimeout(timer);
            for (const event of activityEvents) window.removeEventListener(event, activity, true);
        });
    },
    get mlSaverVisible() {
        return this.mlSaver.visible &&
            saverDelay(this.pos.config) !== null &&
            mayShowSaver(this.pos.router.state.current, false);
    },
    get mlSaverMedia() {
        return saverMedia(this.pos.config, this.mlSaver.failed);
    },
    mlSaverMediaError() {
        this.mlSaver.failed = true;
    },
    mlWakeSaver() {
        this.mlSaver.visible = false;
        this.mlScheduleSaver();
    },
});

patch(SaverScreen.prototype, {
    setup() {
        super.setup(...arguments);
        this.pos = usePos();
        this.mlSaver = useState({ failed: false });
    },
    get mlSaverMedia() {
        return saverMedia(this.pos.config, this.mlSaver.failed);
    },
    mlSaverMediaError() {
        this.mlSaver.failed = true;
    },
});
