import json
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestPrinting(TestPoSCommon):
    def test_batch(self):
        cashier = new_test_user(self.env, login="print_cashier", groups="base.group_user,point_of_sale.group_pos_user",
                                company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.config = self.basic_config
        categories = self.env['pos.category'].create([{'name': n} for n in ('Meal', 'Tea')])
        self.config.write({'ml_paper': '80', 'ml_food': [Command.set(categories[:1].ids)],
                           'ml_drinks': [Command.set(categories[1:].ids)]})
        self.open_new_session()
        order = self.env['pos.order'].create(dict(session_id=self.pos_session.id,
            amount_total=0, amount_paid=0, amount_tax=0, amount_return=0))
        rows = {}
        for category in categories:
            product = self.create_product(category.name, self.categ_basic, 10)
            product.pos_categ_ids = category
            rows[category.name] = dict(uuid=category.name, product_id=product.id, quantity=1,
                                       name=category.name, note='No salt')
        api = self.env['moonlight.print.batch'].with_user(cashier)

        def claim():
            order.last_order_preparation_change = json.dumps({'lines': rows})
            return api.claim(order.id, self.pos_session.id, rows)

        def confirm(job, ok="submitted"):
            self.assertTrue(api.finish(job['id'], job['token'], ok))

        job = claim()
        self.assertEqual(set(job['payload']['pages']), {'KITCHEN', 'BARISTA'})
        with self.assertRaises(UserError):
            claim()
        confirm(job, False)
        retry = claim()
        self.assertEqual(retry['payload'], job['payload'])
        confirm(retry, 'KITCHEN')
        missing = claim()
        self.assertEqual(list(missing['payload']['pages']), ['BARISTA'])
        confirm(missing)
        confirm(missing)  # acknowledgement retry must not cause a fresh print
        self.assertEqual(api.sudo().browse(missing['id']).status, 'submitted')
        self.assertFalse(claim())
        rows['Tea']['quantity'] = 3
        more = claim()
        self.assertEqual(more['payload']['pages']['BARISTA'][0]['qty'], 2)
        confirm(more)
        batch = api.browse(more['id'])
        with self.assertRaises(AccessError):
            batch.action_admin_print('copy')
        approver = new_test_user(self.env, login='print_admin', groups='base.group_system,point_of_sale.group_pos_manager',
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        admin = batch.with_user(approver)
        copy = admin.action_admin_print('copy')
        self.assertTrue(copy['payload']['reprint'])
        self.assertTrue(admin.finish(copy['id'], copy['token'], 'submitted'))
        order.state = 'cancel'
        with self.assertRaises(AccessError):
            batch.action_admin_print('cancel')
        review = admin.action_admin_print('cancel')
        with self.assertRaises(UserError):
            admin.action_admin_print('cancel', 'stale')
        cancel = admin.action_admin_print('cancel', review['review'])
        self.assertTrue(cancel['payload']['pages']['KITCHEN'][0]['cancel'])
        self.assertTrue(admin.finish(cancel['id'], cancel['token'], 'submitted'))
        self.assertFalse(admin.action_admin_print('cancel'))

