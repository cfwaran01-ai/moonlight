import os
from urllib.parse import urlsplit

LIVE_MENU_ORIGIN = 'https://moonlightcafe-api.levelrosemary64.chatgpt.site'

import requests
from odoo import api, fields, models
from odoo.exceptions import UserError


def schedule(env):
    job = env.ref('moonlight_menu.publish', raise_if_not_found=False)
    settings = env.ref('moonlight_menu.settings', raise_if_not_found=False)
    if job and settings and settings.sudo().enabled and not env.cr.precommit.data.get('ml_publish'):
        env.cr.precommit.data['ml_publish'] = True
        job.sudo()._trigger()


class Change(models.AbstractModel):
    _name = 'moonlight.menu.change'
    _description = 'Schedule publication after catalog changes'

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        schedule(self.env)
        return records

    def write(self, vals):
        result = super().write(vals)
        schedule(self.env)
        return result

    def unlink(self):
        result = super().unlink()
        schedule(self.env)
        return result


class Category(models.Model):
    _name = 'pos.category'
    _inherit = ['pos.category', 'moonlight.menu.change']


class Template(models.Model):
    _name = 'product.template'
    _inherit = ['product.template', 'moonlight.menu.change']


class Product(models.Model):
    _name = 'product.product'
    _inherit = ['product.product', 'moonlight.menu.change']


class Log(models.Model):
    _name = 'moonlight.menu.log'
    _description = 'Digital menu publication'
    _order = 'id desc'

    menu_id = fields.Many2one('moonlight.menu')
    result = fields.Char()


class Menu(models.Model):
    _name = 'moonlight.menu'
    _description = 'Digital Menu Integration'

    name = fields.Char(default='Digital Menu Integration')
    enabled = fields.Boolean()
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, required=True)
    excluded_ids = fields.Many2many('pos.category')
    last_success = fields.Datetime(readonly=True)
    history_ids = fields.One2many('moonlight.menu.log', 'menu_id', readonly=True)

    def write(self, vals):
        result = super().write(vals)
        if {'enabled', 'excluded_ids', 'company_id'} & vals.keys():
            schedule(self.env)
        return result

    def _snapshot(self):
        self.ensure_one()
        env = self.with_company(self.company_id).with_context(lang='en_US', active_test=True).env
        if self.company_id.currency_id.name != 'USD':
            raise UserError('This menu requires USD.')
        cats = env['pos.category'].search([], order='sequence,id')
        blocked = set(self.excluded_ids.ids)
        categories = []
        for cat in cats:
            ancestor = cat
            while ancestor and ancestor.id not in blocked:
                ancestor = ancestor.parent_id
            if not ancestor:
                categories.append(dict(id=cat.id, name=cat.name, parent=cat.parent_id.id or None,
                                       sequence=cat.sequence))
        included = {c['id'] for c in categories}
        items = []
        for product in env['product.product'].search([
            ('available_in_pos', '=', True), ('sale_ok', '=', True),
            ('company_id', 'in', [False, self.company_id.id]),
            ('pos_categ_ids', 'in', list(included)),
        ], order='id'):
            ids = sorted(included.intersection(product.pos_categ_ids.ids))
            items.append(dict(id=product.id, name=product.with_context(display_default_code=False).display_name,
                              price=self.company_id.currency_id.round(product.lst_price), categories=ids))
        return dict(categories=categories, items=items)

    @api.model
    def _cron(self):
        settings = self.env.ref('moonlight_menu.settings')
        if settings.enabled:
            settings._publish()

    def action_sync(self):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system') or not self.enabled:
            raise UserError('An administrator must enable synchronization first.')
        self.env.ref('moonlight_menu.publish').sudo()._trigger()
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': 'Sync queued. Refresh history for results.', 'type': 'info'}}

    def _publish(self):
        # Serialize publishers; publish the same committed catalog revision to both menus.
        self.env.cr.execute('SELECT id FROM moonlight_menu WHERE id=%s FOR UPDATE', [self.id])
        log = self.env['moonlight.menu.log'].sudo().create({'menu_id': self.id})
        endpoints = [('test', os.getenv('ML_MENU_ORIGIN', ''), os.getenv('ML_MENU_TOKEN', ''))]
        live_token = os.getenv('ML_MENU_LIVE_TOKEN', '')
        if live_token:
            endpoints.append(('live', LIVE_MENU_ORIGIN, live_token))
        try:
            payload = self._snapshot()
            payload['revision'] = log.id
        except (ValueError, UserError, AttributeError) as exc:
            log.result = 'Publication failed (%s)' % type(exc).__name__
            return
        results = []
        for label, origin, key in endpoints:
            try:
                parsed = urlsplit(origin)
                if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or
                        parsed.path or parsed.query or parsed.fragment or len(key) < 32):
                    results.append('%s: Invalid integration configuration' % label)
                    continue
                response = requests.put(origin + '/api/integration/catalog', json=payload,
                                        headers={'Authorization': 'Bearer ' + key},
                                        timeout=(3, 10), allow_redirects=False)
                if response.status_code == 200 and response.json().get('revision') == log.id:
                    results.append('Published %d products' % len(payload['items']) if label == 'test'
                                   else 'live: Published %d products' % len(payload['items']))
                else:
                    results.append('%s: Publication refused (HTTP %s)' % (label, response.status_code))
            except (ValueError, requests.RequestException, AttributeError) as exc:
                results.append('%s: Publication failed (%s)' % (label, type(exc).__name__))
        if all('Published' in result for result in results):
            self.last_success = fields.Datetime.now()
        log.result = '; '.join(results)
        # Next scheduled reconciliation retries from current data.
