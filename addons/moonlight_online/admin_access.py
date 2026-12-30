"""One-time, explicitly authorized role update for the existing Moonlight login."""
import logging

from odoo import Command

_logger = logging.getLogger(__name__)

ADMIN_GROUPS = (
    'base.group_user',
    'base.group_system',
    'base.group_erp_manager',
    'point_of_sale.group_pos_manager',
    'account.group_account_manager',
    'hr.group_hr_manager',
    'stock.group_stock_manager',
    'purchase.group_purchase_manager',
    'sales_team.group_sale_manager',
    'moonlight_kitchen.group_kitchen',
)


def grant_moonlight_admin(env):
    """Grant only the existing internal login; never create or reset credentials."""
    users = env['res.users'].sudo().search([
        ('login', '=ilike', 'moonlight'), ('active', '=', True), ('share', '=', False),
    ])
    if len(users) != 1:
        _logger.warning('Moonlight admin grant skipped: expected one active internal login moonlight')
        return False
    user = users
    # Sales is installed by Moonlight Workspace; skip only that optional
    # group on a lean Codespace without the Sales application.
    groups = [env.ref(xmlid).id for xmlid in ADMIN_GROUPS
              if xmlid != 'sales_team.group_sale_manager'
              or env.ref(xmlid, raise_if_not_found=False)]
    user.write({'group_ids': [Command.link(group) for group in groups]})
    employees = env['hr.employee'].sudo().search([
        ('user_id', '=', user.id), ('company_id', 'in', user.company_ids.ids),
    ])
    employees.write({'ml_all_floors': True})
    # Upgrade the authorized linked employee only. Preserve every other role.
    register = env.ref('moonlight_menu.settings').sudo().register_id
    staff = employees.filtered(lambda e: e.company_id == register.company_id)
    if register and register.active and staff:
        register.sudo().write({
            'advanced_employee_ids': [Command.link(e.id) for e in staff],
            'basic_employee_ids': [Command.unlink(e.id) for e in staff],
            'minimal_employee_ids': [Command.unlink(e.id) for e in staff],
        })
    else:
        _logger.warning('Moonlight administrator granted; no linked employee on active menu register')
    _logger.info('Moonlight administrator access applied; linked employees: %s', len(employees))
    return True
