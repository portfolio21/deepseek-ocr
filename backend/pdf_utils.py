"""
pdf_utils.py
------------
Helpers for turning an uploaded PDF into images so each page can be sent to
the OCR model one at a time.

Uses pdf2image, which is a thin wrapper around the external 'poppler' tool.
Poppler is NOT a Python package -- it must be installed separately on your
system (see the README troubleshooting section). On Windows it often is not
on PATH, so we allow pointing at it with the POPPLER_PATH environment variable.
"""

import io
import os
from typing import List

from pdf2image import convert_from_path
from PIL import Image

# ---------------------------------------------------------------------------
# Configuration (overridable via environment variables)
# ---------------------------------------------------------------------------

# On Windows, set this to the poppler 'bin' folder, e.g.:
#   set POPPLER_PATH=C:\poppler\Library\bin
# Leave unset on macOS/Linux if poppler is installed normally (it's on PATH).
POPPLER_PATH = os.getenv("POPPLER_PATH") or None

# Rendering resolution. Higher = sharper text (better OCR) but slower and more
# memory. 200 is a good balance for documents; bump to 300 for tiny text.
PDF_DPI = int(os.getenv("PDF_DPI", "200"))


class PDFConversionError(Exception):
    """Raised when a PDF cannot be converted into images."""

    pass


def convert_pdf_to_images(pdf_path: str, dpi: int = PDF_DPI) -> List[Image.Image]:
    """
    Convert every page of a PDF file into a list of PIL images.

    Args:
        pdf_path: Path to a PDF file on disk.
        dpi:      Rendering resolution (dots per inch).

    Returns:
        One PIL.Image per page, in order.

    Raises:
        PDFConversionError: If poppler is missing or the PDF is unreadable.
    """
    try:
        images = convert_from_path(pdf_path, dpi=dpi, poppler_path=POPPLER_PATH)
    except Exception as exc:
        # The most common cause by far is a missing poppler install, so we
        # point the user straight at the fix instead of leaking a raw traceback.
        raise PDFConversionError(
            "Failed to convert the PDF to images. This usually means 'poppler' "
            "is not installed or not on your PATH. See the 'PDF conversion "
            f"errors' part of the README troubleshooting section. Details: {exc}"
        ) from exc

    return images


def pil_image_to_png_bytes(image: Image.Image) -> bytes:
    """
    Convert a PIL image into PNG bytes -- the format we hand to the OCR model.

    We always go through PNG (lossless) so we never introduce JPEG artifacts
    that could hurt text recognition.
    """
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
