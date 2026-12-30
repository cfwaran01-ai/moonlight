"""Run only against the disposable CI Odoo instance on loopback."""
import os
import shutil
import subprocess
from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:18070"
assert os.environ["GITHUB_ACTIONS"] == "true"
fixture = """
import os
from odoo import Command
assert env.cr.dbname == 'moonlight_print_ci'
admin = env.ref('base.user_admin')
admin.write({'password':os.environ['PRINT_TEST_SECRET']})
cats = env['pos.category'].create([dict(name=n) for n in ('Food CI','Drinks CI')])
for cat, name in zip(cats, ('Rice CI','Tea CI')):
    env['product.product'].create(dict(name=name, available_in_pos=True, list_price=8,
        pos_categ_ids=[Command.set(cat.ids)]))
cfg = env['pos.config'].create(dict(name='Ticket CI', ml_paper='80', module_pos_hr=False, module_pos_restaurant=True,
    ml_food=[Command.set(cats[:1].ids)], ml_drinks=[Command.set(cats[1:].ids)]))
session = env['pos.session'].with_user(admin).create(dict(config_id=cfg.id))
session.set_opening_control(0, None)
env.cr.commit()
print('REGISTER',cfg.id)
"""
result = subprocess.check_output(['docker','exec','-i','-e','PRINT_TEST_SECRET','moonlight-print-browser',
    '/entrypoint.sh','odoo','shell','-d','moonlight_print_ci','--no-http'],input=fixture,text=True)
register = int(result.split('REGISTER ')[-1].split()[0])
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which('google-chrome'), args=['--no-sandbox'])
    page = browser.new_page(viewport={'width':1440,'height':940})
    alerts = []
    def answer(dialog):
        alerts.append(dialog.message)
        dialog.accept()
    page.on('dialog', answer)
    page.on('pageerror',lambda e: print('Browser error:', str(e)[:300]))
    page.on('console', lambda m: print('Console:', m.text[:380]) if m.type == 'error' else None)
    page.on('response', lambda r: print('HTTP', r.status, r.url.split('?')[0]) if r.status >= 400 else None)
    # Capture the browser's print document instead of sending paper.
    page.add_init_script("""if (window === window.top) {
        window.printed = [];
        const append = Element.prototype.append;
        Element.prototype.append = function(...nodes) {
            const result = append.apply(this, nodes);
            for(const el of nodes) if(el.tagName === 'IFRAME' && el.style.left === '-200vw') {
                el.contentWindow.print = () => window.printed.push(
                    [...el.contentDocument.querySelectorAll('article')].map(a=>a.textContent));
            }
            return result;
        };
    }""")
    auth = page.request.post(base+'/web/session/authenticate', data={
        'jsonrpc':'2.0','method':'call','id':1,
        'params':{'db':'moonlight_print_ci','login':'admin','password':os.environ['PRINT_TEST_SECRET']}})
    assert auth.json().get('result',{}).get('uid')
    # Simulate a browser with a stale config. The server still has 80 mm enabled.
    stale = []
    def old_config(route):
        response = route.fetch()
        body = response.json()
        for cfg in body.get('result', {}).get('pos.config', []):
            if cfg.get('id') == register and cfg.get('ml_paper'):
                cfg['ml_paper'] = False
                stale.append(True)
        route.fulfill(response=response, json=body)
    page.route('**/pos.session/load_data', old_config)
    page.goto(f'{base}/pos/ui/{register}?from_backend=True')
    try:
        def add(name):
            page.locator('.product').filter(has_text=name).first.click(timeout=45000)
        def print_batch():
            with page.expect_response(lambda r: "moonlight.print.batch" in r.url and "/finish" in r.url, timeout=15000) as response:
                send()
            assert response.value.json().get('result') is True
        def send():
            page.get_by_role('button',name='Kitchen Print',exact=True).first.click()
        page.locator('.floor-table').first.click(timeout=45000)
        assert stale, 'Expected stale configuration fixture'
        page.locator('.ml-kitchen-toolbar').wait_for(state='visible', timeout=10000)
        page.locator('.more-btn:visible').first.click()
        menu = page.locator('.ml-kitchen-action')
        menu.wait_for(state='visible', timeout=10000)
        assert menu.inner_text().strip() == 'Kitchen Print' and menu.is_enabled()
        print('ACTIONS_KITCHEN_PRINT_VISIBLE')
        page.keyboard.press('Escape')
        menu.wait_for(state='hidden', timeout=5000)
        add('Rice CI')
        add('Tea CI')
        print_batch()
        page.wait_for_function('window.printed.length === 1', timeout=15000)
        pages = page.evaluate('window.printed[0]')
        assert all('Table 1' in ticket and 'Waiter ' in ticket for ticket in pages), pages
        assert len(pages)==2 and any('KITCHEN' in x and 'Rice CI' in x for x in pages)
        assert any('BARISTA' in x and 'Tea CI' in x for x in pages)
        send()
        page.wait_for_function('window.printed.length === 1')
        page.wait_for_timeout(1500)
        assert not alerts, alerts
        assert page.evaluate('window.printed.length') == 1
        for product, section, count in [('Rice CI','KITCHEN',2), ('Tea CI','BARISTA',3)]:
            add(product)
            print_batch()
            page.wait_for_function('n => window.printed.length === n', arg=count, timeout=15000)
            delta = page.evaluate('window.printed.at(-1)')
            assert len(delta)==1 and section in delta[0] and '1 × ' + product in delta[0], delta
        assert not alerts, alerts
        print('POS_BROWSER_PASS')
    except Exception:
        print('Fixture browser:', page.locator('body').inner_text()[:650], alerts[:4])
        raise
    finally:
        browser.close()

