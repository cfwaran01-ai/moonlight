from unittest.mock import patch
import json
import secrets
from odoo import Command, fields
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
        self.staff.ml_floor_ids = [Command.set(floor.ids)]
        self.floor = floor
        self.table = self.env['restaurant.table'].sudo().create(dict(table_number=17,floor_id=floor.id))
        self.menu = self.env.ref('moonlight_menu.settings').sudo()
        self.menu.write(dict(company_id=self.company.id,register_id=self.config.id,enabled=True))
        self.tea = self.create_product('Black tea', self.categ_basic, 2)
        cat = self.env['pos.category'].sudo().create({'name':'Hot drinks'})
        self.tea = self.tea.sudo()
        self.tea.write(dict(available_in_pos=True,pos_categ_ids=[Command.set(cat.ids)],taxes_id=[Command.clear()]))
        self.bank_pm1.sudo().name='Sahal'
        self.meal_cat = self.env['pos.category'].sudo().create({'name':'Test Dinner'})
        self.config.sudo().write(dict(ml_paper='80', ml_food=[Command.set(self.meal_cat.ids)],
                                      ml_drinks=[Command.set(cat.ids)]))
        self.open_new_session()
        self.pos_session.sudo().employee_id = self.staff
        self.workspace = hasattr(self.config, '_moonlight_setup')
        if self.workspace:
            self.config.sudo()._moonlight_setup()
        self.queue = self.env['moonlight.online'].with_company(self.company)
        auth = patch('odoo.addons.moonlight_online.orders.principal',
                     return_value=(self.pos_session,self.staff,self.floor))
        self.actor = auth.start()
        self.addCleanup(auth.stop)
        self.row = self._new('A')

    def _new(self, ref, mode='dine'):
        return self.queue.sudo().create(dict(reference=ref,payload=dict(id=ref,mode=mode,total=400,
            mobile='0000000000',items=[dict(id=self.tea.id,cents=200,quantity=2)])))

    def _decide(self,ref,accept=True):
        key = self.queue.claim_online(self.pos_session.id,ref) if accept else False
        return self.queue.assign_online(self.pos_session.id,ref,self.staff.id,accept,self.table.id if accept else False,key)

    def test_live_exchange_replays_the_committed_number(self):
        ref = 'ML-LIVE-' + 'A' * 32
        item = dict(self.row.payload, id=ref, created=1798837200000,
                    monthly_number='00.00.999')
        queue = self.queue.sudo()
        with patch('odoo.addons.moonlight_online.orders.requests.post') as post:
            post.return_value.json.return_value = {'pending': [item], 'ack': []}
            queue._exchange_source('https://example.invalid', 'test', True)
            row = queue.search([('reference', '=', ref)])
            number = row._display_number()
            self.assertTrue(number.startswith('27.01.'))
            queue._exchange_source('https://example.invalid', 'test', True)
            self.assertIn({'id': ref, 'number': number}, post.call_args.kwargs['json']['numbers'])
            self.assertEqual(row._display_number(), number)

    def test_reserved_number_survives_acceptance(self):
        reserve = self.env['pos.order']._reserve_monthly_number
        number = reserve(self.company, self.row.create_date)
        self.row.payload = dict(self.row.payload, monthly_number=number, monthly_company=self.company.id)
        self.assertEqual(self.row._display_number(), number)
        order = self.env['pos.order'].browse(self._decide('A'))
        self.assertEqual(order.ml_ticket_reference, number)
        self.assertEqual(order._ticket_reference(), number)
        self.assertNotEqual(order.pos_reference, number)
        self.assertEqual(self.row.reference, 'A')

    def test_dine(self):
        self.row.payload = dict(self.row.payload, number=42)
        inbox = self.queue.inbox(self.pos_session.id)['orders']
        self.assertEqual(len(inbox),1)
        self.assertEqual(inbox[0]['display_number'], '#0042')
        self.assertEqual(inbox[0]['id'], 'A')
        order = self.env['pos.order'].browse(self._decide('A'))
        self.assertEqual(order.floating_order_name, 'Online #0042')
        self.assertEqual(self.row.reference, 'A')
        if self.workspace:
            self.assertEqual(order.preset_id, self.env.ref('moonlight_workspace.dine'))
        self.assertEqual(order.table_id,self.table)
        self.assertEqual(order.amount_total,4)
        self.assertEqual(order.state,'draft')
        self.assertEqual(order.lines.qty,2)
        self.assertFalse(order.last_order_preparation_change)
        self.assertNotIn(self.table.id,self.queue._free(self.config).ids)
        self.assertFalse(any(x["id"]==order.id for x in self.env["moonlight.kitchen.progress"].sudo().with_company(self.company).tickets()))
        with self.assertRaises(UserError), self.cr.savepoint():
            self._decide('A')
        other=self._new('B')
        with self.assertRaises(UserError), self.cr.savepoint():
            self._decide('B')
        self._decide('B',False)
        self.assertFalse(other.order_id)

    def test_validation(self):
        with self.assertRaises(AccessError):
            self.queue.assign_online(self.pos_session.id,'A',-1,True,self.table.id)
        with self.assertRaises(UserError):
            self.queue.assign_online(self.pos_session.id,'A',self.staff.id,True)
        self.tea.list_price=3
        with self.assertRaises(UserError), self.cr.savepoint():
            self._decide('A')
        self.tea.available_in_pos=False
        with self.assertRaises(UserError), self.cr.savepoint():
            self._decide('A')
        self.assertEqual(self.row.status,'pending')

    def test_takeaway_uses_normal_draft(self):
        row = self._new('C','takeaway')
        payload = dict(row.payload, note='No sugar')
        payload['items'][0].update(id=str(self.tea.id), note='Extra hot')
        row.payload = payload
        with self.assertRaises(UserError):
            self.queue.assign_online(self.pos_session.id,'C',self.staff.id,True)
        self.assertFalse(row.order_id)
        self.assertNotIn('methods',self.queue.inbox(self.pos_session.id))
        self._decide('C')
        order = row.order_id
        self.assertEqual(order.state, 'draft')
        self.assertEqual(order.employee_id, self.staff)
        self.assertEqual(order.table_id, self.table)
        self.assertEqual(order.lines.customer_note, 'Extra hot')
        self.assertEqual(order.general_customer_note, 'No sugar')
        self.assertFalse(order.payment_ids)
        self.assertFalse(order.last_order_preparation_change)
        self.assertEqual(row.status, 'accepted')
        self.assertEqual(row.employee_id, self.staff)
        self.assertTrue(row.decided)
        with self.assertRaises(UserError):
            self._decide('C')

    def test_reject(self):
        self._decide('A',False)
        self.assertEqual(self.row.status,'rejected')
        self.assertEqual(self.row.employee_id,self.staff)
        self.assertTrue(self.row.decided)
        self.assertFalse(self.row.order_id)

    def test_regular_sahal(self):
        order = self.env['pos.order'].browse(self._decide('A'))
        order.add_payment(dict(pos_order_id=order.id, payment_method_id=self.bank_pm1.id,
                               amount=order.amount_total, payment_date=fields.Datetime.now()))
        order._process_saved_order(False)
        self.assertEqual(order.state, 'paid')
        self.assertEqual(order.payment_ids.payment_method_id, self.bank_pm1)
        self.assertEqual(order.amount_paid, 4)

        self.assertIn(self.table.id,self.queue._free(self.config).ids)

    def test_print_after_manual_addition(self):
        order = self.env['pos.order'].browse(self._decide('A'))
        self.assertFalse(order.last_order_preparation_change)
        meal = self.create_product('Test Dinner', self.categ_basic, 3)
        meal.sudo().write(dict(pos_categ_ids=[Command.set(self.meal_cat.ids)], taxes_id=[Command.clear()]))
        order.write({'lines':[Command.create(dict(product_id=meal.id, qty=1, price_unit=3,
            full_product_name=meal.name, price_subtotal=3, price_subtotal_incl=3,
            tax_ids=[Command.clear()], customer_note='No salt'))]})
        order._compute_prices()
        self.assertEqual(order.amount_total,7)
        self.assertFalse(order.payment_ids)
        rows = {l.uuid:dict(uuid=l.uuid,product_id=l.product_id.id,quantity=l.qty,
                            name=l.full_product_name,customer_note=l.customer_note) for l in order.lines}
        order.last_order_preparation_change=json.dumps({'lines':rows})
        batches=self.env['moonlight.print.batch'].with_company(self.company)
        job=batches.claim(order.id,self.pos_session.id,rows)
        self.assertEqual(job['payload']['table'],17)
        self.assertEqual(job['payload']['waiter'],self.staff.name)
        pages=job['payload']['pages']
        self.assertEqual(set(pages),{'KITCHEN','BARISTA'})
        self.assertEqual(pages['KITCHEN'][0]['note'],'No salt')
        self.assertEqual(pages['BARISTA'][0]['qty'],2)
        for section in ('KITCHEN', 'BARISTA'):
            self.assertTrue(batches.finish(job['id'], job['token'], 'submitted:' + section))
        original = batches.sudo().browse(job['id'])
        before = original.baseline
        copy = batches.claim(order.id, self.pos_session.id, rows)
        self.assertTrue(copy['payload']['reprint'])
        self.assertEqual(copy['payload']['pages']['BARISTA'][0]['qty'], 2)
        for section in ('KITCHEN', 'BARISTA'):
            self.assertTrue(batches.finish(copy['id'], copy['token'], 'submitted:' + section))
        self.assertEqual(original.baseline, before)
        self.assertTrue(batches.sudo().browse(copy['id']).reprint)
        # An item added after a replacement copy is still an ordinary delta.
        dinner = next(row for row in rows.values() if row['product_id'] == meal.id)
        dinner['quantity'] = 2
        order.last_order_preparation_change = json.dumps({'lines': rows})
        updated = batches.claim(order.id, self.pos_session.id, rows)
        self.assertFalse(updated['payload']['reprint'])
        self.assertEqual(list(updated['payload']['pages']), ['KITCHEN'])
        self.assertEqual([(x['qty'], x['previous']) for x in updated['payload']['pages']['KITCHEN']],
                         [(1, True), (1, False)])
        self.assertTrue(batches.finish(updated['id'], updated['token'], 'submitted:KITCHEN'))

    def test_floor_access_and_claim(self):
        other = self.env['restaurant.floor'].sudo().create(dict(name='Other',pos_config_ids=[Command.link(self.config.id)]))
        table = self.env['restaurant.table'].sudo().create(dict(table_number=10,floor_id=other.id))
        config = self.config.sudo()
        self.assertEqual(self.staff._ml_floors(config),self.floor)
        self.staff.ml_floor_ids = [Command.clear()]
        self.assertFalse(self.staff._ml_floors(config))
        self.staff.ml_floor_ids = [Command.set((other|self.floor).ids)]
        self.assertEqual(set(self.staff._ml_floors(config).ids),{other.id,self.floor.id})
        self.staff.ml_all_floors = True
        self.assertEqual(self.staff._ml_floors(config),config.floor_ids)
        self.staff.write(dict(ml_all_floors=False,ml_floor_ids=[Command.set(self.floor.ids)]))
        sid = self.pos_session.id
        key = self.queue.claim_online(sid,'A')
        with self.assertRaises(UserError):
            self.queue.claim_online(sid,'A')
        with self.assertRaises(AccessError):
            self.queue.assign_online(sid,'A',self.staff.id,True,table.id,key)
        second = self.env['hr.employee'].sudo().create(dict(name='Other waiter',company_id=self.company.id))
        self.actor.return_value = (self.pos_session,second,other)
        self.assertFalse(self.queue.release_online(sid,'A',key))
        with self.assertRaises(UserError):
            self.queue.claim_online(sid,'A')
        self.actor.return_value = (self.pos_session,self.staff,self.floor)
        self.assertTrue(self.queue.release_online(sid,'A',key))
        self.assertNotEqual(key,self.queue.claim_online(sid,'A'))
        with self.assertRaises(UserError):
            self.queue.assign_online(sid,'A',self.staff.id,True,self.table.id,key)
        self.row.claim_until = fields.Datetime.subtract(fields.Datetime.now(),minutes=1)
        self.assertTrue(self._decide('A'))

    def test_pin_switch_and_orm_rules(self):
        from types import SimpleNamespace
        second_floor = self.env['restaurant.floor'].sudo().create(dict(name='Nimcaan',pos_config_ids=[Command.link(self.config.id)]))
        second_table = self.env['restaurant.table'].sudo().create(dict(table_number=22,floor_id=second_floor.id))
        second = self.env['hr.employee'].sudo().create(dict(name='Nimcaan',company_id=self.company.id,
            pin='307827',ml_floor_ids=[Command.link(second_floor.id)]))
        self.config.sudo().basic_employee_ids = [Command.link(second.id)]
        self.staff.name = 'Khadar'
        headers = {}
        mock = SimpleNamespace(session={},httprequest=SimpleNamespace(headers=headers))
        admin = self.env.ref('base.user_admin')
        admin.sudo().company_ids = [Command.link(self.company.id)]
        session = self.pos_session.with_user(admin).with_context(allowed_company_ids=[self.company.id])
        with patch('odoo.addons.moonlight_online.floors.request', mock):
            def unlock(staff):
                grant = session.ml_floor_unlock(staff.pin,staff.id)
                headers['X-Moonlight-Floor'] = grant['token']
                return grant['token']
            self.assertFalse(session.ml_floor_unlock('0000',self.staff.id))
            token = unlock(self.staff)
            tables = session.env['restaurant.table']
            domain = [('id','in',[self.table.id,second_table.id])]
            self.assertEqual(tables.search(domain).ids,[self.table.id])
            with self.assertRaises(AccessError):
                session.env['pos.order']._ml_target(second_table.id)
            with self.assertRaises(AccessError):
                session.env['hr.employee'].browse(self.staff.id).write({'ml_all_floors':True})
            unlock(second)
            self.assertEqual(tables.search(domain).ids,[second_table.id])
            second.ml_all_floors = True
            self.assertEqual(set(tables.search(domain).ids),{self.table.id,second_table.id})
            second.write(dict(ml_all_floors=False,ml_floor_ids=[Command.clear()]))
            self.assertFalse(tables.search(domain))
            self.assertFalse(session.ml_floor_unlock(second.pin,second.id))
            headers['X-Moonlight-Floor'] = token
            self.assertFalse(tables.search(domain))


    def test_moonlight_admin_targeted(self):
        from odoo.tests.common import new_test_user
        from odoo.addons.moonlight_online.admin_access import grant_moonlight_admin, ADMIN_GROUPS

        moonlight = new_test_user(self.env, login='moonlight',
            groups='base.group_user,point_of_sale.group_pos_user',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        employee = self.env['hr.employee'].sudo().create(dict(
            name='Moonlight QA', user_id=moonlight.id, company_id=self.company.id,
            pin='852014'))
        other = new_test_user(self.env, login='print_other_staff',
            groups='base.group_user,point_of_sale.group_pos_user',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.staff.user_id = other
        other_groups = other.group_ids.ids
        other_floors = self.staff.ml_floor_ids.ids
        self.assertTrue(grant_moonlight_admin(self.env))
        for xmlid in ADMIN_GROUPS:
            if self.env.ref(xmlid, raise_if_not_found=False):
                self.assertTrue(moonlight.has_group(xmlid), xmlid)
        self.assertTrue(employee.ml_all_floors)
        self.assertEqual(employee._ml_floors(self.config), self.config.floor_ids.filtered('active'))
        self.assertIn(employee, self.config.advanced_employee_ids)
        self.assertEqual(self.staff.ml_floor_ids.ids, other_floors)
        self.assertFalse(self.staff.ml_all_floors)
        self.assertEqual(other.group_ids.ids, other_groups)
        self.assertFalse(other.has_group("base.group_system"))
        self.assertTrue(grant_moonlight_admin(self.env))  # idempotent
        self.assertEqual(moonlight.login, 'moonlight')
