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
        patches = source.findall(".//xpath")
        self.assertEqual(len(patches), 2)
        self.assertEqual(patches[0].get("position"), "attributes")
        self.assertIn("pos-logo", patches[1].get("expr"))

    def test_saver_uses_full_color_photo(self):
        folder = ROOT / "addons/moonlight_pos_saver/static/src"
        photo = "coffee-glow.jpg"
        self.assertTrue((folder / photo).is_file())
        self.assertIn("/moonlight_pos_saver/static/src/" + photo, (folder / "saver.js").read_text())
        self.assertIn(f'src="{photo}"', (folder / "preview.html").read_text())
        self.assertNotIn("clip-path", (folder / "saver.css").read_text())
        self.assertIsNone(ET.parse(folder / "saver.xml").find(".//{*}feColorMatrix"))
