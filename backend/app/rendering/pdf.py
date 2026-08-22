"""SVG -> PDF rendering.

The SVG is the canonical visual template; PDF is just a distribution format
(and the original SVG is preserved internally).

Backend strategy:
  - Primary: svglib + reportlab (pure-Python, no native deps). The QR (a
    data-URI <image>) is stripped from the SVG for svglib and re-composited as
    a real PNG via reportlab so the printed PDF still has a scannable code.
  - Fallback: cairosvg (requires native Cairo) if available.

The PDF page uses the same 1123x794 coordinate space as the SVG viewBox, so the
QR lands at the same spot as in the template.
"""
from __future__ import annotations

import io
import os
import re
import tempfile

from reportlab.lib.pagesizes import landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as _canvas
from svglib.svglib import svg2rlg
from reportlab.graphics import renderPDF


def svg_to_pdf(svg_text: str, qr_bytes: bytes | None = None) -> bytes:
    # Remove the inline data-URI <image> (svglib cannot render it); we
    # re-draw the QR as a real image afterward.
    svg_no_img = re.sub(r"<image[^>]*/>", "", svg_text)

    fd, tmp = tempfile.mkstemp(suffix=".svg")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(svg_no_img)
        drawing = svg2rlg(tmp)
    finally:
        os.unlink(tmp)

    if drawing is None:
        raise RuntimeError("SVG failed to parse for PDF render")

    w, h = 1123, 794
    buf = io.BytesIO()
    c = _canvas.Canvas(buf, pagesize=landscape((w, h)))
    renderPDF.draw(drawing, c, 0, 0)

    if qr_bytes:
        img = ImageReader(io.BytesIO(qr_bytes))
        # SVG coords: x=900 y=500 w=151 h=151 (origin top-left).
        # reportlab origin is bottom-left -> y' = h - (y + h_img)
        qr_size = 151
        c.drawImage(img, 900, h - 500 - qr_size, qr_size, qr_size, mask="auto")

    c.showPage()
    c.save()
    return buf.getvalue()
