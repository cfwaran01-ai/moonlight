import hashlib
import json
import secrets

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from .routing import changes, tickets, partial_baseline, full_pages, with_previous
from .snapshot import notes
from .ticket_number import business_month, short_reference


class Config(models.Model):
    _inherit = 'pos.config'

    ml_paper = fields.Selection([('80', '80 mm'), ('58', '58 mm')], string='Kitchen Print paper')
    ml_food = fields.Many2many('pos.category', 'ml_food_category_rel', string='Kitchen categories')
    ml_drinks = fields.Many2many('pos.category', 'ml_drink_category_rel', string='Barista categories')

    def ml_assign_categories(self):
        self.ensure_one()
        self.check_access("write")
        def categories(names):
            ids = []
            for name in names:
                matches = self.env["pos.category"].search([("name", "=ilike", name)])
                if len(matches) != 1:
                    raise UserError("Select ambiguous or missing categories manually: " + name)
                ids.extend(matches.ids)
            return [fields.Command.set(ids)]
        self.write(dict(ml_food=categories(["Dinner", "Breakfast"]),
                        ml_drinks=categories(["Cold Drinks", "Hot Drinks"])))


    @api.constrains('ml_food', 'ml_drinks', 'ml_paper', 'printer_ids')
    def _check_sections(self):
        for cfg in self:
            if cfg.ml_paper and (cfg.ml_food & cfg.ml_drinks or cfg.printer_ids):
                raise ValidationError('Use distinct sections and disable native preparation printers to prevent duplicates.')


class _ReservedNumber(str):
    """Private marker for a server-side reservation. RPC strings never carry it."""


class Order(models.Model):
    _inherit = 'pos.order'

    ml_print_sequence = fields.Integer(copy=False, readonly=True)
    ml_ticket_reference = fields.Char(string='Order number', copy=False,
                                     readonly=True, index=True)
    _unique_ml_ticket_reference = models.Constraint(
        'unique(company_id, ml_ticket_reference)',
        'The order number must be unique within the company.')

    @api.model_create_multi
    def create(self, vals_list):
        # POS sync sends cached fields, notably False for fields created on the
        # server since the register loaded. Never accept a ticket ID from RPC.
        orders = super().create([
            dict(vals, ml_ticket_reference=(
                str(vals['ml_ticket_reference'])
                if isinstance(vals.get('ml_ticket_reference'), _ReservedNumber) else False))
            for vals in vals_list
        ])
        # Allocate as soon as an order is persisted, not at first printing.
        # New records are already protected by their insert transaction.
        for order in orders.sorted(lambda r: (r.company_id.id, r.date_order, r.id)):
            order._ticket_reference()
        return orders

    def write(self, vals):
        if 'ml_ticket_reference' in vals:
            vals = {key: value for key, value in vals.items() if key != 'ml_ticket_reference'}
        return super().write(vals)

    def _ticket_reference(self):
        self.ensure_one()
        # Private allocator. The caller either just created the order, checked
        # print access, or is the isolated upgrade. Lock before allocation so
        # two callers cannot reserve different references for the same order.
        order = self.sudo()
        if order.ml_ticket_reference:
            return order.ml_ticket_reference
        order.flush_recordset(['ml_ticket_reference'])
        self.env.cr.execute('SELECT ml_ticket_reference FROM pos_order WHERE id=%s FOR UPDATE',
                            (order.id,))
        row = self.env.cr.fetchone()
        if not row:
            raise UserError('Order no longer available.')
        if row[0]:
            order.invalidate_recordset(['ml_ticket_reference'])
            return row[0]
        reference = order._reserve_monthly_number(order.company_id, order.date_order)
        # Only this private allocator may write the number; bypass our
        # client-write guard while preserving the rest of Odoo's ORM hooks.
        super(Order, order).write({'ml_ticket_reference': reference})
        return reference

    @api.model
    def _reserved_menu_number(self, reference):
        return _ReservedNumber(reference)

    @api.model
    def _reserve_monthly_number(self, company, created):
        period = business_month(created or fields.Datetime.now())
        # A unique company/month row serializes different orders, including
        # requests from multiple registers. PostgreSQL detects concurrent
        # repeatable-read conflicts and Odoo retries the transaction.
        self.env.cr.execute(
            '''INSERT INTO moonlight_print_month (company_id, period, last_number)
               VALUES (%s, %s, 1)
               ON CONFLICT (company_id, period) DO UPDATE
               SET last_number = moonlight_print_month.last_number + 1
               RETURNING last_number''',
            (company.id, period))
        return short_reference(period, self.env.cr.fetchone()[0])

    @api.model
    def _ml_backfill_order_numbers(self):
        """Upgrade/install only: preserve every previously assigned reference."""
        for order in self.sudo().search([('ml_ticket_reference', '=', False)],
                                       order='company_id, date_order, id'):
            order._ticket_reference()

    @api.model
    def _load_pos_data_fields(self, config):
        fields_list = super()._load_pos_data_fields(config)
        # [] is Odoo's sentinel meaning all readable fields.
        if fields_list and 'ml_ticket_reference' not in fields_list:
            return [*fields_list, 'ml_ticket_reference']
        return fields_list

    def _print_rows(self):
        self.ensure_one()
        if self.state == 'cancel':
            return {}
        raw = json.loads(self.last_order_preparation_change or '{}')
        lines, products = [], {}
        for line in raw.get('lines', {}).values():
            if line.get('quantity', 0) <= 0:
                continue
            product = self.env['product.product'].browse(line['product_id']).exists()
            if not product or not line.get('uuid'):
                raise UserError('Refresh the order and send it to preparation again.')
            products[line['uuid']] = product.id
            lines.append(dict(id=line['uuid'], product=line['name'], qty=line['quantity'],
                              categories=product.pos_categ_ids.ids,
                              note=notes(line.get('note'), line.get('customer_note'))))
        cfg = self.config_id
        routes = {i: 'KITCHEN' for i in cfg.ml_food.ids}
        routes.update({i: 'BARISTA' for i in cfg.ml_drinks.ids})
        groups = tickets(lines, routes)
        if groups.get('REVIEW'):
            raise UserError('Assign exactly one section for: ' +
                            ', '.join(x['product'] for x in groups['REVIEW']))
        return {section + ':' + x['id']: dict(x, section=section, product_id=products[x['id']])
                for section, items in groups.items() for x in items}

    def _print_lock(self):
        # A concurrent writer must retry its transaction with a fresh snapshot.
        self.env.cr.execute('UPDATE pos_order SET ml_print_sequence=COALESCE(ml_print_sequence,0)+1 WHERE id=%s RETURNING id', (self.id,))
        if not self.env.cr.fetchone():
            raise UserError('Order no longer available.')
        self.invalidate_recordset(['ml_print_sequence', 'ml_ticket_reference'])


