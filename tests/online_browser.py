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
env['moonlight.online'].create(dict(reference='ML-BROWSER',payload=dict(id='ML-BROWSER',number=1,created=1700000000000,
    mode='dine',mobile='',name='Test Customer',total=400,items=[dict(id=1,name='Tea CI',quantity=2,cents=200)])))
env['moonlight.online'].create(dict(reference='ML-TAKEAWAY',payload=dict(id='ML-TAKEAWAY',number=2,created=1700000000000,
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
        orders_button=page.locator('button.orders-button')
        pending_badge=orders_button.locator('[title="Pending online orders"]')
        unlock.or_(code).or_(popup).first.wait_for(timeout=45000)
        if unlock.is_visible():
            unlock.click()
        if not popup.is_visible():
            code.press_sequentially(os.environ['ML_CI_CODE'],delay=170)
            page.wait_for_timeout(350)
            code.press('Enter')
        # The queue lives in TicketScreen; the navbar badge announces arrivals.
        # Wait for the two real inbox records before opening Orders.
        pending_badge.filter(has_text='2').wait_for(timeout=30000)
        orders_button.click()
        popup.wait_for(timeout=20000)
        assert '#0001' in popup.inner_text() and 'ML-' not in popup.inner_text()
        assert 'Tea CI' in popup.inner_text()
        assert popup.locator('select,input').count()==0
        for ref in ['#0002','#0001']:
            card=popup.locator('article').filter(has_text=ref)
            assert card.locator('button').all_text_contents()==['Accept','Reject']
            card.get_by_text('Accept',exact=True).click()
            page.locator('.floor-screen').get_by_text('Select a table',exact=False).wait_for()
            cancel=page.locator('.floor-screen').get_by_text('Cancel',exact=True)
            with page.expect_response(lambda r: '/moonlight.online/release_online' in r.url) as released:
                cancel.click()
            assert released.value.json().get('result') is True
            cancel.wait_for(state='hidden')
            orders_button.click()
            popup.wait_for()
            page.once('dialog',lambda dialog:dialog.accept())
            card.get_by_text('Reject',exact=True).click()
            card.wait_for(state='detached')
        popup.wait_for(state='hidden',timeout=15000)
        pending_badge.wait_for(state='hidden',timeout=15000)
        # The real compiled navbar must expose Backend to the verified admin
        # and leave the opened restaurant session intact.
        page.locator('button').filter(has=page.locator('i.fa-bars')).click()
        backend=page.locator('.pos-burger-menu-items').get_by_text('Backend',exact=True)
        backend.wait_for(timeout=10000)
        with page.expect_response(lambda r: '/pos.session/ml_floor_exit_backend' in r.url) as exit_result:
            backend.click()
        # Navigation releases Chrome's response body. Check HTTP success,
        # the actual destination, and that the original authenticated
        # administrator remains connected to the still-open register.
        assert exit_result.value.ok
        page.wait_for_url(lambda value: '/odoo' in value and '/pos/ui/' not in value,timeout=30000)
        info=page.request.post(url+'/web/session/get_session_info',data={
            'jsonrpc':'2.0','id':2,'method':'call','params':{}}).json()
        assert info['result']['uid']==auth.json()['result']['uid']
        state=page.request.post(url+'/web/dataset/call_kw/pos.session/search_read',data={
            'jsonrpc':'2.0','id':3,'method':'call','params':{
                'model':'pos.session','method':'search_read',
                'args':[[['config_id','=',register],['state','=','opened']]],
                'kwargs':{'fields':['state']}}}).json()
        assert len(state['result'])==1
        print('BACKEND_BROWSER_OK')
        print('ONLINE_BROWSER_OK')
    except Exception:
        print(page.locator('body').inner_text()[:750])
        raise
    browser.close()
