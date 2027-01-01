import base64
import io

from PIL import Image
from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestScreensaverSettings(TestPoSCommon):
    def _png(self):
        output = io.BytesIO()
        Image.new("RGB", (12, 12), "brown").save(output, "PNG")
        return base64.b64encode(output.getvalue())

    def test_upload_and_restore(self):
        config = self.basic_config.sudo()
        self.assertTrue(config.ml_saver_enabled)
        self.assertEqual(config.ml_saver_seconds, 60)
        admin = new_test_user(self.env, login="saver_admin",
                              groups="base.group_system,point_of_sale.group_pos_manager",
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        settings = self.env["res.config.settings"].with_user(admin).with_company(self.company).create({
            "pos_config_id": config.id,
            "pos_ml_saver_enabled": False,
            "pos_ml_saver_seconds": 90,
            "ml_saver_upload": self._png(),
            "ml_saver_upload_name": "coffee.png",
        })
        settings.set_values()
        self.assertFalse(config.ml_saver_enabled)
        self.assertEqual(config.ml_saver_seconds, 90)
        self.assertEqual(config.ml_saver_filename, "coffee.png")
        self.assertEqual(config.ml_saver_mime, "image/png")
        self.assertEqual(len(config.ml_saver_revision), 64)
        self.assertNotIn("ml_saver_file", config._load_pos_data_fields(config))
        self.assertIn("ml_saver_mime", config._load_pos_data_fields(config))
        self.assertEqual(settings.action_ml_saver_preview()["url"], f"/moonlight/screensaver/preview/{config.id}")
        settings.ml_saver_remove = True
        settings.set_values()
        self.assertFalse(config.ml_saver_file)
        self.assertFalse(config.ml_saver_mime)
        self.assertFalse(config.ml_saver_revision)

    def test_admin_only_and_invalid_files(self):
        config = self.basic_config.sudo()
        cashier = new_test_user(self.env, login="saver_cashier",
                                groups="base.group_user,point_of_sale.group_pos_user",
                                company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        with self.assertRaises(AccessError), self.cr.savepoint():
            config.with_user(cashier).write({"ml_saver_enabled": False})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            config.write({"ml_saver_file": base64.b64encode(b"<html>Not media</html>")})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            config.write({"ml_saver_seconds": 0})
        with self.assertRaises(AccessError), self.cr.savepoint():
            config.write({"ml_saver_mime": "text/html"})
        self.assertTrue(config.ml_saver_enabled)
        self.assertFalse(config.ml_saver_file)
