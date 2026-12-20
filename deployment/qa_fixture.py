"""Run only inside a disposable, disconnected Codespaces rehearsal."""
import os
from odoo import Command
assert env.cr.dbname=='moonlight_restore'
assert os.environ['HOST'].startswith('ml-rehearse-')
assert not os.environ.get('RAILWAY_PROJECT_ID')
assert not os.environ.get('ML_MENU_TOKEN')
assert not env['res.users'].search_count([('login','=','ml-rehearsal')])
user=env['res.users'].with_context(no_reset_password=True).create(dict(
    name='Rehearsal', login='ml-rehearsal', password=os.environ['QA_PASS'],
    group_ids=[Command.set([env.ref(n).id for n in ('base.group_user','base.group_system','point_of_sale.group_pos_manager')])]))
emp=user.employee_id or env['hr.employee'].create({'name':'Rehearsal','user_id':user.id})
emp.pin=os.environ['QA_PIN']
cfg=env['pos.config'].browse(4)
assert cfg.current_session_id.state=='opened'
cfg.sudo().advanced_employee_ids=[Command.link(emp.id)]
env.ref('moonlight_menu.settings').write(dict(register_id=4,enabled=True))
env.cr.commit()
print('QA_FIXTURE_OK')
