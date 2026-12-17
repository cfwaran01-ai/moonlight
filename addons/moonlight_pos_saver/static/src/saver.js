import { patch } from "@web/core/utils/patch";
import { usePos } from "@point_of_sale/app/hooks/pos_hook";
import { SaverScreen } from "@point_of_sale/app/screens/saver_screen/saver_screen";

patch(SaverScreen.prototype, {
    setup() {
        super.setup(...arguments);
        this.pos = usePos();
    },
    get moonlightSaverLogo() {
        return this.pos.data.network.offline
            ? this.pos.config.receiptLogoUrl
            : `/web/image/res.company/${this.pos.config.company_id.id}/logo?width=1024`;
    },
});
