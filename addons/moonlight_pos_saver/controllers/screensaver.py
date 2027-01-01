from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request

from ..media import MIMES


class ScreensaverController(http.Controller):
    def _config(self, config_id):
        user = request.env.user
        if not (user.has_group("point_of_sale.group_pos_user") or user.has_group("base.group_system")):
            return None
        config = request.env["pos.config"].browse(config_id).exists()
        if not config:
            return None
        try:
            config.check_access("read")
            if config.company_id not in request.env.companies:
                return None
        except AccessError:
            return None
        return config

    @http.route("/moonlight/screensaver/media/<int:config_id>/<string:revision>", type="http", auth="user", methods=["GET", "HEAD"], readonly=True)
    def media(self, config_id, revision):
        config = self._config(config_id)
        if not config or config.ml_saver_revision != revision or config.ml_saver_mime not in MIMES:
            return request.not_found()
        try:
            stream = request.env["ir.binary"]._get_stream_from(
                config.sudo(), "ml_saver_file", filename="screensaver", mimetype=config.ml_saver_mime,
            )
            stream.public = False
            response = stream.get_response(as_attachment=False, max_age=3600)
            response.headers["X-Content-Type-Options"] = "nosniff"
            return response
        except (UserError, OSError):
            return request.not_found()

    @http.route("/moonlight/screensaver/preview/<int:config_id>", type="http", auth="user", methods=["GET"], readonly=True)
    def preview(self, config_id):
        if not request.env.user.has_group("base.group_system"):
            return request.not_found()
        config = self._config(config_id)
        if not config:
            return request.not_found()
        return request.render("moonlight_pos_saver.screensaver_preview", {"config": config})
