"""Open an actual restaurant register in Chrome on an isolated CI database."""
import os
import shutil
import subprocess
from playwright.sync_api import sync_playwright

work=os.environ['ML_WORK']
fixture = """
import os
assert env.cr.dbname=='moonlight_dev'
admin=env.ref('base.user_admin')
admin.password=os.environ['ML_CI_PASSWORD']
staff=admin.employee_id
if not staff:
    staff=env['hr.employee'].create(dict(name='Test Operator',user_id=admin.id))
staff.pin=os.environ['ML_CI_CODE']
cfg=env['pos.config'].create(dict(name='Online CI',iface_printbill=True,module_pos_restaurant=True,module_pos_hr=True,
    advanced_employee_ids=[(6,0,[staff.id])]))
floors=env['restaurant.floor'].create([{'name':n} for n in ('Khadar','Nimcaan','Three','Four')])
cfg.floor_ids=[(6,0,floors.ids)]
tables=env['restaurant.table'].create([dict(table_number=i+1,floor_id=floors[i//24].id) for i in range(96)])
operators=env['hr.employee'].create([dict(name=f.name, pin=str(613421+i),ml_floor_ids=[(4,f.id)]) for i,f in enumerate(floors[:2])])
cfg.basic_employee_ids=[(6,0,operators.ids)]
cat=env['pos.category'].create({'name':'Hot Drinks'})
tea=env['product.product'].create(dict(name='Tea CI',available_in_pos=True,list_price=2,pos_categ_ids=[(4,cat.id)],taxes_id=[(5,0,0)]))
session=env['pos.session'].with_user(admin).create(dict(config_id=cfg.id))
session.set_opening_control(0,None)
env.ref('moonlight_menu.settings').write(dict(register_id=cfg.id,enabled=True))
env['moonlight.online'].create(dict(reference='ML-BROWSER',payload=dict(id='ML-BROWSER',number=1,created=1700000000000,
    mode='dine',mobile='',name='Test Customer',total=400,items=[dict(id=tea.id,name='Tea CI',quantity=2,cents=200)])))
env['moonlight.online'].create(dict(reference='ML-TAKEAWAY',payload=dict(id='ML-TAKEAWAY',number=2,created=1700000000000,
    mode='takeaway',mobile='0000000000',name='Test Customer',total=405,items=[dict(id=1,name='Tea CI',quantity=1,cents=405)])))
env['moonlight.online'].create(dict(reference='ML-RACE',payload=dict(id='ML-RACE',number=3,created=1700000000000,
    mode='dine',mobile='',name='QA',total=400,items=[dict(id=tea.id,name='Tea CI',quantity=2,cents=200)])))
import json
print('FIXTURE',json.dumps([session.id,operators.ids,floors.ids,tables.ids]))
env.cr.commit()
print('REGISTER',cfg.id)
"""
result=subprocess.check_output(['odoo','shell','--db_host='+work,'--db_user=odoo','--data-dir='+work+'/data','--addons-path=/mnt/extra-addons','-d','moonlight_dev','--no-http'],input=fixture,text=True)
register=int(result.split('REGISTER ')[-1].split()[0])
url='http://127.0.0.1:18075'
import json,requests,threading,concurrent.futures
sid,operators,floors,tables=json.loads(result.split("FIXTURE ")[-1].splitlines()[0])
def rpc(client,model,method,*args):
    data={'model':model,'method':method,'args':list(args),'kwargs':{}}
    response=client.post(url+'/web/dataset/call_kw/'+model+'/'+method,
        json={'id':1,'jsonrpc':'2.0','method':'call','params':data},timeout=30).json()
    return response
def call(*args):
    response=rpc(*args)
    assert 'result' in response, response.get('error',{}).get('data',{}).get('message')
    return response['result']
