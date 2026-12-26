"""Exercise the bundled idle preview without a live register or credentials."""
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

preview = Path(__file__).resolve().parents[1] / "addons/moonlight_pos_saver/static/src/preview.html"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
    page = browser.new_page()
    for width, height in [(1280, 720), (390, 844), (844, 390), (768, 1024)]:
        page.set_viewport_size({"width": width, "height": height})
        page.goto(preview.as_uri())
        page.evaluate('Promise.all([...document.images].map(img => img.decode()))')
        page.evaluate("async () => {const img = new Image(); img.src = 'steam.jpg'; await img.decode()}")
        assert page.locator("time").inner_text() and page.locator("span").inner_text()
        logo = page.locator(".moonlight-saver-logo").bounding_box()
        assert abs(logo["x"] * 2 + logo["width"] - width) < 2
        assert abs(logo["y"] * 2 + logo["height"] - height) < 2
        header = page.locator(".screen-login-header").bounding_box()
        assert logo["y"] >= header["y"] + header["height"]
        assert logo["x"] >= 0 and abs(logo["width"] / logo["height"] - 1248 / 827) < .01
        assert page.evaluate("getComputedStyle(document.querySelector('.moonlight-saver-brand')).pointerEvents === 'none'")
        assert page.evaluate("document.getAnimations().length === 3")
        page.evaluate("document.getAnimations().forEach(a => {a.pause(); a.currentTime = 0})")
        frame = page.locator(".moonlight-saver-brand").screenshot()
        page.evaluate("document.getAnimations().forEach(a => a.currentTime = 5400)")
        assert frame != page.locator(".moonlight-saver-brand").screenshot()
        # Reset the explicit Web Animations API pause before testing the CSS preference.
        page.reload()
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("document.getAnimations().length === 0", timeout=3000)
        page.emulate_media(reduced_motion="no-preference")
        print("SAVER_PASS", width, height)
    browser.close()
