from datetime import timedelta
from decimal import Decimal, InvalidOperation
import hmac
import json
import logging
import os
import re
import uuid

import requests
from odoo import api, fields, models, Command
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)


class Settings(models.Model):
    _inherit = 'moonlight.menu'

    exchange_error = fields.Char(readonly=True)
    last_exchange = fields.Datetime(readonly=True)
    sahal_id = fields.Many2one('pos.payment.method', string='Existing Sahal method')
    # Retain old assignments for rollback only. No payment depends on them.
    verifier_ids = fields.Many2many('hr.employee', readonly=True, groups='base.group_system')
    register_id = fields.Many2one('pos.config', string='Online restaurant register',
                                  domain="[('company_id','=',company_id),('module_pos_restaurant','=',True)]")


class Online(models.Model):
    _name = 'moonlight.online'
    _description = 'Online Order Queue'
    _order = 'id'
    _rec_name = 'reference'
    _unique_ref = models.Constraint('UNIQUE(reference)', 'Order already received.')

    # Legacy receipt history stays intact. New payments only link to pos.payment.
    _unique_tx = models.Constraint('UNIQUE(transaction_ref)', 'Sahal receipt already verified.')
    _unique_payment = models.Constraint('UNIQUE(payment_id)', 'Payment already linked.')
    transaction_ref = fields.Char(readonly=True, groups='base.group_system')
    verified_at = fields.Datetime()
    verified_by = fields.Many2one('hr.employee')
    verified_amount = fields.Float(digits=(16,2))
    payment_id = fields.Many2one('pos.payment',ondelete='restrict')
    reference = fields.Char(required=True)
    payload = fields.Json(required=True)
    status = fields.Selection([('pending','Pending'),('accepted','Accepted'),('rejected','Rejected')],
                              default='pending',required=True)
    order_id = fields.Many2one('pos.order', ondelete='restrict')
    employee_id = fields.Many2one('hr.employee')
    decided = fields.Datetime()
    acknowledged = fields.Boolean()
    contact_cleared = fields.Boolean()
    attempts = fields.Integer()
    attempt_time = fields.Datetime()

    @api.model
    def _exchange(self):
        config = self.env.ref('moonlight_menu.settings')
        expired = self.search([('acknowledged','=',True),('decided','<',fields.Datetime.now()-timedelta(days=1)),
                               ('contact_cleared','=',False)],limit=100)
        for row in expired:
            row.write(dict(payload={k:v for k,v in row.payload.items() if k not in ('name','mobile')},contact_cleared=True))
        if not config.enabled or not config.register_id:
            return
        origin = os.getenv('ML_MENU_ORIGIN','')
        token = os.getenv('ML_MENU_TOKEN','')
        if not re.fullmatch(r'https://[a-zA-Z0-9.-]+(:[0-9]+)?',origin) or len(token)<32:
            return
        # Send terminal states only from an independent transaction after acceptance committed.
        done = self.search([('status','!=','pending'),('acknowledged','=',False)],limit=50)
        try:
            response = requests.post(origin+'/api/integration/orders',
                headers={'Authorization':'Bearer '+token},timeout=(2,5),allow_redirects=False,
                json={'decisions':[{'id':x.reference,'status':x.status} for x in done]})
            response.raise_for_status()
            data = response.json()
            if not isinstance(data.get('pending'),list):
                raise ValueError()
        except (ValueError,requests.RequestException,AttributeError) as exc:
            config.exchange_error = type(exc).__name__
            _logger.warning('Online queue unavailable (%s)', type(exc).__name__)
            return
        if config.exchange_error or not config.last_exchange or config.last_exchange < fields.Datetime.now()-timedelta(minutes=1):
            config.write(dict(exchange_error=False,last_exchange=fields.Datetime.now()))
        done.filtered(lambda r:r.reference in data.get('ack',[])).write({'acknowledged':True})
        for item in data['pending']:
            if not self.search_count([('reference','=',item['id'])]):
                self.create({'reference':item['id'],'payload':item})

    @api.model
    def _session(self, session_id):
        if type(session_id)!=int or not self.env.user.has_group('point_of_sale.group_pos_user'):
            raise AccessError('POS user required')
        session = self.env['pos.session'].browse(session_id).exists()
        session.check_access('read')
        menu = self.env.ref('moonlight_menu.settings').sudo()
        if (not session or session.state!='opened' or not menu.enabled or
                menu.register_id!=session.config_id or menu.company_id!=self.env.company or
                not session.config_id.module_pos_restaurant or not session.config_id.module_pos_hr):
            raise AccessError('Use the configured restaurant session with employees enabled.')
        return session

    @api.model
    def _free(self, config):
        tables = config.floor_ids.table_ids.filtered(lambda t:t.active and t.floor_id.active and not t.parent_id)
        grouped = config.floor_ids.table_ids.parent_id
        occupied = self.env['pos.order'].sudo().search([('table_id','in',tables.ids),
            ('state','=','draft')]).table_id
        return tables - occupied - grouped

    @api.model
    def inbox(self, session_id):
        session = self._session(session_id)
        queue = self.sudo()
        # A short lock coalesces simultaneous clients. A cron recovers without a browser.
        self.env.cr.execute("SELECT pg_try_advisory_xact_lock(70812501)")
        if self.env.cr.fetchone()[0]:
            queue._exchange()
        pending = queue.search([('status','=','pending')])
        return {'orders':pending.mapped('payload'),
                'tables':[{'id':t.id,'name':t.display_name} for t in self._free(session.config_id)],
                'methods':self._methods(session.config_id)}

    def _methods(self, config):
        method = self.env.ref('moonlight_menu.settings').sudo().sahal_id
        if (method and method in config.payment_method_ids and method.company_id==config.company_id
                and 'sahal' in method.name.lower() and method.type=='bank' and not method.split_transactions):
            return [{'id':method.id,'name':method.name}]
        return []

    def _settle(self, order, payment):
        methods = self._methods(order.config_id)
        if (not methods or not isinstance(payment, dict)
                or type(payment.get('method')) is not int or methods[0]['id'] != payment['method']):
            raise UserError('Select the configured Sahal payment method.')
        if self.payment_id or order.payment_ids or order.state != 'draft':
            raise UserError('Order already paid or closed.')
        try:
            amount = Decimal(str(payment.get('amount')))
        except InvalidOperation:
            raise UserError('Enter the amount received.')
        if not amount.is_finite() or amount<=0 or amount!=Decimal(self.payload['total'])/100:
            raise UserError('Payment must equal the submitted total.')
        now = fields.Datetime.now()
        order.add_payment(dict(pos_order_id=order.id,payment_method_id=payment['method'],
                               amount=order.amount_total,payment_date=now))
        order._process_saved_order(False)
        if order.state not in ('paid','done','invoiced') or len(order.payment_ids)!=1:
            raise UserError('Could not settle order.')
        self.payment_id = order.payment_ids

    @api.model
    def pay_takeaway(self, session_id, reference, employee_id, payment):
        return self._decide(session_id, reference, employee_id, None, True, False, payment)

    @api.model
    def decide(self, session_id, reference, employee_id, pin, accept, table_id=False):
        return self._decide(session_id, reference, employee_id, pin, accept, table_id, None)

    def _decide(self, session_id, reference, employee_id, pin, accept, table_id, payment):
        session = self._session(session_id)
        config = session.config_id
        if type(employee_id)!=int or type(accept)!=bool:
            raise AccessError('Invalid employee')
        if not isinstance(reference,str) or len(reference)>64:
            raise AccessError('Invalid request')
        row = self.sudo().search([('reference','=',reference)],limit=1)
        if not row or row.status!='pending':
            raise UserError('Order already handled or missing.')
        employee = self.env['hr.employee'].sudo().search(fields.Domain(config._employee_domain(self.env.uid)) &
                     fields.Domain('id','=',employee_id), limit=1)
        if not employee or employee in config.minimal_employee_ids or employee.company_id != config.company_id:
            raise AccessError('Employee not authorized for this register.')
        # Only the stored order type can select the payment path.
        if accept and row.payload['mode'] == 'takeaway':
            if payment is None or table_id:
                raise UserError('Select a payment method for this takeaway.')
        else:
            if payment is not None or not isinstance(pin, str) or len(pin) > 64:
                raise AccessError('Invalid order action.')
            now = fields.Datetime.now()
            recent = row.attempt_time and row.attempt_time > now-timedelta(minutes=1)
            if recent and row.attempts >= 5:
                return {'error':'Too many incorrect PINs. Wait a minute.'}
            if not employee.pin or not hmac.compare_digest(employee.pin.encode(), pin.encode()):
                row.write(dict(attempts=row.attempts+1 if recent else 1,attempt_time=now))
                return {'error':'Check employee permissions and PIN.'}
        # Concurrent decisions conflict here, before creating POS or payment records.
        row.write({'status':'accepted' if accept else 'rejected','employee_id':employee.id,
                   'decided':fields.Datetime.now()})
        row.flush_recordset()
        if accept:
            order = row._accept(session,employee,table_id,payment)
            row.order_id=order
        self.env.ref('moonlight_online.poll').sudo()._trigger()
        return row.order_id.id

    def _online_preset(self, config, takeaway):
        return config.default_preset_id.id if config.use_presets else False

    def _accept(self,session,employee,table_id,payment):
        data = self.payload
        takeaway = data['mode']=='takeaway'
        config = session.config_id
        if takeaway:
            if table_id or not data.get('mobile'):
                raise UserError('Takeaway requires a phone and no table.')
        else:
            if type(table_id)!=int:
                raise UserError('Select an available table.')
            self.env.cr.execute('UPDATE restaurant_table SET active=active WHERE id=%s',(table_id,))
            if table_id not in self._free(config).ids:
                raise UserError('Table unavailable. Refresh the floor.')
        catalog = {x['id']:x for x in self.env.ref('moonlight_menu.settings')._snapshot()['items']}
        lines = []
        for item in data['items']:
            product = catalog.get(item['id'])
            if not product or round(product['price']*100)!=item['cents']:
                raise UserError('Price or availability changed. Confirm with customer and request a new order.')
            p = self.env['product.product'].browse(item['id'])
            amount = item['quantity']*product['price']
            lines.append(Command.create(dict(product_id=p.id,qty=item['quantity'],price_unit=product['price'],
                price_subtotal=amount,price_subtotal_incl=amount,full_product_name=product['name'],
                uuid=str(uuid.uuid4()),tax_ids=[Command.set(p.taxes_id.filtered(lambda t:t.company_id==session.company_id).ids)])))
        ref, tracking = config._get_next_order_refs()
        order = self.env['pos.order'].create(dict(session_id=session.id,company_id=session.company_id.id,
            employee_id=employee.id,user_id=self.env.uid,table_id=table_id or False,lines=lines,
            preset_id=self._online_preset(config, takeaway),
            pos_reference=ref,tracking_number=tracking,uuid=str(uuid.uuid4()),
            pricelist_id=config.pricelist_id.id,amount_tax=0,amount_paid=0,amount_return=0,amount_total=0,
            state='draft',floating_order_name=('Takeaway ' if takeaway else 'Online ')+self.reference))
        for line in order.lines:
            line.write(line._compute_amount_line_all())
        order._compute_prices()
        if round(order.amount_total*100)!=data['total']:
            raise UserError('Register total differs from the submitted order. Review taxes and pricing.')
        change = {'lines':{l.uuid:dict(uuid=l.uuid,product_id=l.product_id.id,name=l.full_product_name,
                     basic_name=l.product_id.name,display_name=l.full_product_name,quantity=l.qty,note='',customer_note='')
                     for l in order.lines},'metadata':{'serverDate':fields.Datetime.to_string(fields.Datetime.now())},'internal_note':'','general_customer_note':''}
        order.last_order_preparation_change=json.dumps(change)
        if takeaway:
            self._settle(order,payment)
        return order


class PosOrder(models.Model):
    _inherit = 'pos.order'

    @api.model
    def _guard_online_tables(self, table_ids, exclude=()):
        # Coordinate native table writes with online claims. Only block a second
        # draft when an accepted online ticket still occupies that table.
        for table_id in sorted(set(filter(None, table_ids))):
            self.env.cr.execute('UPDATE restaurant_table SET active=active WHERE id=%s', (table_id,))
            if self.env['moonlight.online'].sudo().search_count([
                ('order_id.table_id','=',table_id), ('order_id.state','=','draft'),
                ('order_id','not in',list(exclude)),
            ]):
                raise UserError('An online order occupies this table. Refresh the floor.')

    @api.model_create_multi
    def create(self, vals_list):
        self._guard_online_tables([v.get('table_id') for v in vals_list if v.get('state','draft')=='draft'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('table_id') and any(o.table_id.id!=vals['table_id'] for o in self):
            self._guard_online_tables([vals['table_id']], self.ids)
        return super().write(vals)
