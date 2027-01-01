from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from ..media import inspect_media

_ADMIN_FIELDS = {
    "ml_saver_enabled", "ml_saver_seconds", "ml_saver_file",
    "ml_saver_filename", "ml_saver_mime", "ml_saver_revision",
}


class PosConfig(models.Model):
    _inherit = "pos.config"

    ml_saver_enabled = fields.Boolean("Enable screensaver", default=True)
    ml_saver_seconds = fields.Integer("Inactivity timeout (seconds)", default=60)
    ml_saver_file = fields.Binary("Screensaver media", attachment=True, groups="base.group_system", copy=False)
    ml_saver_filename = fields.Char("Screensaver filename", groups="base.group_system", copy=False)
    ml_saver_mime = fields.Char(readonly=True, copy=False)
    ml_saver_revision = fields.Char(readonly=True, copy=False)

    @api.model
    def _ml_saver_prepare(self, vals):
        vals = dict(vals)
        if not _ADMIN_FIELDS.intersection(vals):
            return vals
        if not (self.env.su or self.env.user.has_group("base.group_system")):
            raise AccessError(_("Only administrators can change screensaver settings."))
        if {"ml_saver_mime", "ml_saver_revision"}.intersection(vals):
            raise AccessError(_("Screensaver media metadata is generated automatically."))
        if "ml_saver_file" in vals:
            try:
                mime, revision = inspect_media(vals["ml_saver_file"])
            except ValueError as exc:
                raise ValidationError(str(exc)) from exc
            vals.update(ml_saver_mime=mime, ml_saver_revision=revision)
            if not mime:
                vals["ml_saver_filename"] = False
            else:
                name = vals.get("ml_saver_filename") or "screensaver"
                vals["ml_saver_filename"] = name.replace("\\", "/").rsplit("/", 1)[-1][:255]
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._ml_saver_prepare(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._ml_saver_prepare(vals))

    @api.constrains("ml_saver_seconds")
    def _check_ml_saver_seconds(self):
        for config in self:
            if not 5 <= config.ml_saver_seconds <= 3600:
                raise ValidationError(_("Choose an inactivity timeout between 5 and 3600 seconds."))

    @api.model
    def _load_pos_data_fields(self, config):
        # Native pos.config loads all readable fields by default. Keep large
        # attachments out of the POS JSON and IndexedDB, even for administrators.
        fields_list = super()._load_pos_data_fields(config) or list(self.fields_get())
        return [name for name in fields_list if name not in {"ml_saver_file", "ml_saver_filename"}]
