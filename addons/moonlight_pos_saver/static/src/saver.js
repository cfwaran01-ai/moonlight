import { patch } from "@web/core/utils/patch";
import { usePos } from "@point_of_sale/app/hooks/pos_hook";
import { SaverScreen } from "@point_of_sale/app/screens/saver_screen/saver_screen";

patch(SaverScreen.prototype, {
    setup() {
        super.setup(...arguments);
        this.pos = usePos();
    },
    get moonlightSaverLogo() {
        return "/moonlight_pos_saver/static/src/coffee-glow.jpg";
    },
});
