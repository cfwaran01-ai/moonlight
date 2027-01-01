# POS screensaver settings

Open Point of Sale → Configuration → Settings, select the register, then open Screensaver Settings. Only Odoo administrators can change these settings.

- Enable the screensaver and choose the inactivity delay (5–3600 seconds, default 60).
- Upload a PNG, JPEG, GIF, MP4 or WebM file (maximum 20 MB); save. The preview opens the saved media. If an unsupported video codec cannot play, convert to a browser-compatible MP4 (H.264) or WebM.
- Choose Restore default screensaver and save to return to the original Moonlight smoke animation.
- Reload POS data on each device after saving. The uploaded media is loaded using an authenticated, versioned URL; if it cannot be loaded, the built-in animation is used.
- Tap the screensaver to resume without changing the order or cashier. The existing five-minute cashier security lock is separate and still applies; unlocking may require the employee PIN. The visual screensaver does not interrupt payments or open modal dialogs.

The file is stored in Odoo's persistent filestore, not included in the POS data payload. Settings are per register.
