"""Step 1: reject unsupported, oversized and unreadable files."""

from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

MAX_FILE_SIZE_MB = 10
MAX_PAGES = 5


class InputError(Exception):
    pass


def check_input(path: Path, max_mb: float = MAX_FILE_SIZE_MB, max_pages: int = MAX_PAGES) -> str:
    """Return the media type, detected from the content and not the extension."""
    if not path.is_file():
        raise InputError(f"File not found: {path}")
    if path.stat().st_size > max_mb * 1024 * 1024:
        raise InputError(f"File is over {max_mb:g} MB")
    with path.open("rb") as handle:
        head = handle.read(8)

    if head.startswith(b"%PDF-"):
        _check_pdf(path, max_pages)
        return "application/pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        media_type = "image/png"
    elif head.startswith(b"\xff\xd8\xff"):
        media_type = "image/jpeg"
    else:
        raise InputError("Unsupported file type: use PDF, PNG or JPG")

    try:
        with Image.open(path) as image:
            image.load()
    except (OSError, Image.DecompressionBombError) as error:
        raise InputError("Image is damaged or too large to read") from error
    return media_type


def _check_pdf(path: Path, max_pages: int) -> None:
    try:
        document = pdfium.PdfDocument(path)
        pages = len(document)
        document.close()
    except pdfium.PdfiumError as error:
        raise InputError("PDF is damaged or password-protected") from error
    if pages == 0:
        raise InputError("PDF has no pages")
    if pages > max_pages:
        raise InputError(f"PDF has {pages} pages; the limit is {max_pages}")
