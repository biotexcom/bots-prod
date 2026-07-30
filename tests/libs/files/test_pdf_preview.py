"""PDF → picture (fix-3, owner 2026-07-30: «на карточке паспорт должен быть
фото, не документ»).

A passport that arrives as a PDF scan cannot become a photo by re-upload — the
bytes are a document and Telegram will not draw them. Its first page is
rendered instead, and the rendering is what rides out.
"""

from __future__ import annotations

from libs.files.pdf_preview import first_page_jpeg, is_pdf

# A real one-page PDF built by hand — no fixture file, no external tool.
_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 100]/Contents 4 0 R"
    b"/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
    b"4 0 obj<</Length 44>>stream\n"
    b"BT /F1 24 Tf 20 40 Td (PASSPORT) Tj ET\n"
    b"endstream endobj\n"
    b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
    b"trailer<</Root 1 0 R>>\n"
)

_JPEG_MAGIC = b"\xff\xd8\xff"


def test_a_pdf_scan_becomes_a_real_jpeg() -> None:
    out = first_page_jpeg(_PDF)

    assert out is not None
    assert out.startswith(_JPEG_MAGIC)  # a picture Telegram will actually draw
    assert len(out) > 1000  # a rendered page, not an empty canvas


def test_garbage_is_a_none_not_a_crash() -> None:
    # An upload that is not a PDF at all — the caller then posts the document
    # exactly as before; a failed preview must never cost the card.
    assert first_page_jpeg(b"this is not a pdf") is None


def test_an_empty_body_is_a_none() -> None:
    assert first_page_jpeg(b"") is None


def test_a_truncated_pdf_is_a_none() -> None:
    assert first_page_jpeg(_PDF[:60]) is None


def test_is_pdf_knows_its_one_string() -> None:
    assert is_pdf("application/pdf") is True
    assert is_pdf("application/pdf; charset=binary") is True
    assert is_pdf("image/jpeg") is False
    assert is_pdf(None) is False
