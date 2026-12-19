"""Use disposable Odoo only. Never target a real restaurant or reuse a password."""
import os
import shutil
import subprocess
from playwright.sync_api import sync_playwright

assert os.environ["GITHUB_ACTIONS"] == "true"
base = "http://127.0.0.1:18071"
fixture = """
import os
assert env.cr.dbname == 'moonlight_finance_ci'
admin=env.ref('base.user_admin')
assert admin.has_group('account.group_account_manager')
admin.write({'password': os.environ['FINANCE_TEST_SECRET']})
env.cr.commit()
print('DASH',env.ref('moonlight_accounting.action_dashboard').id)
"""
result = subprocess.check_output(['docker','exec','-i','-e','FINANCE_TEST_SECRET',
    'moonlight-finance-browser','/entrypoint.sh','odoo','shell','-d','moonlight_finance_ci',
    '--no-http'],input=fixture,text=True)
action = int(result.split("DASH ")[-1].split()[0])
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which("google-chrome"), args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1440, "height": 920})
    page.on("pageerror", lambda e: print("Client error", str(e)[:320]))
    login = page.request.post(base + "/web/session/authenticate", data={
        "jsonrpc": "2.0", "method": "call", "id": 1, "params": {
            "db": "moonlight_finance_ci", "login": "admin", "password": os.environ["FINANCE_TEST_SECRET"]}})
    assert login.json().get("result", {}).get("uid")
    page.goto(f"{base}/odoo/action-{action}")
    try:
        dashboard = page.locator(".ml-statements")
        dashboard.get_by_text("Net profit", exact=True).wait_for(timeout=45000)
        assert dashboard.locator("strong").count() == 6
        report = page.locator('.ml-report-picker')
        for name, heading in [("Profit and Loss", "Profit and Loss"), ("Balance Sheet", "Balance Sheet"),
                              ("Cash Flow Statement", "Cash Flow Statement"), ("Trial Balance", "Trial Balance"),
                              ("General Ledger", "General Ledger")]:
            report.get_by_text(name, exact=True).click(timeout=10000)
            dashboard.locator("h2").filter(has_text=heading).wait_for(timeout=10000)
        page.set_viewport_size({"width":390,"height":844})
        report.get_by_text("Dashboard", exact=True).click(timeout=10000)
        dashboard.get_by_text("Net profit", exact=True).wait_for()
        assert dashboard.evaluate("e => e.scrollWidth <= e.clientWidth + 2")
        print("FINANCE_BROWSER_PASS")
    except Exception:
        print("Finance fixture",page.locator("body").inner_text()[:550])
        raise
    finally:
        browser.close()
