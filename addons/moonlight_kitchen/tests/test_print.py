import json
from datetime import datetime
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
            date_order=datetime(2027, 1, 1, 9), amount_total=0, amount_paid=0, amount_tax=0, amount_return=0))
        rows = {}
        for category in categories:
            product = self.create_product(category.name, self.categ_basic, 10)
            product.pos_categ_ids = category
            rows[category.name] = dict(uuid=category.name, product_id=product.id, quantity=1,
                                       name=category.name, note='No salt')
        api = self.env['moonlight.print.batch'].with_user(cashier)

        def claim(retry=False):
            order.last_order_preparation_change = json.dumps({'lines': rows})
            return api.claim(order.id, self.pos_session.id, rows, retry)

        def ack(job, outcome):
            self.assertTrue(api.finish(job['id'], job['token'], outcome))

        def complete(job, operator=api):
            for section in ('KITCHEN', 'BARISTA'):
                if section in job['payload']['pages']:
                    self.assertTrue(operator.finish(job['id'], job['token'], 'submitted:' + section))

        native_reference = order.pos_reference
        self.assertEqual(order.ml_ticket_reference, '27.01.001')
        readback = order.with_user(cashier).read(['ml_ticket_reference', 'pos_reference'])[0]
        self.assertEqual(readback['ml_ticket_reference'], '27.01.001')
        self.assertEqual(readback['pos_reference'], native_reference)
        self.assertIn('ml_ticket_reference', order.with_user(cashier)._load_pos_data_read(
            order.with_user(cashier), self.config)[0])
        job = claim()
        self.assertEqual(job['payload']['order'], '27.01.001')
        self.assertEqual(order.pos_reference, native_reference)
        # Reproduce POS sync resending its stale cached value.
        order.write({'ml_ticket_reference': False})
        self.assertEqual(order.ml_ticket_reference, job['payload']['order'])
        order.write({'ml_ticket_reference': '00.00.999'})
        self.assertEqual(order.ml_ticket_reference, job['payload']['order'])
        self.assertEqual(set(job['payload']['pages']), {'KITCHEN', 'BARISTA'})
        with self.assertRaises(UserError):
            claim()
        with self.assertRaises(UserError):
            api.finish(job['id'], job['token'], 'submitted:BARISTA')
        ack(job, 'failed:KITCHEN')
        retry = claim(True)
        self.assertEqual(retry['payload'], job['payload'])
        ack(retry, 'submitted:KITCHEN')
        ack(retry, 'submitted:KITCHEN')
        self.assertEqual(api.sudo().browse(retry['id']).status, 'pending')
        with self.assertRaises(UserError):
            claim()
        ack(retry, 'failed:BARISTA')
        missing = claim(True)
        self.assertEqual(list(missing['payload']['pages']), ['BARISTA'])
        complete(missing)
        complete(missing)
        self.assertEqual(api.sudo().browse(missing['id']).status, 'submitted')
        # A deliberate unchanged click is a replacement copy, not new preparation.
        replacement = claim()
        self.assertEqual(replacement['payload']['order'], job['payload']['order'])
        self.assertTrue(replacement['payload']['reprint'])
        self.assertEqual(set(replacement['payload']['pages']), {'KITCHEN', 'BARISTA'})
        ack(replacement, 'submitted:KITCHEN')
        ack(replacement, 'failed:BARISTA')
        copy_retry = claim(True)
        self.assertTrue(copy_retry['payload']['reprint'])
        self.assertEqual(list(copy_retry['payload']['pages']), ['BARISTA'])
        complete(copy_retry)
        rows['Tea']['quantity'] = 3
        more = claim()
        self.assertEqual(list(more['payload']['pages']), ['BARISTA'])
        self.assertEqual([(line['qty'], line['previous']) for line in more['payload']['pages']['BARISTA']],
                         [(1, True), (2, False)])
        self.assertEqual(more['payload']['order'], job['payload']['order'])
        self.assertFalse(more['payload']['reprint'])
        complete(more)
        batch = api.browse(more['id'])
        with self.assertRaises(AccessError):
            batch.action_admin_print('copy')
        approver = new_test_user(self.env, login='print_admin', groups='base.group_system,point_of_sale.group_pos_manager',
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        admin = batch.with_user(approver)
        copy = admin.action_admin_print('copy')
        self.assertEqual(copy['payload']['order'], job['payload']['order'])
        self.assertTrue(copy['payload']['reprint'])
        complete(copy, admin)
        order.state = 'cancel'
        with self.assertRaises(AccessError):
            batch.action_admin_print('cancel')
        review = admin.action_admin_print('cancel')
        with self.assertRaises(UserError):
            admin.action_admin_print('cancel', 'stale')
        cancel = admin.action_admin_print('cancel', review['review'])
        self.assertTrue(cancel['payload']['pages']['KITCHEN'][0]['cancel'])
        complete(cancel, admin)
        self.assertFalse(admin.action_admin_print('cancel'))


    def test_monthly_reference(self):
        self.config = self.basic_config
        self.open_new_session()

        def create_order(date):
            return self.env['pos.order'].create(dict(
                session_id=self.pos_session.id, date_order=date,
                amount_total=0, amount_paid=0, amount_tax=0, amount_return=0))

        def number(order):
            order._print_lock()
            return order._ticket_reference()

        january = create_order(datetime(2027, 1, 31, 20, 59, 59))
        february = create_order(datetime(2027, 1, 31, 21))
        another = create_order(datetime(2027, 1, 31, 21, 1))
        self.assertEqual(january.ml_ticket_reference, '27.01.001')
        self.assertEqual(february.ml_ticket_reference, '27.02.001')
        self.assertEqual(another.ml_ticket_reference, '27.02.002')
        self.assertEqual(number(january), '27.01.001')
        self.assertEqual(number(february), '27.02.001')
        self.assertEqual(number(another), '27.02.002')
        self.assertEqual(number(january), '27.01.001')
        self.env.cr.execute(
            "UPDATE moonlight_print_month SET last_number=999 WHERE company_id=%s AND period=%s",
            (self.company.id, '2027-02'))
        self.assertEqual(number(create_order(datetime(2027, 2, 1, 1))), '27.02.1000')
        self.assertEqual(number(another), '27.02.002')

    def test_backfill_existing_orders_and_untrusted_input(self):
        self.config = self.basic_config
        self.open_new_session()
        Order = self.env['pos.order']
        vals = dict(session_id=self.pos_session.id, date_order=datetime(2027, 3, 1, 10),
                    amount_total=0, amount_paid=0, amount_tax=0, amount_return=0)
        old = Order.create(dict(vals, ml_ticket_reference='00.00.001'))
        kept = Order.with_context(default_ml_ticket_reference='00.00.002').create(vals)
        self.assertEqual(old.ml_ticket_reference, '27.03.001')
        self.assertEqual(kept.ml_ticket_reference, '27.03.002')
        original_native = old.pos_reference
        old.flush_recordset(['ml_ticket_reference'])
        self.env.cr.execute("UPDATE pos_order SET ml_ticket_reference=NULL WHERE id=%s", (old.id,))
        old.invalidate_recordset(['ml_ticket_reference'])
        Order._ml_backfill_order_numbers()
        self.assertEqual(old.ml_ticket_reference, '27.03.003')
        self.assertEqual(kept.ml_ticket_reference, '27.03.002')
        self.assertEqual(old.pos_reference, original_native)
        Order._ml_backfill_order_numbers()
        self.assertEqual(old.ml_ticket_reference, '27.03.003')
        new_order = Order.create(vals)
        self.assertEqual(new_order.ml_ticket_reference, '27.03.004')
