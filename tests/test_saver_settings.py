import base64
import importlib.util
import io
import pathlib
import unittest
from PIL import Image

path = pathlib.Path(__file__).resolve().parents[1] / "addons/moonlight_pos_saver/media.py"
spec = importlib.util.spec_from_file_location("media", path)
media = importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)


class TestMedia(unittest.TestCase):
    def test_image_formats(self):
        for fmt, mime in media.IMAGE_TYPES.items():
            buffer = io.BytesIO()
            Image.new("RGB", (16, 16), "black").save(buffer, fmt)
            encoded = base64.b64encode(buffer.getvalue())
            self.assertEqual(media.inspect_media(encoded)[0], mime)
            self.assertEqual(len(media.inspect_media(encoded)[1]), 64)

    def test_video_containers(self):
        mp4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42"
        webm = b"\x1a\x45\xdf\xa3\x9f\x42\x82\x84webm"
        for raw, mime in [(mp4, "video/mp4"), (webm, "video/webm")]:
            self.assertEqual(media.inspect_media(base64.b64encode(raw))[0], mime)

    def test_reject_active_invalid_and_oversized(self):
        for raw in (b"<svg><script/></svg>", b"<html>test</html>", b"not media"):
            with self.assertRaises(ValueError):
                media.inspect_media(base64.b64encode(raw))
        with self.assertRaises(ValueError):
            media.inspect_media("!")
        with self.assertRaises(ValueError):
            media.inspect_media(b"A" * (((media.MAX_BYTES + 2) // 3) * 4 + 4))

    def test_clear(self):
        self.assertEqual(media.inspect_media(False), (False, False))


if __name__ == "__main__":
    unittest.main()
