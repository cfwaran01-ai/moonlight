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

    def test_saver_transparent_background(self):
        folder = ROOT / "addons/moonlight_pos_saver/static/src"
        self.assertIn('url("#moonlight-white-ink")', (folder / "saver.css").read_text())
        matrix = ET.parse(folder / "saver.xml").find(".//{*}feColorMatrix").get("values")
        self.assertIn(matrix, (folder / "preview.html").read_text())
        values = list(map(float, matrix.split()))
        for grey, alpha in [(0, 1), (0.5, 0.5), (0.95, 0), (1, 0)]:
            pixel = [grey, grey, grey, 1, 1]
            rgba = [max(0, min(1, sum(a*b for a, b in zip(values[i:i+5], pixel))))
                    for i in range(0, 20, 5)]
            self.assertEqual(rgba, [1, 1, 1, alpha])
