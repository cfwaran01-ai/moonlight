from odoo import _, fields, models
from odoo.exceptions import AccessError, ValidationError


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_ml_saver_enabled = fields.Boolean(related="pos_config_id.ml_saver_enabled", readonly=False, groups="base.group_system")
    pos_ml_saver_seconds = fields.Integer(related="pos_config_id.ml_saver_seconds", readonly=False, groups="base.group_system")
    ml_saver_current_filename = fields.Char(related="pos_config_id.ml_saver_filename", readonly=True, groups="base.group_system")
    ml_saver_upload = fields.Binary("Upload file", attachment=True, groups="base.group_system")
    ml_saver_upload_name = fields.Char(groups="base.group_system")
    ml_saver_remove = fields.Boolean("Restore default screensaver", groups="base.group_system")

    def set_values(self):
        super().set_values()
        if not self.env.user.has_group("base.group_system"):
            return
        self.ensure_one()
        upload = self.with_context(bin_size=False).ml_saver_upload
        if upload and self.ml_saver_remove:
            raise ValidationError(_("Choose either a new file or restore the default, not both."))
        if self.pos_config_id and (upload or self.ml_saver_remove):
            self.pos_config_id.write({
                "ml_saver_file": upload or False,
                "ml_saver_filename": self.ml_saver_upload_name if upload else False,
            })
            self.write({"ml_saver_upload": False, "ml_saver_upload_name": False, "ml_saver_remove": False})

    def action_ml_saver_preview(self):
        self.ensure_one()
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only administrators can preview screensaver settings."))
        if not self.pos_config_id:
            raise ValidationError(_("Select a point of sale first."))
        return {"type": "ir.actions.act_url", "url": f"/moonlight/screensaver/preview/{self.pos_config_id.id}", "target": "new"}
