from odoo import Command, models
from odoo.exceptions import UserError


class Register(models.Model):
    _inherit = 'pos.config'

    def _moonlight_setup(self):
        """Explicit one-time configuration, only for the selected register."""
        self.ensure_one()
        self._check_pos_manager_access()
        env = self.env
        for group in ('product.group_product_variant', 'product.group_product_pricelist',
                      'point_of_sale.group_pos_preset'):
            env.ref('base.group_user')._apply_group(env.ref(group))
        parent = env.ref('point_of_sale.pos_menu_products_configuration')
        action = env.ref('product.attribute_action')
        if not env['ir.ui.menu'].search_count([('parent_id', '=', parent.id),
                                               ('action', '=', f'{action._name},{action.id}')]):
            env['ir.ui.menu'].create(dict(name='Attributes', parent_id=parent.id,
                action=f'{action._name},{action.id}', sequence=10,
                group_ids=[Command.link(env.ref('product.group_product_variant').id)]))
        dine = env.ref('moonlight_workspace.dine')
        takeaway = env.ref('moonlight_workspace.takeaway')
        if self.use_presets and self.default_preset_id != dine:
            raise UserError('Existing presets require review.')
        if self.use_pricelist and self.pricelist_id:
            price = self.pricelist_id
        else:
            price = env['product.pricelist'].search([
                ('company_id', '=', self.company_id.id), ('currency_id', '=', self.currency_id.id),
                ('item_ids', '=', False)], limit=1)
            if not price:
                price = env['product.pricelist'].create(dict(name='Moonlight · Standard',
                    company_id=self.company_id.id, currency_id=self.currency_id.id))
        self.write(dict(use_presets=True, default_preset_id=dine.id,
                        available_preset_ids=[Command.set([dine.id, takeaway.id])],
                        use_pricelist=True, pricelist_id=price.id,
                        available_pricelist_ids=[Command.link(price.id)]))
        return price


class Online(models.Model):
    _inherit = 'moonlight.online'

    def _online_preset(self, config, takeaway):
        if config.use_presets:
            preset = self.env.ref('moonlight_workspace.takeaway' if takeaway else 'moonlight_workspace.dine')
            if preset in config.available_preset_ids:
                return preset.id
        return super()._online_preset(config, takeaway)
