"""Restaurant access is resolved from server state, never a submitted cashier ID."""
import hmac
import secrets
import time
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.http import request

Domain = fields.Domain
ADMIN = 'base.group_system'
KEY = 'moonlight_floor_login'
DENIED = 'Unlock the register with an authorized employee PIN.'


class Employee(models.Model):
    _inherit = 'hr.employee'

    ml_floor_ids = fields.Many2many('restaurant.floor', 'ml_employee_floor_rel',
        'employee_id', 'floor_id', string='Allowed Floors', groups=ADMIN, copy=False)
    ml_all_floors = fields.Boolean('Allow All Floors', groups=ADMIN, copy=False)

    def _ml_check_permissions(self, values):
        if self.env.su or not {'ml_floor_ids','ml_all_floors'}.intersection(values):
            return
        if not self.env.user.has_group(ADMIN):
            raise AccessError('Only administrators can assign floors.')
        if request and request.session.get(KEY):
            login = principal(self.env)
            if not login or not login[1].user_id or not login[1].user_id._has_group(ADMIN):
                raise AccessError('Administrator PIN required.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._ml_check_permissions(vals)
        return super().create(vals_list)

    def write(self, vals):
        self._ml_check_permissions(vals)
        return super().write(vals)

    def _ml_floors(self, config):
        self.ensure_one()
        if not self.active or self.company_id != config.company_id:
            return self.env['restaurant.floor']
        floors = config.floor_ids.filtered('active')
        if self.ml_all_floors or (self.user_id and self.user_id._has_group(ADMIN)):
            return floors
        return floors & self.ml_floor_ids

    @api.model
    def _load_pos_data_read(self, records, config):
        values = super()._load_pos_data_read(records, config)
        if config.module_pos_hr and config.module_pos_restaurant:
            for row in values:
                row.pop('_pin', None)
                row.pop('_barcode', None)
        return values

    def get_barcodes_and_pin_hashed(self):
        if request and request.session.get(KEY):
            return []
        return super().get_barcodes_and_pin_hashed()


def enabled(config):
    return config.module_pos_hr and config.module_pos_restaurant


def backend_allowed(config, staff):
    """An advanced cashier must also be linked to an active Odoo administrator."""
    user = staff.user_id
    return bool(staff in config.advanced_employee_ids and user and user.active
                and user._has_group(ADMIN))


def principal(env):
    """Cookie session plus a per-login nonce. Invalidate stale tabs on switches."""
    if not request:
        return None
    grant = request.session.get(KEY)
    token = request.httprequest.headers.get('X-Moonlight-Floor', '')
    if not grant or grant.get('uid') != env.uid or not token or token != grant.get('token'):
        return None
    session = env['pos.session'].sudo().browse(grant['session']).exists()
    if not session or session.state not in ('opening_control', 'opened') or session.company_id != env.company:
        return None
    config = session.config_id
    if not enabled(config):
        return None
    staff = env['hr.employee'].sudo().search(Domain(config._employee_domain(env.uid)) &
        Domain('id', '=', grant['employee']), limit=1)
    if not staff or not staff.pin:
        return None
    floors = staff._ml_floors(config)
    if not floors:
        return None
    return session, staff, floors


def scope(env):
    if env.su:
        return None
    login = principal(env)
    if login:
        return login[2].ids
    if request and (request.session.get(KEY) or request.httprequest.headers.get('X-Moonlight-Floor')):
        return []
    if env.user.has_group(ADMIN) or not env.user.has_group('point_of_sale.group_pos_user'):
        return None
    emp = env.user.sudo().employee_id
    if not emp or not emp.active or emp.company_id != env.company:
        return []
    return None if emp.ml_all_floors else emp.ml_floor_ids.filtered('active').ids


PATHS = {
    'restaurant.floor': 'id', 'restaurant.table': 'floor_id',
    'pos.order': 'table_id.floor_id', 'pos.order.line': 'order_id.table_id.floor_id',
    'pos.payment': 'pos_order_id.table_id.floor_id',
    'restaurant.order.course': 'order_id.table_id.floor_id',
    'moonlight.print.batch': 'order_id.table_id.floor_id',
    'moonlight.kitchen.progress': 'order_id.table_id.floor_id',
}


def restrict(env, model):
    ids = scope(env)
    if ids is None:
        return Domain.TRUE
    path = PATHS[model]
    allowed = Domain(path,'in',ids)
    if model.startswith('restaurant.') and model != 'restaurant.order.course':
        return allowed
    # Preserve native non-table sales. No unassigned cashier can sync via POS.
    return allowed | Domain(path.rsplit('.',1)[0],'=',False)


class Rule(models.Model):
    _inherit = 'ir.rule'

    @api.model
    def _compute_domain(self, model_name, mode='read'):
        # Keep the employee-specific part outside the native uid-based cache.
        domain = super()._compute_domain(model_name, mode)
        if model_name in PATHS and not self.env.su:
            domain = Domain(domain) & restrict(self.env, model_name)
        return domain


class Session(models.Model):
    _inherit = 'pos.session'

    def _ml_register(self):
        self.ensure_one()
        self.check_access('read')
        if not self.env.user.has_group('point_of_sale.group_pos_user') or self.company_id != self.env.company:
            raise AccessError(DENIED)
        return self.sudo().config_id

    def ml_floor_status(self):
        config = self._ml_register()
        if not enabled(config):
            return False
        login = principal(self.env)
        if not login or login[0].id != self.id:
            return {'employee':False,'floors':[], 'backend':False}
        return {'employee':login[1].id, 'floors':sorted(login[2].ids),
                'online':login[1] not in config.minimal_employee_ids,
                'backend':backend_allowed(config, login[1])}

    def ml_floor_exit_backend(self):
        """Leave the POS without closing its register or elevating the web user."""
        config = self._ml_register()
        login = principal(self.env)
        if not login or login[0].id != self.id or not backend_allowed(config, login[1]):
            raise AccessError('Administrator cashier PIN required.')
        if login[1].user_id.id == self.env.uid and self.env.user.has_group(ADMIN):
            # The existing web session is already the linked administrator. Remove
            # its POS-only scope after synchronizing orders, not while a waiter is active.
            request.session.pop(KEY, None)
            return {'reauthenticate': False}
        # A POS PIN cannot authenticate as a different Odoo user. Keep the POS
        # scope locked until the browser signs out and authenticates normally.
        request.session[KEY] = {'uid': self.env.uid}
        return {'reauthenticate': True}

    def ml_floor_unlock(self, pin, employee_id=False):
        config = self._ml_register()
        if not request or not enabled(config) or self.state not in ('opening_control','opened'):
            raise AccessError(DENIED)
        now = time.time()
        failures = [t for t in request.session.get('ml_pin_errors',[]) if now-t<60]
        if len(failures)>=5:
            raise UserError('Wait one minute before trying another PIN.')
        if not isinstance(pin,str) or not pin.isdigit() or len(pin)>64:
            raise AccessError(DENIED)
        candidates = self.env['hr.employee'].sudo().search(config._employee_domain(self.env.uid))
        staff = candidates.filtered(lambda e: (not employee_id or e.id==employee_id)
            and e.pin and hmac.compare_digest(e.pin.encode(),pin.encode()))
        if len(staff)!=1 or not staff._ml_floors(config):
            request.session['ml_pin_errors'] = failures + [now]
            return False
        request.session['ml_pin_errors'] = []
        token = secrets.token_urlsafe(32)
        request.session[KEY] = dict(uid=self.env.uid,session=self.id,employee=staff.id,token=token)
        return {'employee':staff.id,'token':token}

    def ml_floor_lock(self):
        self._ml_register()
        if request and request.session.get(KEY,{}).get('token') == request.httprequest.headers.get('X-Moonlight-Floor'):
            request.session[KEY] = {'uid':self.env.uid}
        return True

    def load_data(self, models_to_load):
        config = self.sudo().config_id
        if request and enabled(config):
            status = self.ml_floor_status()
            # A locked or stale tab must not erase another tab's newer PIN grant.
            if not status['employee'] and not request.session.get(KEY):
                request.session[KEY] = {'uid':self.env.uid}
            data = super().load_data(models_to_load)
            for row in data.get('pos.config',[]):
                row['floor_ids'] = [i for i in row.get('floor_ids',[]) if i in status['floors']]
            return data
        return super().load_data(models_to_load)


class Order(models.Model):
    _inherit = 'pos.order'

    @api.model
    def _ml_target(self, table_id):
        if not table_id:
            return
        if type(table_id) is not int:
            raise AccessError(DENIED)
        table = self.env['restaurant.table'].browse(table_id).exists()
        if not table:
            raise AccessError(DENIED)
        table.check_access('read')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._ml_target(vals.get('table_id'))
        return super().create(vals_list)

    def write(self, vals):
        if 'table_id' in vals:
            self.check_access('write')
            self._ml_target(vals['table_id'])
        return super().write(vals)

    @api.model
    def _get_open_order(self, order):
        existing = super()._get_open_order(order)
        if existing and existing.uuid != order.get('uuid') and self.env['moonlight.online'].sudo().search_count(
                [('order_id','=',existing.id)]):
            raise UserError('Online order already at this table. Refresh before editing.')
        return existing

    @api.model
    def sync_from_ui(self, orders):
        if request:
            login = principal(self.env)
            for data in orders:
                session = self.env['pos.session'].sudo().browse(data.get('session_id')).exists()
                if not session:
                    raise AccessError(DENIED)
                if enabled(session.config_id) or data.get('table_id') or login:
                    if not login or session != login[0]:
                        raise AccessError(DENIED)
                    self._ml_target(data.get('table_id'))
                    if data.get('employee_id') and data['employee_id'] != login[1].id:
                        prior = self.search([('uuid','=',data.get('uuid'))],limit=1)
                        if not prior or data['employee_id'] != prior.employee_id.id:
                            raise AccessError(DENIED)
            if login:
                self = self.with_context(current_cashier_id=login[1].id)
        return super().sync_from_ui(orders)


class Table(models.Model):
    _inherit = 'restaurant.table'

    def write(self, vals):
        if vals.get('parent_id'):
            self.env['pos.order']._ml_target(vals['parent_id'])
        if vals.get('floor_id'):
            self.env['restaurant.floor'].browse(vals['floor_id']).check_access('read')
        return super().write(vals)


class Kitchen(models.Model):
    _inherit = 'moonlight.kitchen.progress'

    def _scope(self):
        return list(Domain(super()._scope()) & restrict(self.env,'pos.order'))


class Line(models.Model):
    _inherit = 'pos.order.line'

    def write(self, vals):
        if vals.get('order_id'):
            self.env['pos.order'].browse(vals['order_id']).check_access('write')
        return super().write(vals)


class Payment(models.Model):
    _inherit = 'pos.payment'

    def write(self, vals):
        if vals.get('pos_order_id'):
            self.env['pos.order'].browse(vals['pos_order_id']).check_access('write')
        return super().write(vals)


class PrintBatch(models.Model):
    _inherit = 'moonlight.print.batch'

    @api.model
    def history(self, offset=0):
        if scope(self.env) is not None:
            login = principal(self.env)
            if not login or not login[1].user_id or not login[1].user_id._has_group(ADMIN):
                raise AccessError('Administrator access required.')
        return super().history(offset)
