import logging
import re
from odoo import api, Command, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    register = env.ref('moonlight_menu.settings').register_id
    if not register:
        return
    staff = env['hr.employee'].search([('company_id','=',register.company_id.id)])
    for name in ('khadar','nimcaan'):
        employees = staff.filtered(lambda e: (e.name or '').casefold().split()[:1] == [name])
        floors = register.floor_ids.filtered(lambda f:
            re.sub(r'\bfloor\b', '', f.name.casefold()).strip() == name)
        if len(employees) != 1 or len(floors) != 1:
            logging.getLogger(__name__).warning('Manual POS floor assignment required for %s', name)
            continue
        if not employees.ml_all_floors and not employees.ml_floor_ids:
            employees.ml_floor_ids = [Command.link(floors.id)]
