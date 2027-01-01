"""Synthetic regression checks for the one-time administrator name migration."""
import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock

unify = runpy.run_path(str(Path(__file__).resolve().parents[1] /
    'addons/moonlight_online/identity.py'))['unify_admin_identity']


class AdminIdentityTests(unittest.TestCase):
    def setUp(self):
        self.user = MagicMock(id=2, active=True, share=False, login='admin')
        self.user.name = 'Administrator'
        self.user.sudo.return_value = self.user
        self.user._has_group.return_value = True
        self.staff = MagicMock()
        self.staff.name = 'MOON LIGHT'
        self.staff.ml_all_floors = True
        self.staff.__len__.return_value = 1
        self.register = NS(active=True, company_id=NS(id=1),
                           advanced_employee_ids=[self.staff])
        settings = MagicMock()
        settings.sudo.return_value.register_id = self.register
        self.env = MagicMock()
        self.env.ref.side_effect = lambda key, **kw: {
            'base.user_admin': self.user, 'moonlight_menu.settings': settings,
        }[key]
        self.env['hr.employee'].sudo().search.return_value = self.staff

    def test_rename_only(self):
        self.assertTrue(unify(self.env))
        self.user.write.assert_called_once_with({'name': 'MOON LIGHT'})
        self.env['hr.employee'].sudo().search.assert_called_once_with([
            ('active', '=', True), ('user_id', '=', 2),
            ('company_id', '=', 1), ('name', '=', 'MOON LIGHT'),
        ])
        self.staff.write.assert_not_called()
        self.assertEqual(self.user.login, 'admin')

    def test_already_unified_is_noop(self):
        self.user.name = 'MOON LIGHT'
        self.assertTrue(unify(self.env))
        self.user.write.assert_not_called()

    def test_unexpected_login_not_modified(self):
        self.user.login = 'test.cashier'
        self.assertFalse(unify(self.env))
        self.user.write.assert_not_called()

    def test_no_elevation(self):
        self.user._has_group.return_value = False
        self.assertFalse(unify(self.env))
        self.user.write.assert_not_called()

    def test_missing_or_ambiguous_employee_not_modified(self):
        for count in (0, 2):
            self.staff.__len__.return_value = count
            self.assertFalse(unify(self.env))
        self.user.write.assert_not_called()

    def test_other_employee_rights_not_modified(self):
        for all_floors, advanced in ((False, True), (True, False)):
            self.staff.ml_all_floors = all_floors
            self.register.advanced_employee_ids = [self.staff] if advanced else []
            self.assertFalse(unify(self.env))
        self.user.write.assert_not_called()
        self.staff.write.assert_not_called()


if __name__ == '__main__':
    unittest.main()
