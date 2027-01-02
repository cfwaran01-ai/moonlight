"""Run only against the disposable CI Odoo instance on loopback."""
import os
import re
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
preset = env['pos.preset'].create(dict(name='Dine In CI'))
cfg = env['pos.config'].create(dict(name='Ticket CI', ml_paper='80', module_pos_hr=False, module_pos_restaurant=True,
    use_presets=True, default_preset_id=preset.id, available_preset_ids=[Command.set(preset.ids)],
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
        window.print = () => {
            const root = document.querySelector('.ml-print-root');
            const article = root?.querySelector('article');
            if (!article || !article.offsetHeight || !article.offsetWidth) throw Error('Blank ticket');
            const meta = article.querySelector('.ml-ticket-meta');
            window.printed.push({html:root.outerHTML, text:article.textContent, station:article.querySelector('h1').textContent,
                reference:meta.children[1].textContent, copy:!!article.querySelector('.ml-copy'), old:[...article.querySelectorAll('s')].map(e=>e.textContent),
                new:[...article.querySelectorAll('.ml-ticket-line b')].map(e=>e.textContent),
                sameLine:meta.children[0].getBoundingClientRect().top===meta.children[1].getBoundingClientRect().top});
            window.dispatchEvent(new Event('afterprint'));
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
        def send():
            page.get_by_role('button',name='Kitchen Print',exact=True).first.click()
        def print_batch(total):
            send()
            page.wait_for_function('n => window.printed.length === n', arg=total, timeout=15000)
            page.locator('.ml-kitchen-toolbar').wait_for(state='visible')
            page.wait_for_function("!document.querySelector('.ml-kitchen-toolbar').disabled", timeout=15000)
            assert not alerts, alerts
        page.locator('.floor-table').first.click(timeout=45000)
        assert stale, 'Expected stale configuration fixture'
        page.locator('.ml-kitchen-toolbar').wait_for(state='visible', timeout=10000)
        assert page.get_by_role('button',name='Dine In CI',exact=True).count() == 0, 'Manual preset still visible'
        assert page.get_by_role('button',name='Preset',exact=True).count() == 0
        print('PRESET_SELECTOR_HIDDEN')
        page.locator('.more-btn:visible').first.click()
        menu = page.locator('.ml-kitchen-action')
        menu.wait_for(state='visible', timeout=10000)
        assert menu.inner_text().strip() == 'Kitchen Print' and menu.is_enabled()
        print('ACTIONS_KITCHEN_PRINT_VISIBLE')
        page.keyboard.press('Escape')
        menu.wait_for(state='hidden', timeout=5000)
        add('Rice CI')
        add('Tea CI')
        print_batch(2)
        tickets = page.evaluate('window.printed')
        assert [t['station'] for t in tickets] == ['KITCHEN', 'BARISTA'], tickets
        assert all('Table 1' in t['text'] and 'Waiter: ' in t['text'] and t['sameLine'] for t in tickets), tickets
        assert 'Rice CI' in tickets[0]['text'] and 'Tea CI' in tickets[1]['text']
        assert not any(t['copy'] or t['old'] for t in tickets)
        reference = tickets[0]['reference']
        assert re.fullmatch(r'Order \d{2}\.\d{2}\.\d{3,}', reference), reference
        assert tickets[1]['reference'] == reference
        print_batch(4)
        assert all(t['copy'] for t in page.evaluate('window.printed.slice(-2)'))
        for product, section, count in [('Rice CI','KITCHEN',5), ('Tea CI','BARISTA',6)]:
            add(product)
            print_batch(count)
            delta = page.evaluate('window.printed.at(-1)')
            assert delta['station']==section and delta['new']==['1 × '+product] and delta['old']==['1 × '+product], delta
            assert not delta['copy']
        references = [t['reference'] for t in page.evaluate('window.printed')]
        assert all(value == reference for value in references), references
        print('SHORT_ORDER_NUMBER_STABLE_PASS', reference)
        # Inspect print media with the real Odoo POS stylesheets loaded,
        # not only the screen layout captured at the print-call boundary.
        page.evaluate("document.body.insertAdjacentHTML('beforeend', window.printed[0].html)")
        page.emulate_media(media='print')
        layout = page.locator('.ml-print-root article').evaluate('el => ({width:el.offsetWidth,height:el.offsetHeight,visibility:getComputedStyle(el).visibility})')
        assert layout['width'] > 0 and layout['height'] > 0 and layout['visibility'] == 'visible', layout
        assert len(page.pdf(print_background=True)) > 3000
        page.emulate_media(media='screen')
        page.locator('.ml-print-root').evaluate('el => el.remove()')
        print('SEQUENTIAL_TICKETS_COPY_AND_CROSSED_OUT_PASS')
        # The short number must also appear in the list shown on mobile/desktop.
        page.locator('.orders-button:visible').first.click()
        short = reference.removeprefix('Order ')
        page.locator('.ticket-screen .order-name:visible').filter(has_text=short).first.wait_for(timeout=15000)
        print('DESKTOP_ORDER_LIST_NUMBER_PASS', short)
        page.set_viewport_size({'width':390,'height':844})
        page.locator('.ticket-screen .order-name:visible').filter(has_text=short).first.wait_for(timeout=15000)
        print('MOBILE_ORDER_LIST_NUMBER_PASS', short)
        assert not alerts, alerts
        print('POS_BROWSER_PASS')
    except Exception:
        print('Fixture browser:', page.locator('body').inner_text()[:650], alerts[:4])
        raise
    finally:
        browser.close()


