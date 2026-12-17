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
