/** @odoo-module **/

export const DEFAULT_LOGO = "/moonlight_pos_saver/static/src/coffee-glow.jpg";
const ALLOWED_MIMES = new Set(["image/png", "image/jpeg", "image/gif", "video/mp4", "video/webm"]);

export function saverDelay(config) {
    if (config?.ml_saver_enabled === false) return null;
    const seconds = Number(config?.ml_saver_seconds);
    return (Number.isInteger(seconds) && seconds >= 5 && seconds <= 3600 ? seconds : 60) * 1000;
}

export function saverMedia(config, failed = false) {
    if (!failed && config?.id && ALLOWED_MIMES.has(config.ml_saver_mime) &&
        /^[a-f0-9]{64}$/.test(config.ml_saver_revision || "")) {
        return {
            src: `/moonlight/screensaver/media/${config.id}/${config.ml_saver_revision}`,
            video: config.ml_saver_mime.startsWith("video/"),
            custom: true,
        };
    }
    return { src: DEFAULT_LOGO, video: false, custom: false };
}

export function mayShowSaver(route, dialogOpen) {
    return Boolean(route) && !dialogOpen && !["PaymentScreen", "SaverScreen", "ReceiptScreen", "ClosePosPopup"].includes(route);
}
