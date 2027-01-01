"""Align the existing administrator's display name with its POS employee."""
import logging

_logger = logging.getLogger(__name__)


def unify_admin_identity(env):
    """Rename only the already-linked administrator, preserving authentication.

    Do not create users, change login/password/PIN, add groups, or reassign
    employees. Skip installations without the exact existing identity.
    """
    user = env.ref('base.user_admin', raise_if_not_found=False)
    if not user:
        _logger.warning('Moonlight identity not changed: administrator not found')
        return False
    user = user.sudo()
    if (not user.active or user.share or user.login != 'admin'
            or user.name not in ('Administrator', 'MOON LIGHT')
            or not user._has_group('base.group_system')
            or not user._has_group('point_of_sale.group_pos_manager')):
        _logger.warning('Moonlight identity not changed: unexpected administrator')
        return False
    settings = env.ref('moonlight_menu.settings', raise_if_not_found=False)
    register = settings.sudo().register_id if settings else False
    if not register or not register.active:
        _logger.warning('Moonlight identity not changed: no active menu register')
        return False
    employees = env['hr.employee'].sudo().search([
        ('active', '=', True), ('user_id', '=', user.id),
        ('company_id', '=', register.company_id.id), ('name', '=', 'MOON LIGHT'),
    ])
    if (len(employees) != 1 or not employees.ml_all_floors
            or employees not in register.advanced_employee_ids):
        _logger.warning('Moonlight identity not changed: no unique authorized employee')
        return False
    if user.name != employees.name:
        user.write({'name': employees.name})
    _logger.info('Moonlight identity verified: existing administrator and POS employee aligned')
    return True
