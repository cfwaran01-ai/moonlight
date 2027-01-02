from datetime import timedelta
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from .snapshot import snapshot


class KitchenProgress(models.Model):
    _name = 'moonlight.kitchen.progress'
    _description = 'Kitchen progress per sent POS order'
    _unique_order = models.Constraint('unique(order_id)', 'One kitchen status per order.')
    order_id = fields.Many2one('pos.order', required=True, ondelete='cascade')
    revision = fields.Char(required=True)
    stage = fields.Selection([('working','Preparing'), ('ready','Ready'), ('done','Served')], required=True)

    def _scope(self):
        if not (self.env.user.has_group('moonlight_kitchen.group_kitchen') or
                self.env.user.has_group('point_of_sale.group_pos_manager')):
            raise AccessError('Kitchen access required')
        return [('company_id','=',self.env.company.id), ('config_id.module_pos_restaurant','=',True),
                ('state','in',['draft','paid','done','invoiced']),
                ('date_order','>=',fields.Datetime.now()-timedelta(hours=24)),
                ('last_order_preparation_change','!=',False)]

    @api.model
    def tickets(self):
        scope = self._scope()
        orders = self.env['pos.order'].sudo().search(scope, order='date_order,id')
        states = {s.order_id.id:s for s in self.sudo().search([('order_id','in',orders.ids)])}
        out = []
        for order in orders:
            data = snapshot(order.last_order_preparation_change)
            if not data:
                continue
            state = states.get(order.id)
            changed = bool(state and state.revision != data['revision'])
            stage = state.stage if state and not changed else 'new'
            if stage != 'done':
                out.append(dict(data, tracked=bool(order.config_id.ml_paper), id=order.id, stage=stage, changed=changed,
                                table=order.table_id.table_number or 'Takeaway',
                                ref=order.ml_ticket_reference or order.pos_reference or order.name))
        return out

    @api.model
    def advance(self, order_id, revision, current):
        scope = self._scope()
        steps = {'new':'working','working':'ready','ready':'done'}
        if type(order_id) is not int or current not in steps:
            raise UserError('Invalid transition')
        order = self.env['pos.order'].sudo().search(scope+[('id','=',order_id)], limit=1)
        if not order:
            raise UserError('Order unavailable')
        self.env.cr.execute('SELECT id FROM pos_order WHERE id=%s FOR UPDATE', (order.id,))
        order.invalidate_recordset()
        data = snapshot(order.last_order_preparation_change)
        state = self.sudo().search([('order_id','=',order.id)],limit=1)
        actual = state.stage if state and state.revision == revision else 'new'
        if not data or revision != data['revision'] or current != actual:
            raise UserError('Order changed. Refresh the kitchen screen.')
        vals = dict(revision=revision, stage=steps[current])
        if state:
            state.write(vals)
        else:
            self.sudo().create(dict(vals,order_id=order.id))
        return True
