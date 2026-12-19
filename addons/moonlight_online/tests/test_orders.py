import secrets
from odoo import Command
from odoo.tests import tagged
from odoo.exceptions import AccessError, UserError
from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged('post_install','-at_install')
class TestOnline(TestPoSCommon):
    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.pin = str(secrets.randbelow(900000)+100000)
        self.staff = self.env['hr.employee'].sudo().create(dict(name='Demo',pin=self.pin,company_id=self.company.id))
        self.config.sudo().write(dict(module_pos_restaurant=True,module_pos_hr=True,
                               basic_employee_ids=[Command.set(self.staff.ids)]))
        floor = self.env['restaurant.floor'].sudo().create(dict(name='Cafe',pos_config_ids=[Command.link(self.config.id)]))
        self.table = self.env['restaurant.table'].sudo().create(dict(table_number=17,floor_id=floor.id))
        self.menu = self.env.ref('moonlight_menu.settings').sudo()
        self.menu.write(dict(company_id=self.company.id,register_id=self.config.id,enabled=True))
        self.tea = self.create_product('Black tea', self.categ_basic, 2)
        cat = self.env['pos.category'].sudo().create({'name':'Hot drinks'})
        self.tea = self.tea.sudo()
        self.tea.write(dict(available_in_pos=True,pos_categ_ids=[Command.set(cat.ids)],taxes_id=[Command.clear()]))
        self.bank_pm1.sudo().name='Sahal'
        self.open_new_session()
        self.queue = self.env['moonlight.online'].with_company(self.company)
        self.row = self._new('A')

    def _new(self, ref, mode='dine'):
        return self.queue.sudo().create(dict(reference=ref,payload=dict(id=ref,mode=mode,total=400,
            mobile='0000000000',items=[dict(id=self.tea.id,cents=200,quantity=2)])))

    def _decide(self,ref,accept=True):
        return self.queue.decide(self.pos_session.id,ref,self.staff.id,self.pin,accept,self.table.id)

    def test_dine(self):
        self.assertEqual(len(self.queue.inbox(self.pos_session.id)['orders']),1)
        order = self.env['pos.order'].browse(self._decide('A'))
        self.assertEqual(order.table_id,self.table)
        self.assertEqual(order.amount_total,4)
        self.assertEqual(order.state,'draft')
        self.assertEqual(order.lines.qty,2)
        self.assertTrue(order.last_order_preparation_change)
        self.assertNotIn(self.table.id,self.queue._free(self.config).ids)
        self.assertTrue(any(x["id"]==order.id for x in self.env["moonlight.kitchen.progress"].sudo().with_company(self.company).tickets()))
        with self.assertRaises(UserError), self.cr.savepoint():
            self._decide('A')
        other=self._new('B')
        with self.assertRaises(UserError), self.cr.savepoint():
            self._decide('B')
        self._decide('B',False)
        self.assertFalse(other.order_id)

    def test_validation(self):
        failure=self.queue.decide(self.pos_session.id,'A',self.staff.id,'',True,self.table.id)
        self.assertIn('error',failure)
        self.assertEqual(self.row.attempts,1)
        self.tea.list_price=3
        with self.assertRaises(UserError), self.cr.savepoint():
            self._decide('A')
        self.tea.available_in_pos=False
        with self.assertRaises(UserError), self.cr.savepoint():
            self._decide('A')
        self.assertEqual(self.row.status,'pending')

    def test_sahal(self):
        row = self._new('C','takeaway')
        self.menu.sahal_id=self.bank_pm1
        payment=dict(verified=True,method=self.bank_pm1.id,amount='4.00',reference='TEST01')
        def pay(body,ref='C'):
            return self.queue.decide(self.pos_session.id,ref,self.staff.id,self.pin,True,False,body)
        with self.assertRaises(AccessError), self.cr.savepoint():
            pay(payment)
        self.menu.verifier_ids=self.staff
        for invalid in (None,dict(payment,amount='4.01'),dict(payment,verified=False),dict(payment,method=-1)):
            with self.assertRaises(UserError), self.cr.savepoint():
                pay(invalid)
        self.assertFalse(row.order_id)
        paid = self.env['pos.order'].browse(pay(payment))
        self.assertEqual(paid.state,'paid')
        self.assertFalse(paid.table_id)
        self.assertEqual(paid.payment_ids,row.payment_id)
        self.assertEqual(row.payment_id.amount,4)
        self.assertEqual(row.verified_by,self.staff)
        self.assertTrue(row.verified_at)
        self._new('D','takeaway')
        for ref in ('C','D'):
            with self.assertRaises(UserError), self.cr.savepoint():
                pay(payment,ref)
