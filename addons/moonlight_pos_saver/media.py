"""Inspect uploaded media without accepting active document formats."""
import base64
import binascii
import hashlib
import io
from PIL import Image

MAX_BYTES = 20 * 1024 * 1024
MIMES = {"image/png", "image/jpeg", "image/gif", "video/mp4", "video/webm"}
IMAGE_TYPES = {"PNG": "image/png", "JPEG": "image/jpeg", "GIF": "image/gif"}


def inspect_media(encoded):
    if not encoded:
        return False, False
    if len(encoded) > ((MAX_BYTES + 2) // 3) * 4:
        raise ValueError("The screensaver file must be 20 MB or smaller.")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError, binascii.Error) as exc:
        raise ValueError("The screensaver upload is not a valid file.") from exc
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("The screensaver file must be 20 MB or smaller.")

    mime = None
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format in IMAGE_TYPES and image.width * image.height <= 24_000_000:
                mime = IMAGE_TYPES[image.format]
                image.verify()
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        mime = None
    if not mime:
        # Only allow recognizable video containers; the browser decodes codecs.
        if len(raw) >= 24 and raw[4:8] == b"ftyp" and 16 <= int.from_bytes(raw[:4], "big") <= len(raw):
            mime = "video/mp4"
        elif raw.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in raw[:256]:
            mime = "video/webm"
    if not mime:
        raise ValueError("Upload a valid PNG, JPG, GIF, MP4 or WebM file.")
    return mime, hashlib.sha256(raw).hexdigest()