class PrintMonth(models.Model):
    _name = 'moonlight.print.month'
    _description = 'Preparation order monthly counter (internal)'
    _log_access = False

    company_id = fields.Many2one('res.company', required=True, ondelete='cascade')
    period = fields.Char(required=True)
    last_number = fields.Integer(required=True)
    _unique_month = models.Constraint(
        'unique(company_id, period)', 'Only one preparation counter per company and month.')


class Batch(models.Model):
    _name = 'moonlight.print.batch'
    _description = 'Kitchen print history'
    _order = 'id desc'
    _rec_name = 'reference'

    order_id = fields.Many2one('pos.order', ondelete='set null', index=True)
    company_id = fields.Many2one('res.company', required=True)
    reference = fields.Char(required=True)
    operator_id = fields.Many2one('res.users', required=True)
    approver_id = fields.Many2one('res.users')
    status = fields.Selection([('pending', 'Check output'), ('submitted', 'Browser request sent'),
                               ('printed', 'Paper confirmed'),
                               ('partial', 'Partially printed'), ('failed', 'Failed')], required=True)
    payload = fields.Json()
    baseline = fields.Json()
    token = fields.Char(groups='base.group_no_one')
    reprint = fields.Boolean()
    delivered = fields.Char()
    confirmed_by = fields.Many2one('res.users')
    confirmed_at = fields.Datetime()

    @api.model
    def _order_for_print(self, oid):
        if type(oid) is not int or not self.env.user.has_group('point_of_sale.group_pos_user'):
            raise AccessError('POS access required.')
        order = self.env['pos.order'].browse(oid).exists()
        if not order or order.company_id != self.env.company or not order.config_id.ml_paper:
            raise UserError('Check the order and Kitchen Print settings.')
        order.check_access('read')
        order._print_lock()
        return order

    @api.model
    def claim(self, oid, session_id, expected, retry=False):
        order = self._order_for_print(oid)
        if order.session_id.id != session_id or order.session_id.state != 'opened' or order.state != 'draft':
            raise UserError('Select a draft in the current open session.')
        raw = json.loads(order.last_order_preparation_change or '{}')
        if expected != raw.get('lines', {}):
            raise UserError('Order changed. Synchronize before printing.')
        return self._prepare(order, 'normal', retry=retry is True)

    def action_admin_print(self, mode, approval=None):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system') or mode not in ('cancel', 'copy', 'recover'):
            raise AccessError('Administrator approval required.')
        if self.sudo().company_id != self.env.company:
            raise AccessError("Wrong company.")
        order = self._order_for_print(self.sudo().order_id.id)
        return self.sudo()._prepare(order, mode, approval)

    def _prepare(self, order, mode, approval=None, retry=False):
        history = self.sudo().search([('order_id', '=', order.id)], limit=1)
        if history and history.status == 'pending':
            if mode != 'recover' or history.id != self.id:
                raise UserError('Check the previous print in Kitchen Print History before retrying.')
            return dict(recover=True, id=history.id, token=history.token, payload=history.payload)
        if mode == 'recover':
            raise UserError('Already resolved.')
        last = self.sudo().search([('order_id', '=', order.id), ('status', 'in', ['submitted', 'printed', 'partial']),
                                   ('reprint', '=', False)], limit=1)
        before = (last.baseline or {}) if last else {}
        copy = mode == 'copy'
        if copy:
            if self.status not in ('printed', 'submitted') or self.reprint:
                raise UserError('Choose an original submitted or confirmed batch.')
            payload = dict(self.payload, order=order._ticket_reference(), reprint=True, sequential=True)
            after = before
        else:
            after = order._print_rows()
            delta = changes(before, after)
            cancel = any(x['cancel'] for rows in delta.values() for x in rows)
            if cancel and mode != 'cancel':
                raise UserError('An administrator must approve reductions in Kitchen Print History.')
            if mode == 'cancel' and not cancel:
                if not delta:
                    return False
                raise UserError('No cancellations awaiting approval.')
            if not delta:
                if not after or mode != 'normal':
                    return False
                # The explicit Kitchen Print action with unchanged quantities is a
                # replacement COPY. It must never advance the preparation baseline.
                copy = True
                pages = full_pages(after)
                if (retry and history and history.reprint and history.status in ('failed', 'partial')
                        and history.operator_id.id == self.env.uid):
                    # A detected failure before invocation is safe to resume;
                    # a station whose dialog was opened must not be sent again.
                    delivered = set((history.delivered or '').split(','))
                    pages = {section: rows for section, rows in history.payload['pages'].items()
                             if section not in delivered}
                after = before
            else:
                pages = with_previous(before, after, delta)
            if not pages:
                return False
            raw = json.loads(order.last_order_preparation_change or '{}')
            payload = dict(pages=pages, table=order.table_id.table_number or 'Takeaway',
                           order=order._ticket_reference(),
                           waiter=order.employee_id.name or order.user_id.name,
                           note=notes(raw.get('internal_note'), raw.get('general_customer_note')),
                           paper=order.config_id.ml_paper, reprint=copy, sequential=True)
        if mode == 'cancel':
            digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
            if not approval:
                return dict(review=digest, payload=payload)
            if digest != approval:
                raise UserError('The cancellation changed. Review it again.')
        token = secrets.token_hex(24)
        batch = self.sudo().create(dict(order_id=order.id, company_id=order.company_id.id,
            reference=payload['order'], operator_id=self.env.uid, status='pending',
            approver_id=self.env.uid if mode == 'cancel' else False,
            payload=payload, baseline=after, token=token, reprint=copy))
        return dict(id=batch.id, token=token, payload=payload)

    @api.model
    def finish(self, bid, token, ok):
        sectional = isinstance(ok, str) and ok in (
            'submitted:KITCHEN', 'submitted:BARISTA', 'failed:KITCHEN', 'failed:BARISTA')
        if (type(bid) is not int or not isinstance(token, str)
                or (type(ok) is not bool and not sectional and ok not in ('KITCHEN', 'BARISTA', 'submitted'))):
            raise AccessError('Invalid acknowledgement.')
        batch = self.sudo().browse(bid).exists()
        if not batch or batch.company_id != self.env.company or not secrets.compare_digest(batch.token, token):
            raise AccessError('Unknown ticket.')
        if batch.operator_id.id != self.env.uid and not self.env.user.has_group('base.group_system'):
            raise AccessError('Only the operator or administrator can confirm.')
        self._order_for_print(batch.order_id.id)
        if sectional:
            if not batch.payload.get('sequential'):
                raise UserError('Refresh POS before printing.')
            action, section = ok.split(':')
            required = [name for name in ('KITCHEN', 'BARISTA') if batch.payload['pages'].get(name)]
            delivered = [name for name in required if name in (batch.delivered or '').split(',')]
            if section not in required:
                raise UserError('Invalid section.')
            if action == 'submitted' and section in delivered:
                return True  # idempotent response-loss retry
            if batch.status != 'pending':
                return (action == 'failed' and batch.status in ('failed', 'partial')
                        and section not in delivered)
            remaining = [name for name in required if name not in delivered]
            if not remaining or section != remaining[0]:
                raise UserError('Print the previous section first.')
            vals = dict(confirmed_by=self.env.uid, confirmed_at=fields.Datetime.now())
            if action == 'submitted':
                delivered.append(section)
                vals.update(delivered=','.join(delivered),
                            status='submitted' if delivered == required else 'pending')
            else:
                vals.update(status='partial' if delivered else 'failed')
                if delivered:
                    prev = self.sudo().search([('order_id', '=', batch.order_id.id),
                        ('status', 'in', ['submitted', 'printed', 'partial']),
                        ('reprint', '=', False)], limit=1)
                    baseline = (prev.baseline or {}) if prev else {}
                    for name in delivered:
                        baseline = partial_baseline(baseline, batch.baseline or {}, name)
                    vals['baseline'] = baseline
            batch.write(vals)
            return True
        if batch.payload.get('sequential') and not self.env.user.has_group('base.group_system'):
            raise AccessError('Administrator review required for uncertain output.')
        target = 'submitted' if ok == 'submitted' else ('printed' if ok else 'failed')
        partial = ok in ('KITCHEN', 'BARISTA')
        if partial:
            if set(batch.payload['pages']) != {'KITCHEN', 'BARISTA'}:
                raise UserError('Invalid section.')
            target = 'partial'
        if batch.status == 'pending':
            vals = dict(status=target, confirmed_by=self.env.uid, confirmed_at=fields.Datetime.now())
            if batch.payload.get('sequential') and not partial:
                vals['delivered'] = ','.join(name for name in ('KITCHEN', 'BARISTA')
                                             if batch.payload['pages'].get(name)) if ok else False
            if partial:
                prev = self.sudo().search([('order_id', '=', batch.order_id.id),
                    ('status', 'in', ['submitted', 'printed', 'partial']), ('reprint', '=', False)], limit=1)
                vals.update(delivered=ok, baseline=partial_baseline(
                    (prev.baseline or {}) if prev else {}, batch.baseline or {}, ok))
            batch.write(vals)
        return batch.status == target and (not partial or batch.delivered == ok)

    @api.model
    def history(self, offset=0):
        if not self.env.user.has_group('base.group_system') or type(offset) is not int or offset < 0:
            raise AccessError('Administrator access required.')
        rows = self.sudo().search([('company_id', '=', self.env.company.id)], offset=offset, limit=50)
        return [dict(id=b.id, ref=b.reference, status=b.status, delivered=b.delivered, copy=b.reprint,
                     operator=b.operator_id.name, approved=b.approver_id.name,
                     date=fields.Datetime.to_string(b.create_date), payload=b.payload)
                for b in rows]




class AccountMove(models.Model):
    _inherit = 'account.move'

    ml_pos_order_numbers = fields.Char(string='POS order numbers',
                                      compute='_compute_ml_pos_order_numbers',
                                      compute_sudo=True)

    @api.depends('pos_order_ids.ml_ticket_reference')
    def _compute_ml_pos_order_numbers(self):
        for move in self:
            # The invoice already links these orders. Do not change its legal
            # number, origin, payment reference or journal entry identifiers.
            linked = move.pos_order_ids.filtered(lambda o: o.company_id == move.company_id)
            move.ml_pos_order_numbers = ', '.join(
                sorted(set(filter(None, linked.mapped('ml_ticket_reference')))))
