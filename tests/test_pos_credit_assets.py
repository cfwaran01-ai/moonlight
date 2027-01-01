import ast
import pathlib
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestPosCreditAssets(unittest.TestCase):
    def test_addon_manifest_paths_and_xml(self):
        for name in ("moonlight_credit", "moonlight_pos_saver"):
            folder = ROOT / "addons" / name
            manifest = ast.literal_eval((folder / "__manifest__.py").read_text())
            for path in manifest.get("data", []):
                self.assertTrue((folder / path).exists(), path)
            for paths in manifest["assets"].values():
                for path in paths:
                    self.assertTrue((ROOT / "addons" / path).exists(), path)
            for source in folder.rglob("*.xml"):
                ET.parse(source)

    def test_saver_keeps_native_clock_and_activation(self):
        source = ET.parse(ROOT / "addons/moonlight_pos_saver/static/src/saver.xml")
        native = source.find(".//t[@t-inherit='point_of_sale.SaverScreen']")
        self.assertIsNotNone(native)
        patches = native.findall("xpath")
        self.assertEqual(len(patches), 2)
        self.assertEqual(patches[0].get("position"), "attributes")
        self.assertIn("pos-logo", patches[1].get("expr"))
        self.assertEqual(patches[1].find("t").get("t-call"), "moonlight_pos_saver.Brand")
        chrome = source.find(".//t[@t-inherit='point_of_sale.Chrome']")
        self.assertIsNotNone(chrome)
        overlay = chrome.find(".//div[@class='moonlight-saver ml-saver-overlay']")
        self.assertEqual(overlay.get("t-on-click.stop.prevent"), "mlWakeSaver")
        self.assertIsNotNone(overlay.find(".//div[@t-esc='mlSaverTime.hours']"))

    def test_saver_uses_full_color_photo(self):
        folder = ROOT / "addons/moonlight_pos_saver/static/src"
        photo = "coffee-glow.jpg"
        self.assertTrue((folder / photo).is_file())
        self.assertIn("/moonlight_pos_saver/static/src/" + photo, (folder / "saver_policy.js").read_text())
        self.assertIn(f'src="{photo}"', (folder / "preview.html").read_text())
        self.assertNotIn("clip-path", (folder / "saver.css").read_text())
        self.assertIsNone(ET.parse(folder / "saver.xml").find(".//{*}feColorMatrix"))
