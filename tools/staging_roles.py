"""Provision isolated test identities from Odoo shell. Preserve existing credentials on rerun."""
from pathlib import Path
import os
import secrets
from odoo import Command
from odoo.exceptions import AccessError


def require(ok, why):
    if not ok:
        raise ValueError(why)


def provision(env):
    require(env.cr.dbname=='moonlight_dev','Wrong database')
    cfg=env.ref('__import__.ml_pos_config_1')
    require(not cfg.current_session_id,'Close the test POS session before provisioning')
    roles={
        'administrator':['base.group_system','base.group_erp_manager','point_of_sale.group_pos_manager','account.group_account_manager','hr.group_hr_manager','stock.group_stock_manager','purchase.group_purchase_manager'],
        'manager':['point_of_sale.group_pos_manager'],
        'cashier':['point_of_sale.group_pos_user'],
        'kitchen':['moonlight_kitchen.group_kitchen'],
        'accountant':['account.group_account_user'],
    }
    output=Path('/tmp/moonlight-test-access.txt')
    users={}
    lines=['Moonlight development only. Keep private.']
    def remember(model,key,vals):
        ref='__import__.ml_demo_'+key
        record=env.ref(ref,raise_if_not_found=False)
        if record:
            return record
        record=env[model].with_context(no_reset_password=True,mail_create_nosubscribe=True,tracking_disable=True).create(vals)
        env['ir.model.data'].create(dict(module='__import__',name=ref.split('.')[1],model=model,res_id=record.id,noupdate=True))
        return record
    existing=bool(env.ref('__import__.ml_demo_administrator',raise_if_not_found=False))
    for role,groups in roles.items():
        login='test.'+role
        password=secrets.token_urlsafe(21)
        user=remember('res.users',role,dict(name='Test '+role.title(),login=login,password=password,
              company_id=env.company.id,company_ids=[Command.set([env.company.id])],
              group_ids=[Command.set([env.ref(g).id for g in ['base.group_user',*groups]])]))
        users[role]=user
        if not existing:
            lines.append(login+'  '+password)
    pins=set()
    employees={}
    for role in ('administrator','manager','cashier','waiter'):
        pin=str(100000+secrets.randbelow(900000))
        while pin in pins:
            pin=str(100000+secrets.randbelow(900000))
        pins.add(pin)
        emp=remember('hr.employee','staff_'+role,dict(name='Test '+role.title(),pin=pin,
                     user_id=users[role].id if role in users else False,company_id=env.company.id))
        employees[role]=emp
        if not existing:
            lines.append('POS PIN '+role+'  '+pin)
    if not existing:
        require(not (cfg.minimal_employee_ids or cfg.basic_employee_ids),'Existing POS employee assignments')
        cfg.write(dict(module_pos_hr=True,minimal_employee_ids=[Command.link(employees['waiter'].id)],
                       basic_employee_ids=[Command.link(employees['cashier'].id)],
                       advanced_employee_ids=[Command.link(employees[r].id) for r in ('manager','administrator')]))
    require(employees['waiter'] in cfg.minimal_employee_ids and not employees['waiter'].user_id,'Waiter')
    require(employees['cashier'] in cfg.basic_employee_ids,'Cashier')
    require(employees['manager'] in cfg.advanced_employee_ids,'Manager')
    require(not users['cashier'].has_group('point_of_sale.group_pos_manager'),'Cashier elevation')
    require(users['accountant'].has_group('account.group_account_user'),'Accountant')
    require(users['administrator'].has_group('base.group_system'),'Admin')
    board=env['moonlight.kitchen.progress']
    for role,user in users.items():
        try:
            board.with_user(user).tickets()
            allowed=True
        except AccessError:
            allowed=False
        require(allowed==(role in ('administrator','manager','kitchen')),role+' kitchen access')
    for model in ['pos.order','account.move','pos.payment']:
        require(not env[model].with_user(users['kitchen']).has_access('read'),model+' kitchen access')
    # Odoo includes the original administrator automatically on POS manager writes.
    default_admin=cfg.advanced_employee_ids.filtered(lambda emp: emp.user_id==env.ref('base.user_admin'))
    added_pin=False
    if default_admin and not default_admin.ensure_one().pin:
        used=set((cfg.advanced_employee_ids|cfg.basic_employee_ids|cfg.minimal_employee_ids).mapped('pin'))
        pin=str(10000000+secrets.randbelow(90000000))
        while pin in used:
            pin=str(10000000+secrets.randbelow(90000000))
        default_admin.pin=pin
        added_pin=True
        lines.append('POS PIN original staging administrator  '+pin)
    require(all((cfg.advanced_employee_ids|cfg.basic_employee_ids|cfg.minimal_employee_ids).mapped('pin')), 'Missing PIN')
    env.flush_all()
    if (not existing or added_pin) and os.environ.get('ML_APPLY')=='yes':
        if existing:
            output=Path('/tmp/moonlight-original-pos.txt')
        with open(os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as stream:
            stream.write('\n'.join(lines)+'\n')
        env.cr.commit()
        print('ROLES COMMITTED')
    else:
        env.cr.rollback()
        print('ROLES VERIFIED' if existing and not added_pin else 'ROLES DRY RUN PASSED')


try:
    provision(env)
except Exception:
    env.cr.rollback()
    raise
