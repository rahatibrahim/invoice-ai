import io

import pytest
from PIL import Image
from reportlab.pdfgen import canvas

from invoice_ai.input_check import InputError, check_input
from invoice_ai.preprocess import MAX_LONG_EDGE, prepare


def make_pdf(path, pages):
    pdf = canvas.Canvas(str(path))
    for _ in range(pages):
        pdf.drawString(10, 10, "x")
        pdf.showPage()
    pdf.save()
    return path


def test_type_comes_from_content_not_extension(tmp_path):
    assert check_input(make_pdf(tmp_path / "invoice.png", 1)) == "application/pdf"


@pytest.mark.parametrize("content", [b"hello", b"%PDF-broken", b"\x89PNG\r\n\x1a\nbroken", b""])
def test_bad_files_are_rejected(tmp_path, content):
    path = tmp_path / "bad.pdf"
    path.write_bytes(content)
    with pytest.raises(InputError):
        check_input(path)


def test_limits(tmp_path):
    assert check_input(make_pdf(tmp_path / "five.pdf", 5))
    with pytest.raises(InputError, match="6 pages"):
        check_input(make_pdf(tmp_path / "six.pdf", 6))
    with pytest.raises(InputError, match="MB"):
        check_input(tmp_path / "five.pdf", max_mb=0.0001)


def test_small_upright_image_is_unchanged(tmp_path):
    path = tmp_path / "small.png"
    Image.new("RGB", (100, 50), "white").save(path)
    assert prepare(path, "image/png").data == path.read_bytes()


def test_image_is_turned_upright_and_shrunk(tmp_path):
    path = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # stored sideways
    Image.new("RGB", (4000, 2000), "white").save(path, exif=exif)
    with Image.open(io.BytesIO(prepare(path, "image/jpeg").data)) as image:
        assert image.size == (MAX_LONG_EDGE // 2, MAX_LONG_EDGE)
