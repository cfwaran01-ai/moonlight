from datetime import datetime, timedelta, timezone
import logging
import os
import re
import uuid
import secrets
from .floors import principal, DENIED

LIVE_MENU_ORIGIN = 'https://moonlightcafe-api.levelrosemary64.chatgpt.site'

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
    claim_owner = fields.Many2one('hr.employee', readonly=True)
    claim_session = fields.Many2one('pos.session', readonly=True)
    claim_until = fields.Datetime(readonly=True)
    claim_key = fields.Char(readonly=True, groups='base.group_system')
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
        endpoints = [('test', os.getenv('ML_MENU_ORIGIN',''), os.getenv('ML_MENU_TOKEN',''))]
        live_token = os.getenv('ML_MENU_LIVE_TOKEN','')
        if live_token:
            endpoints.append(('live', LIVE_MENU_ORIGIN, live_token))
        errors = []
        for label, origin, token in endpoints:
            if not re.fullmatch(r'https://[a-zA-Z0-9.-]+(:[0-9]+)?',origin) or len(token)<32:
                errors.append(label + ': invalid configuration')
                continue
            try:
                self._exchange_source(origin, token, label == 'live')
            except (ValueError, requests.RequestException, AttributeError, KeyError, TypeError) as exc:
                errors.append(label + ': ' + type(exc).__name__)
                _logger.warning('Online %s queue unavailable (%s)', label, type(exc).__name__)
        if errors:
            config.exchange_error = '; '.join(errors)
        elif config.exchange_error or not config.last_exchange or config.last_exchange < fields.Datetime.now()-timedelta(minutes=1):
            config.write(dict(exchange_error=False,last_exchange=fields.Datetime.now()))

    @api.model
    def _exchange_source(self, origin, token, live):
        # Never acknowledge an order against a different source. Each source has its own ID namespace.
        done = self.search([('status','!=','pending'),('acknowledged','=',False),
                            ('reference','=like' if live else 'not like','ML-LIVE-%')],limit=50)
        # Send previously committed reservations only. A retry must never publish
        # the number of a rolled-back transaction.
        waiting = self.search([('status', '=', 'pending'),
                               ('reference', '=like' if live else 'not like', 'ML-LIVE-%')], limit=100)
        numbers = [{'id': row.reference, 'number': row.payload['monthly_number']}
                   for row in waiting | done if row.payload.get('monthly_number')]
        response = requests.post(origin+'/api/integration/orders',
            headers={'Authorization':'Bearer '+token},timeout=(2,5),allow_redirects=False,
            json={'numbers': numbers, 'decisions':[{'id':x.reference,'status':x.status} for x in done]})
        response.raise_for_status()
        data = response.json()
        pending, ack = data.get('pending'), data.get('ack',[])
        if not isinstance(pending,list) or len(pending)>100 or not isinstance(ack,list):
            raise ValueError('Invalid exchange response')
        for item in pending:
            ref = item.get('id') if isinstance(item, dict) else None
            if not isinstance(ref,str) or not 1<=len(ref)<=64 or (live and not re.fullmatch(r'ML-LIVE-[A-F0-9]{32}',ref)) or (not live and ref.startswith('ML-LIVE-')):
                raise ValueError('Invalid order reference')
        done.filtered(lambda r:r.reference in ack).write({'acknowledged':True})
        for item in pending:
            row = self.search([('reference', '=', item['id'])], limit=1)
            if row and (row.status != 'pending' or row.payload.get('monthly_number')):
                continue
            payload = self._numbered_payload(row.payload if row else item)
            if row:
                row.write({'payload': payload})
            else:
                self.create({'reference':item['id'],'payload':payload})

    @api.model
    def _numbered_payload(self, item):
        company = self.env.ref('moonlight_menu.settings').register_id.company_id
        created = fields.Datetime.now()
        stamp = item.get('created')
        if type(stamp) is int and 946684800000 <= stamp <= 4102444800000:
            created = datetime.fromtimestamp(stamp / 1000, timezone.utc)
        number = self.env['pos.order']._reserve_monthly_number(company, created)
        return dict(item, monthly_number=number, monthly_company=company.id)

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
            '|', ('state','not in',('paid','done','invoiced','cancel')),
            '&', ('state','!=','cancel'), ('account_move.payment_state','in',['not_paid','partial'])]).table_id
        return tables - occupied - grouped

    def _display_number(self):
        self.ensure_one()
        if self.payload.get('monthly_number'):
            return self.payload['monthly_number']
        number = self.payload.get('number')
        if type(number) is int and number > 0:
            return f'#{number:04d}'
        # Pre-upgrade orders never received a daily number.
        return 'Order …' + self.reference[-4:]

    @api.model
    def _actor(self, session):
        login = principal(self.env)
        if not login or login[0].id != session.id or login[1] in session.sudo().config_id.minimal_employee_ids:
            raise AccessError(DENIED)
        return login[1], login[2]

    @api.model
    def _locked(self, reference):
        if not isinstance(reference,str) or len(reference)>64:
            raise AccessError('Invalid request')
        self.env.cr.execute("SELECT id FROM moonlight_online WHERE reference=%s AND status='pending' FOR UPDATE", (reference,))
        found = self.env.cr.fetchone()
        if not found:
            raise UserError('Order already handled or missing.')
        row = self.sudo().browse(found[0])
        row.invalidate_recordset()
        return row

    def _held(self):
        return self.claim_until and self.claim_until > fields.Datetime.now()

    def _owns(self, employee, session, key):
        return bool(self._held() and self.claim_owner == employee and self.claim_session == session
                    and key and self.claim_key == key)

    @api.model
    def claim_online(self, session_id, reference):
        session = self._session(session_id)
        employee, _ = self._actor(session)
        row = self._locked(reference)
        if row._held():
            raise UserError('Another waiter is selecting a table.')
        key = secrets.token_urlsafe(32)
        row.write(dict(claim_owner=employee.id, claim_session=session.id, claim_key=key,
                       claim_until=fields.Datetime.now()+timedelta(minutes=2)))
        return key

    @api.model
    def release_online(self, session_id, reference, key):
        session = self._session(session_id)
        employee, _ = self._actor(session)
        row = self._locked(reference)
        if not row._owns(employee,session,key):
            return False
        row.write(dict(claim_owner=False,claim_session=False,claim_key=False,claim_until=False))
        return True

    @api.model
    def inbox(self, session_id, key=False):
        session = self._session(session_id)
        employee, floors = self._actor(session)
        queue = self.sudo()
        self.env.cr.execute("SELECT pg_try_advisory_xact_lock(70812501)")
        if self.env.cr.fetchone()[0]:
            queue._exchange()
        pending = queue.search([('status','=','pending')])
        return {'orders':[dict(row.payload, display_number=row._display_number(),
                               mine=bool(row._owns(employee,session,key))) for row in pending
                          if not row._held() or row._owns(employee,session,key)],
                'tables':[{'id':t.id,'name':t.display_name} for t in self._free(session.sudo().config_id)
                          if t.floor_id in floors]}

    def _methods(self, config):
        method = self.env.ref('moonlight_menu.settings').sudo().sahal_id
        if (method and method in config.payment_method_ids and method.company_id==config.company_id
                and 'sahal' in method.name.lower() and method.type=='bank' and not method.split_transactions):
            return [{'id':method.id,'name':method.name}]
        return []

    @api.model
    def assign_online(self, session_id, reference, employee_id, accept, table_id=False, key=False):
        session = self._session(session_id)
        employee, floors = self._actor(session)
        if type(employee_id)!=int or employee_id!=employee.id or type(accept)!=bool:
            raise AccessError(DENIED)
        row = self._locked(reference)
        if accept:
            if not row._owns(employee,session,key):
                raise UserError('Reservation expired. Accept the order again.')
            if type(table_id)!=int or table_id not in floors.table_ids.ids:
                raise AccessError('Select a table on your assigned floor.')
        elif table_id or row._held():
            raise UserError('This order is reserved or the request is invalid.')
        order = row._accept(session, employee, table_id) if accept else None
        row.write(dict(status='accepted' if accept else 'rejected', claim_key=False, claim_until=False,
                       claim_owner=False,claim_session=False,employee_id=employee.id,
                       decided=fields.Datetime.now(),order_id=order.id if order else False))
        row.flush_recordset()
        self.env.ref('moonlight_online.poll').sudo()._trigger()
        return row.order_id.id

    def _online_preset(self, config, takeaway):
        return config.default_preset_id.id if config.use_presets else False

    def _accept(self, session, employee, table_id):
        data = self.payload
        config = session.sudo().config_id
        if type(table_id) is not int or table_id not in employee._ml_floors(config).table_ids.ids:
            raise UserError('Select an available table on this register.')
        self.env.cr.execute('UPDATE restaurant_table SET active=active WHERE id=%s', (table_id,))
        if table_id not in self._free(config).ids:
            raise UserError('Table unavailable. Select another table.')
        catalog = {str(x['id']): x for x in self.env.ref('moonlight_menu.settings')._snapshot()['items']}
        def note(obj):
            value = obj.get('note') or obj.get('notes') or obj.get('customer_note') or ''
            if not isinstance(value, str):
                raise UserError('Invalid preparation note.')
            return value
        lines = []
        items = data.get('items')
        if not isinstance(items, list) or not 1 <= len(items) <= 50 or type(data.get('total')) is not int:
            raise UserError('Invalid order. Refresh Online Orders.')
        for item in items:
            if not isinstance(item, dict) or type(item.get('quantity')) is not int or not 1 <= item['quantity'] <= 99:
                raise UserError('Invalid product quantity.')
            product = catalog.get(str(item.get('id')))
            if not product or type(item.get('cents')) is not int or round(product['price']*100)!=item['cents']:
                raise UserError('Price or availability changed. Confirm with customer and request a new order.')
            p = self.env['product.product'].browse(product['id'])
            amount = item['quantity']*product['price']
            lines.append(Command.create(dict(product_id=p.id,qty=item['quantity'],price_unit=product['price'],
                price_subtotal=amount,price_subtotal_incl=amount,full_product_name=product['name'],
                customer_note=note(item),
                uuid=str(uuid.uuid4()),tax_ids=[Command.set(p.taxes_id.filtered(lambda t:t.company_id==session.company_id).ids)])))
        reserved = data.get('monthly_number')
        if reserved and data.get('monthly_company') != session.company_id.id:
            raise UserError('The order belongs to another company.')
        number = self.env['pos.order']._reserved_menu_number(reserved) if reserved else False
        ref, tracking = config._get_next_order_refs()
        order = self.env['pos.order'].create(dict(session_id=session.id,company_id=session.company_id.id,
            employee_id=employee.id,user_id=self.env.uid,table_id=table_id or False,lines=lines,
            preset_id=self._online_preset(config, False),
            ml_ticket_reference=number,pos_reference=ref,tracking_number=tracking,uuid=str(uuid.uuid4()),
            pricelist_id=config.pricelist_id.id,amount_tax=0,amount_paid=0,amount_return=0,amount_total=0,
            state='draft',general_customer_note=note(data),floating_order_name='Online '+self._display_number()))
        for line in order.lines:
            line.write(line._compute_amount_line_all())
        order._compute_prices()
        if round(order.amount_total*100)!=data['total']:
            raise UserError('Register total differs from the submitted order. Review taxes and pricing.')
        # Native Kitchen Print must see all new lines as unsent.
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
