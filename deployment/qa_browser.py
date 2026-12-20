"""Exercise authorized synthetic credentials on the isolated rehearsal only."""
import os
from playwright.sync_api import sync_playwright
host=os.environ['QA_HOST']
assert host.startswith('ml-rehearse-') and host.endswith('-web') and host.replace('-','').isalnum()
url='http://'+host+':8069'
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    failed=[]
    for w,h in [(1280,800),(820,1180),(390,844)]:
        page=browser.new_page(viewport={'width':w,'height':h})
        try:
            page.goto(url+'/web/login')
            page.locator('input[name=login]').fill('ml-rehearsal')
            page.locator('input[name=password]').fill(os.environ['QA_PASS'])
            page.locator('button[type=submit]').first.click()
            page.locator('.o_main_navbar').first.wait_for(timeout=45000)
            print('ADMIN_OK',w,flush=True)
            page.goto(url+'/pos/ui/4?from_backend=True')
            button=page.get_by_text('Online Orders',exact=False).first
            unlock=page.locator('.open-register-btn')
            pin=page.get_by_placeholder('Enter your PIN')
            unlock.or_(pin).or_(button).first.wait_for(timeout=50000)
            if unlock.is_visible():
                unlock.click()
            pin.wait_for(timeout=12000)
            if pin.is_visible():
                pin.click()
                pin.press_sequentially(os.environ['QA_PIN'],delay=170)
                page.wait_for_timeout(350)
                pin.press('Enter')
            button.wait_for(timeout=16000)
            button.click(timeout=5000)
            page.get_by_text('No pending orders',exact=True).wait_for(timeout=12000)
            print('POS_INBOX_OK',w,flush=True)
        except Exception as exc:
            failed.append(w)
            print('QA_FAIL',w,type(exc).__name__,page.url.split('?')[0],flush=True)
            print('CONTROLS',[(c,page.locator(c).count()) for c in ['.open-register-btn','.navbar-menu','.modal','.o_error_dialog','.floor-screen']],flush=True)
        finally:
            page.close()
    browser.close()
    assert not failed, failed
