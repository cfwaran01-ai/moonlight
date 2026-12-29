"""Exercise real Odoo login and navigation using a fresh synthetic CI database."""
import os
from pathlib import Path
import re
import shutil

from playwright.sync_api import sync_playwright, expect

URL = os.environ.get("ML_CI_URL", "http://127.0.0.1:18076")
PASSWORD = os.environ["ML_CI_PASSWORD"]
OUT = Path(os.environ.get("ML_CI_SCREENSHOTS", "artifacts/applications-home"))
OUT.mkdir(parents=True, exist_ok=True)


def capture(page, name):
    page.evaluate("document.fonts.ready")
    page.evaluate("Promise.allSettled([...document.images].map(img => img.decode()))")
    page.screenshot(path=OUT / f"{name}.jpg", type="jpeg", quality=90, animations="disabled")


def login(page, username="admin"):
    expect(page.locator("input[name=login]")).to_be_visible(timeout=60000)
    page.locator("input[name=login]").fill(username)
    page.locator("input[name=password]").fill(PASSWORD)
    page.locator("button[type=submit]").click()


def home(page):
    dialog = page.locator("dialog.ml-launch.ml-home[open]")
    expect(dialog).to_be_visible(timeout=90000)
    expect(dialog.get_by_role("heading", name="Applications", exact=True)).to_be_visible()
    expect(dialog.get_by_role("button", name="Point of Sale", exact=True)).to_be_visible()
    expect(dialog.get_by_role("button", name="Moonlight Accounting", exact=True)).to_be_visible()
    expect(dialog.get_by_role("button", name="Close launcher")).to_have_count(0)
    expect(dialog.locator('[data-menu-xmlid="mail.menu_root_discuss"]')).to_have_count(0)
    assert page.locator(".ml-launch[open]").count() == 1
    assert re.search(r"/odoo/?(?:[?#]|$)", page.url), page.url
    rect = dialog.bounding_box()
    assert rect and rect["x"] <= 1 and rect["y"] <= 1, rect
    assert abs(rect["width"] - page.viewport_size["width"]) <= 1, rect
    assert abs(rect["height"] - page.viewport_size["height"]) <= 1, rect
    return dialog


def check_app_switcher(page, name):
    switcher = page.get_by_role("button", name="Moonlight applications", exact=True)
    expect(switcher).to_be_visible(timeout=60000)
    expect(switcher.locator(".ml-app-switcher-icon > span")).to_have_count(4)
    # The old browser-default white button is not acceptable on any viewport.
    style = switcher.evaluate("""el => {
        const s = getComputedStyle(el), r = el.getBoundingClientRect();
        const tile = getComputedStyle(el.querySelector('.ml-app-switcher-icon > span'));
        return {color: s.color, bg: s.backgroundColor, border: s.borderTopWidth,
            width: r.width, height: r.height, radius: tile.borderTopLeftRadius,
            tileColor: tile.backgroundColor};
    }""")
    assert style['color'] == 'rgb(255, 255, 255)' and style['tileColor'] == style['color'], style
    assert style['bg'] == 'rgba(0, 0, 0, 0)' and style['border'] == '0px', style
    assert style['width'] >= 44 and style['height'] >= 44 and style['radius'] != '0px', style
    if name == 'desktop':
        capture(page, '05-open-pos')
    else:
        capture(page, '07-switcher-' + name)
    switcher.click()
    expect(page.locator('dialog.ml-launch[open]')).to_be_visible(timeout=60000)
    page.get_by_role('button', name='Close launcher').click()
    expect(page.locator('dialog.ml-launch[open]')).to_have_count(0)
    print('ROUNDED_SWITCHER_PASS', name)


with sync_playwright() as p:
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
    desktop_url = None
    for name, width, height, mobile in [
        ("desktop", 1440, 900, False),
        ("tablet", 768, 1024, False),
        ("mobile", 390, 844, True),
    ]:
        context = browser.new_context(viewport={"width": width, "height": height},
                                      device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
        page = context.new_page()
        page.on("pageerror", lambda exc: print("PAGE_ERROR", str(exc)[:400]))
        page.goto(URL + "/web/login", wait_until="domcontentloaded", timeout=90000)
        expect(page.locator("input[name=login]")).to_be_visible(timeout=60000)
        if name == "desktop":
            capture(page, "01-login-desktop")
        login(page)
        try:
            dialog = home(page)
        except Exception:
            capture(page, "failure-" + name)
            print("VISIBLE_PAGE", page.locator("body").inner_text()[:600])
            raise
        capture(page, {"desktop": "02-applications-desktop",
                       "tablet": "03-applications-tablet",
                       "mobile": "04-applications-mobile"}[name])
        print("HOME_PASS", name, "tiles:", dialog.locator(".ml-grid button").count())
        if name == "desktop":
            # Search and choose an app using the real launcher.
            search = dialog.get_by_role("searchbox", name="Search applications")
            search.fill("Point of Sale")
            expect(dialog.locator(".ml-grid button")).to_have_count(1)
        dialog.get_by_role("button", name="Point of Sale", exact=True).click()
        expect(dialog).to_be_hidden(timeout=60000)
        page.wait_for_url(re.compile(r"/odoo/[^/?#]+"), timeout=60000)
        expect(page.locator(".o_action_manager")).to_be_visible(timeout=60000)
        if name == "desktop":
            desktop_url = page.url
            print("APP_SELECTION_PASS")
        check_app_switcher(page, name)
        context.close()
    # A user visiting a specific Odoo app link must return to that app after login.
    assert desktop_url
    direct = browser.new_context(viewport={"width": 1280, "height": 820})
    page = direct.new_page()
    page.goto(desktop_url, wait_until="domcontentloaded", timeout=90000)
    login(page)
    page.wait_for_url(re.compile(r"/odoo/[^/?#]+"), timeout=60000)
    expect(page.locator(".o_action_manager")).to_be_visible(timeout=60000)
    expect(page.locator("dialog.ml-launch[open]")).to_have_count(0)
    print("DIRECT_APP_LOGIN_PASS")
    direct.close()
    restricted = browser.new_context(viewport={"width": 390, "height": 844},
                                     device_scale_factor=1, is_mobile=True, has_touch=True)
    page = restricted.new_page()
    page.goto(URL + "/web/login", wait_until="domcontentloaded", timeout=90000)
    login(page, "ci-cashier")
    dialog = page.locator("dialog.ml-launch.ml-home[open]")
    expect(dialog).to_be_visible(timeout=90000)
    expect(dialog.get_by_role("button", name="Point of Sale", exact=True)).to_be_visible()
    expect(dialog.get_by_role("button", name="Settings", exact=True)).to_have_count(0)
    expect(dialog.locator('[data-menu-xmlid="mail.menu_root_discuss"]')).to_have_count(0)
    capture(page, "06-applications-restricted-user")
    print("RESTRICTED_USER_PASS", dialog.locator(".ml-grid button").count())
    restricted.close()
    browser.close()