clients=[]
for i in range(3):
    client=requests.Session()
    auth=client.post(url+'/web/session/authenticate',json={'id':1,'jsonrpc':'2.0','method':'call',
        'params':dict(db='moonlight_dev',login='admin',password=os.environ['ML_CI_PASSWORD'])})
    assert auth.json()['result']['uid']
    grant=call(client,'pos.session','ml_floor_unlock',[sid],str(613421+i) if i<2 else os.environ['ML_CI_CODE'])
    client.headers.update({'X-Moonlight-Floor':grant['token']})
    clients.append(client)
    visible=call(client,'restaurant.floor','search',[['id','in',floors]])
    seats=call(client,'restaurant.table','search',[['id','in',tables]])
    assert set(visible)==set(floors if i==2 else [floors[i]]),visible
    assert set(seats)==set(tables if i==2 else tables[24*i:24*(i+1)]),len(seats)
    assert len(call(client,'moonlight.online','inbox',sid)['orders'])==3
print('FLOORS_4_TABLES_96_OK')
barrier=threading.Barrier(2)
def reserve(client):
    barrier.wait(timeout=15)
    return rpc(client,'moonlight.online','claim_online',sid,'ML-RACE')
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    attempts=list(pool.map(reserve,clients[:2]))
wins=[i for i,r in enumerate(attempts) if r.get('result')]
assert len(wins)==1, len(wins)
i=wins[0]
key=attempts[i]['result']
assert 'error' in rpc(clients[i],'moonlight.online','assign_online',sid,'ML-RACE',operators[i],True,tables[(1-i)*24],key)
oid=call(clients[i],'moonlight.online','assign_online',sid,'ML-RACE',operators[i],True,tables[i*24],key)
assert 'error' in rpc(clients[i],'moonlight.online','assign_online',sid,'ML-RACE',operators[i],True,tables[i*24],key)
assert 'error' in rpc(clients[1-i],'pos.order','read',[oid],['name'])
assert 'error' in rpc(clients[i],'pos.order','write',[oid],{'table_id':tables[(1-i)*24]})
assert call(clients[2],'pos.order','write',[oid],{'table_id':tables[95]})
assert not call(clients[i],'pos.order','search',[['id','=',oid]])
print('CONCURRENT_CLAIM_ASSIGN_TRANSFER_OK')
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox'])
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
            code.press_sequentially('613421',delay=170)
            page.wait_for_timeout(350)
            code.press('Enter')
        popup.wait_for(timeout=20000)
        assert '#0001' in popup.inner_text() and 'ML-' not in popup.inner_text()
        assert 'Tea CI' in popup.inner_text()
        assert popup.locator('select,input').count()==0
        for ref in ['#0002']:
            card=popup.locator('article').filter(has_text=ref)
            assert card.locator('button').all_text_contents()==['Accept','Reject']
            card.get_by_text('Accept',exact=True).click()
            page.locator('.floor-screen').get_by_text('Select a table',exact=False).wait_for()
            page.locator('.floor-screen').get_by_text('Cancel',exact=True).click()
            page.once('dialog',lambda dialog:dialog.accept())
            card.get_by_text('Reject',exact=True).click()
            card.wait_for(state='detached')
        popup.locator('article').filter(has_text='#0001').get_by_text('Accept',exact=True).click()
        floor=page.locator('.floor-screen')
        floor.get_by_text('Select a table',exact=False).wait_for()
        names=floor.locator('.floor-selector').inner_text()
        assert 'Nimcaan' not in names and 'Three' not in names and 'Four' not in names,names
        seat=floor.locator('.floor-table').filter(has=page.get_by_text('1',exact=True)).first
        seat.dispatch_event('click',timeout=6000)
        page.locator('.product-screen').wait_for(timeout=12000)
        print('WAITER_FLOOR_UI_OK')
        page.evaluate("window.print = () => {window.testPrinted = document.querySelector('.pos-receipt')?.innerText || ''}")
        page.locator('.more-btn').first.click(timeout=6000)
        page.get_by_text('Bill',exact=True).last.click(timeout=6000)
        page.wait_for_function("window.testPrinted?.includes('Tea CI')",timeout=12000)
        print('BILL_RENDER_OK')
        print('ONLINE_BROWSER_OK')
    except Exception:
        print(page.locator('body').inner_text()[:750])
        raise
    browser.close()
