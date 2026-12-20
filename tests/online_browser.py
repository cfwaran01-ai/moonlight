"""Open an actual restaurant register in Chrome on an isolated CI database."""
import os
import shutil
import subprocess
from playwright.sync_api import sync_playwright

assert os.environ['GITHUB_ACTIONS']=='true'
fixture = """
import os
assert env.cr.dbname=='moonlight_dev'
admin=env.ref('base.user_admin')
admin.password=os.environ['ML_CI_PASSWORD']
staff=admin.employee_id
if not staff:
    staff=env['hr.employee'].create(dict(name='Test Operator',user_id=admin.id))
staff.pin=os.environ['ML_CI_CODE']
cfg=env['pos.config'].create(dict(name='Online CI',module_pos_restaurant=True,module_pos_hr=True,
    advanced_employee_ids=[(6,0,[staff.id])]))
session=env['pos.session'].with_user(admin).create(dict(config_id=cfg.id))
session.set_opening_control(0,None)
env.ref('moonlight_menu.settings').write(dict(register_id=cfg.id,enabled=True))
env['moonlight.online'].create(dict(reference='ML-BROWSER',payload=dict(id='ML-BROWSER',created=1700000000000,
    mode='dine',mobile='',name='Test Customer',total=400,items=[dict(id=1,name='Tea CI',quantity=2,cents=200)])))
env['moonlight.online'].create(dict(reference='ML-TAKEAWAY',payload=dict(id='ML-TAKEAWAY',created=1700000000000,
    mode='takeaway',mobile='0000000000',name='Test Customer',total=405,items=[dict(id=1,name='Tea CI',quantity=1,cents=405)])))
env.cr.commit()
print('REGISTER',cfg.id)
"""
result=subprocess.check_output(['docker','exec','-i','-e','ML_CI_PASSWORD','-e','ML_CI_CODE','ml-online-browser',
    '/entrypoint.sh','odoo','shell','-d','moonlight_dev','--no-http'],input=fixture,text=True)
register=int(result.split('REGISTER ')[-1].split()[0])
url='http://127.0.0.1:18075'
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('google-chrome'))
    page=browser.new_page(viewport={'width':1280,'height':840})
    page.on('response',lambda r:print('Order RPC',r.status,r.json().get('error',{}).get('message','ok')) if '/moonlight.online/' in r.url else None)
    page.on('pageerror',lambda e:print('Browser error',str(e)[:320]))
    page.on('console',lambda m:print('Console',m.text[:300]) if m.type=='error' else None)
    auth=page.request.post(url+'/web/session/authenticate',data={'jsonrpc':'2.0','id':1,'method':'call',
        'params':dict(db='moonlight_dev',login='admin',password=os.environ['ML_CI_PASSWORD'])})
    assert auth.json()['result']['uid']
    page.goto(f'{url}/pos/ui/{register}?from_backend=True')
    try:
        popup=page.locator('[aria-label="Online orders"]')
        unlock=page.locator('.open-register-btn')
        code=page.get_by_placeholder('Enter your PIN')
        unlock.or_(code).or_(popup).first.wait_for(timeout=45000)
        if unlock.is_visible():
            unlock.click()
        if not popup.is_visible():
            code.press_sequentially(os.environ['ML_CI_CODE'],delay=170)
            page.wait_for_timeout(350)
            code.press('Enter')
        popup.wait_for(timeout=20000)
        assert 'ML-BROWSER' in popup.inner_text()
        assert 'Tea CI' in popup.inner_text()
        assert popup.locator('select[name=table]').count()==1
        takeaway=popup.locator('form').filter(has_text='ML-TAKEAWAY')
        assert 'Amount due $4.05' in takeaway.inner_text()
        assert takeaway.locator('input').count()==0
        assert takeaway.get_by_text('Confirm payment').is_visible()
        dine=popup.locator('form').filter(has_text='ML-BROWSER')
        dine.locator('[name=pin]').fill(os.environ['ML_CI_CODE'])
        dine.get_by_text('Reject',exact=True).click()
        dine.wait_for(state='detached')
        takeaway.get_by_text('Reject',exact=True).click()
        takeaway.locator('[name=pin]').fill(os.environ['ML_CI_CODE'])
        takeaway.get_by_text('Confirm rejection',exact=True).click()
        popup.get_by_text('No pending orders').wait_for(timeout=15000)
        print('ONLINE_BROWSER_OK')
    except Exception:
        print(page.locator('body').inner_text()[:750])
        raise
    browser.close()
