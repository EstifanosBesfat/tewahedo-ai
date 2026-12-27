"""Draw one book page as a small picture."""

from __future__ import annotations

import threading
from pathlib import Path

PAGE_IMAGE_DPI = 130
# Up to ten times smaller than PNG for a scanned page, which matters on a phone.
PAGE_IMAGE_QUALITY = 70
# PyMuPDF must not draw from two threads at once.
_lock = threading.Lock()


def draw_page(pdf: Path, page: int) -> bytes | None:
    """The page as a JPEG, without any highlight on it. None when there is no such page."""

    # Online the pictures are ready-made, so the server never needs PyMuPDF.
    import pymupdf

    with _lock, pymupdf.open(pdf) as document:
        if not 1 <= page <= document.page_count:
            return None
        picture = document[page - 1].get_pixmap(dpi=PAGE_IMAGE_DPI, alpha=False)
        return picture.tobytes("jpeg", jpg_quality=PAGE_IMAGE_QUALITY)
