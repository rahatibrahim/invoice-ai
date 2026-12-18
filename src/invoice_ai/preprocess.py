"""Step 2: prepare the file for the extractor.

PDFs are sent unchanged. Images are turned upright and shrunk only when they are
larger than the model can use.
"""

import io
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

MAX_LONG_EDGE = 2576
_ORIENTATION_TAG = 0x0112


@dataclass(frozen=True)
class PreparedDocument:
    media_type: str
    data: bytes


def prepare(path: Path, media_type: str) -> PreparedDocument:
    data = path.read_bytes()
    if media_type == "application/pdf":
        return PreparedDocument(media_type, data)

    with Image.open(io.BytesIO(data)) as image:
        rotated = image.getexif().get(_ORIENTATION_TAG, 1) != 1
        if not rotated and max(image.size) <= MAX_LONG_EDGE:
            return PreparedDocument(media_type, data)
        upright = ImageOps.exif_transpose(image)
        upright.thumbnail((MAX_LONG_EDGE, MAX_LONG_EDGE), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        if media_type == "image/png":
            upright.save(buffer, "PNG")
        else:
            upright.convert("RGB").save(buffer, "JPEG", quality=92)
    return PreparedDocument(media_type, buffer.getvalue())
