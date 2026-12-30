"""Isolated checks of floors.py with synthetic sessions, without an Odoo database."""
import runpy
import sys
import unittest
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch


class Base:
    def sudo(self):
        return self

    def load_data(self, models_to_load):
        return {'pos.config': [{'floor_ids': [1, 2, 3, 4]}]}


def identity(fn):
    return fn


class TestFloorScope(unittest.TestCase):
    def setUp(self):
        self.headers = {}
        self.req = NS(session={}, httprequest=NS(headers=self.headers))
        odoo = NS(api=NS(model=identity, model_create_multi=identity),
                  models=NS(Model=Base), fields=MagicMock())
        with patch.dict(sys.modules, {'odoo': odoo, 'odoo.http': NS(request=self.req),
                        'odoo.exceptions': NS(AccessError=PermissionError, UserError=ValueError)}):
            self.mod = runpy.run_path('addons/moonlight_online/floors.py')
        self.env = MagicMock(uid=7, company_id=1, su=False)
        self.env.company = 1
        self.config = NS(module_pos_hr=True, module_pos_restaurant=True,
                         minimal_employee_ids=[], advanced_employee_ids=[], _employee_domain=lambda uid: [])
        self.pos = self.mod['Session']()
        self.pos.config_id = self.config
        self.pos.id = 4
        self.pos.env = self.env
        self.pos._ml_register = lambda: self.config
        self.pos.company_id = 1
        self.pos.state = 'opened'
        self.env['pos.session'].sudo().browse().exists.return_value = self.pos
        self.staff = NS(id=2, pin='123456', user_id=None, _ml_floors=lambda cfg: NS(ids=[2]))
        self.env['hr.employee'].sudo().search.return_value = self.staff
        self.key = self.mod['KEY']
        self.req.session[self.key] = dict(uid=7, session=4, employee=2, token='current')

    def test_stale_tab_cannot_clear_new_login(self):
        self.headers['X-Moonlight-Floor'] = 'old'
        self.assertEqual(self.mod['scope'](self.env), [])
        self.assertEqual(self.pos.load_data([])['pos.config'][0]['floor_ids'], [])
        self.headers['X-Moonlight-Floor'] = 'current'
        self.assertEqual(self.mod['scope'](self.env), [2])
        self.assertEqual(self.pos.load_data([])['pos.config'][0]['floor_ids'], [2])

    def test_first_load_and_lock(self):
        self.req.session.clear()
        self.pos.load_data([])
        self.assertEqual(self.mod['scope'](self.env), [])

    def test_unassigned_and_closed(self):
        self.headers['X-Moonlight-Floor'] = 'current'
        self.pos.state = 'closed'
        self.assertEqual(self.mod['scope'](self.env), [])
        self.pos.state = 'opened'
        self.staff._ml_floors = lambda cfg: []
        self.assertEqual(self.mod['scope'](self.env), [])

    def _admin_cashier(self, user_id=7):
        self.staff.user_id = NS(id=user_id, active=True, _has_group=lambda group: group == self.mod['ADMIN'])
        self.config.advanced_employee_ids = [self.staff]

    def test_backend_exit_authorized_current_web_administrator(self):
        self._admin_cashier()
        self.env.user.has_group.return_value = True
        self.headers['X-Moonlight-Floor'] = 'current'
        self.assertTrue(self.pos.ml_floor_status()['backend'])
        self.assertEqual(self.pos.ml_floor_exit_backend(), {'reauthenticate': False})
        self.assertNotIn(self.key, self.req.session)
        self.assertEqual(self.pos.state, 'opened')
        self.assertFalse(self.pos.ml_floor_status()['backend'])
        # Old POS tokens cannot access tables even once the backend is opened.
        self.assertEqual(self.mod['scope'](self.env), [])
        self.headers.clear()
        self.assertIsNone(self.mod['scope'](self.env))

    def test_backend_exit_different_web_account_requires_login(self):
        self._admin_cashier(user_id=9)
        self.headers['X-Moonlight-Floor'] = 'current'
        self.assertTrue(self.pos.ml_floor_status()['backend'])
        self.assertEqual(self.pos.ml_floor_exit_backend(), {'reauthenticate': True})
        self.assertEqual(self.req.session[self.key], {'uid': 7})
        self.assertEqual(self.env.uid, 7)
        self.assertEqual(self.pos.state, 'opened')
        self.assertEqual(self.mod['scope'](self.env), [])

    def test_backend_exit_rejects_basic_and_revoked_cashiers(self):
        self.headers['X-Moonlight-Floor'] = 'current'
        # Even if the browser itself is signed in as an admin, the basic cashier
        # cannot clear the POS scope or force backend navigation.
        self.env.user.has_group.return_value = True
        self.assertFalse(self.pos.ml_floor_status()['backend'])
        with self.assertRaises(PermissionError):
            self.pos.ml_floor_exit_backend()
        self._admin_cashier()
        self.staff.user_id.active = False
        self.assertFalse(self.pos.ml_floor_status()['backend'])
        with self.assertRaises(PermissionError):
            self.pos.ml_floor_exit_backend()
        self.assertEqual(self.req.session[self.key]['token'], 'current')

    def test_backend_exit_rejects_stale_and_wrong_register(self):
        self._admin_cashier()
        self.headers['X-Moonlight-Floor'] = 'old'
        self.assertFalse(self.pos.ml_floor_status()['backend'])
        with self.assertRaises(PermissionError):
            self.pos.ml_floor_exit_backend()
        self.assertEqual(self.req.session[self.key]['token'], 'current')
        self.headers['X-Moonlight-Floor'] = 'current'
        other = self.mod['Session']()
        other.env, other.id = self.env, 5
        other._ml_register = lambda: self.config
        self.assertFalse(other.ml_floor_status()['backend'])
        with self.assertRaises(PermissionError):
            other.ml_floor_exit_backend()
        self.assertEqual(self.req.session[self.key]['token'], 'current')


if __name__ == '__main__':
    unittest.main()
