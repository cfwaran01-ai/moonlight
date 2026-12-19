from unittest.mock import patch
from odoo.tests.common import TransactionCase


class TestCatalog(TransactionCase):
    def test_catalog(self):
        menu = self.env.ref('moonlight_menu.settings')
        menu.enabled = True
        cats = self.env['pos.category']
        root = cats.create({'name': 'Tea'})
        child = cats.create({'name': 'Hot', 'parent_id': root.id})
        p = self.env['product.product'].create(dict(name='Test', list_price=2.5,
            available_in_pos=True, pos_categ_ids=[(6, 0, [child.id])]))
        def rows():
            return [x for x in menu._snapshot()['items'] if x['id'] == p.id]
        self.assertEqual(rows()[0]['price'], 2.5)
        menu.excluded_ids = root
        self.assertFalse(rows())
        menu.excluded_ids = False
        p.available_in_pos = False
        self.assertFalse(rows())
        p.write({'available_in_pos': True, 'name': 'Renamed', 'list_price': 3})
        self.assertEqual(rows(), [dict(id=p.id, name='Renamed', price=3, categories=[child.id])])
        self.assertEqual(menu.action_sync()['tag'], 'display_notification')
        with patch.dict('os.environ', ML_MENU_ORIGIN='https://test.invalid', ML_MENU_TOKEN='x'*32), patch('requests.put') as put:
            put.return_value.status_code = 503
            menu._cron()
            self.assertFalse(menu.last_success)
            put.return_value.status_code = 200
            put.return_value.json.side_effect = lambda: put.call_args.kwargs['json']
            menu._cron()
            self.assertTrue(menu.last_success)
        p.active = False
        self.assertFalse(rows())
