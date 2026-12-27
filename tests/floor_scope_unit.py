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
                         minimal_employee_ids=[], _employee_domain=lambda uid: [])
        self.pos = self.mod['Session']()
        self.pos.config_id = self.config
        self.pos.id = 4
        self.pos.env = self.env
        self.pos._ml_register = lambda: self.config
        self.pos.company_id = 1
        self.pos.state = 'opened'
        self.env['pos.session'].sudo().browse().exists.return_value = self.pos
        self.staff = NS(id=2, pin='123456', _ml_floors=lambda cfg: NS(ids=[2]))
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


if __name__ == '__main__':
    unittest.main()
