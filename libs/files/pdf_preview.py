"""PDF → picture: the first page as a JPEG (fix-3, owner 2026-07-30).

Owner's rule: a PASSPORT on a card is always a FACE. Analyses inside a topic
stay whatever they arrived as — documents, batches, scans — but the passport a
doctor or a lab operator decides by must be visible without downloading
anything.

A passport that arrives as a PDF scan cannot become a photo by re-upload: the
bytes are a document, and Telegram will not draw them. So the first page is
RENDERED here and the rendering is what rides out as the photo. The original
file keeps living in the archive untouched — this is a preview, never a
replacement.

pypdfium2 (BSD/Apache, self-contained wheels — no poppler, no system binaries)
+ Pillow for the JPEG encode.
"""

from __future__ import annotations

from io import BytesIO
from typing import Final

import pypdfium2 as pdfium
import structlog
from PIL import UnidentifiedImageError

logger = structlog.get_logger(__name__)

# 2× the page's natural size: a passport scan stays readable after Telegram's
# own re-compression without pushing the upload into the 10 MB photo cap.
_RENDER_SCALE: Final = 2.0
_JPEG_QUALITY: Final = 85
# Telegram rejects a photo whose sides sum above 10000 px; a scan rendered at
# 2× stays far below, but a poster-sized page would not.
_MAX_SIDE_SUM: Final = 10_000


def first_page_jpeg(data: bytes) -> bytes | None:
    """The PDF's first page as JPEG bytes, or None when it cannot be drawn.

    None is a normal answer — an encrypted file, a corrupt upload, an empty
    document. The caller then posts the PDF as a document, exactly as before:
    a preview that fails must never cost the card itself.
    """
    try:
        doc = pdfium.PdfDocument(data)
        if len(doc) == 0:
            logger.warning("pdf_preview_failed", reason="no_pages")
            return None
        image = doc[0].render(scale=_RENDER_SCALE).to_pil().convert("RGB")
        if sum(image.size) > _MAX_SIDE_SUM:
            image.thumbnail((_MAX_SIDE_SUM // 2, _MAX_SIDE_SUM // 2))
        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=_JPEG_QUALITY)
    except (pdfium.PdfiumError, UnidentifiedImageError, OSError, ValueError) as exc:
        # pdfium raises PdfiumError on encrypted/corrupt files; Pillow raises
        # OSError/UnidentifiedImageError on an undecodable bitmap. Neither is
        # ours to fix at render time — degrade to the document post.
        logger.warning("pdf_preview_failed", reason=str(exc))
        return None
    rendered = buffer.getvalue()
    logger.info("pdf_preview_rendered", bytes=len(rendered), size=image.size)
    return rendered


def is_pdf(mime: str | None) -> bool:
    """Whether this mime is a PDF — the one place the string is spelled."""
    return mime is not None and mime.startswith("application/pdf")


__all__ = ["first_page_jpeg", "is_pdf"]
