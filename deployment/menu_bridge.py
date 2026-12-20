"""Run in Odoo shell on the isolated Railway rehearsal only."""
import os
import time

ORIGIN = 'https://moonlightcafe-menu-test.cfwaran01.workers.dev'


def validate(db):
    if (db != 'moonlight_restore' or os.getenv('PGHOST') != 'restore-db.railway.internal'
            or os.getenv('ML_PRIVATE_STAGING_SYNC') != 'yes'
            or os.getenv('ML_MENU_ORIGIN') != ORIGIN
            or len(os.getenv('ML_MENU_TOKEN', '')) != 64):
        raise RuntimeError('Private menu environment required')


def configure(env):
    validate(env.cr.dbname)
    menu = env.ref('moonlight_menu.settings')
    register = env['pos.config'].browse(4).exists()
    if not (register and register.active and register.module_pos_hr and
            register.module_pos_restaurant and register.company_id == menu.company_id):
        raise RuntimeError('Verify restaurant register 4')
    if menu.register_id and menu.register_id != register:
        raise RuntimeError('Conflicting register')
    vals = {}
    if not menu.register_id:
        vals['register_id'] = register.id
    if not menu.enabled:
        vals['enabled'] = True
    methods = register.payment_method_ids.filtered(
        lambda m: 'sahal' in m.name.lower() and m.type == 'bank' and not m.split_transactions)
    if len(methods) == 1 and not menu.sahal_id:
        vals['sahal_id'] = methods.id
    if os.getenv('ML_STAGING_VERIFIERS') == 'all-register-4':
        employees = env['hr.employee'].search([
            ('active', '=', True), ('company_id', '=', register.company_id.id)])
        # The POS also checks the session, employee domain and PIN at decision time.
        employees = employees & env['hr.employee'].search(register._employee_domain(env.uid))
        employees -= register.minimal_employee_ids
        if employees != menu.verifier_ids:
            vals['verifier_ids'] = [(6, 0, employees.ids)]
    if vals:
        menu.write(vals)
    env.cr.commit()


def compare(menu, remote):
    source = menu._snapshot()
    products = {str(i['id']):(i['name'], i['price']) for i in source['items']}
    categories = [(c['id'],c['name'],c['parent'],c['sequence']) for c in source['categories']]
    if (len(products) != len(remote['items']) or
        products != {i['id']:(i['name'],i['price']) for i in remote['items']} or
        sorted(categories) != sorted((c['id'],c['name'],c['parent'],c['sequence']) for c in remote['categories'])):
        raise ValueError('Catalog mismatch')
    return len(products),len(categories),sum(bool(i['image']) for i in remote['items'])


def audit(env):
    cfg = env['pos.config'].browse(4)
    print('Bridge audit: configured Sahal methods',len(env['moonlight.online']._methods(cfg)),
          'verifiers',len(env.ref('moonlight_menu.settings').verifier_ids),
          'open sessions',env['pos.session'].search_count([('config_id','=',4),('state','=','opened')]),flush=True)


def run(env):
    configure(env)
    audit(env)
    last_pending = None
    due = 0
    while True:
        try:
            env.invalidate_all()
            menu = env.ref('moonlight_menu.settings')
            if menu.enabled and menu.register_id.id == 4:
                job = env.ref('moonlight_menu.publish')
                triggers = env['ir.cron.trigger'].search([('cron_id', '=', job.id)], limit=100)
                if time.monotonic() >= due or triggers:
                    menu._publish()
                    result = env['moonlight.menu.log'].search([('menu_id','=',menu.id)],order='id desc',limit=1).result
                    print('Test catalog:', result, flush=True)
                    triggers.unlink()
                    env.cr.commit()
                    if result.startswith('Published'):
                        import requests
                        response = requests.get(ORIGIN+'/api/menu',timeout=10,allow_redirects=False)
                        response.raise_for_status()
                        print('Bridge audit: matched products/categories/images',compare(menu,response.json()),flush=True)
                    due = time.monotonic() + (300 if result.startswith('Published') else 60)
                env.cr.execute('SELECT pg_try_advisory_xact_lock(70812501)')
                if env.cr.fetchone()[0]:
                    env['moonlight.online']._exchange()
                    if not menu.exchange_error:
                        pending=env['moonlight.online'].search_count([('status','=','pending')])
                        if pending != last_pending:
                            print('Bridge audit: register 4 pending', pending,flush=True)
                            last_pending=pending
            env.cr.commit()
        except Exception as exc:
            env.cr.rollback()
            print('Test bridge retry:', type(exc).__name__, flush=True)
        time.sleep(15)


if 'env' in globals():
    run(env)
