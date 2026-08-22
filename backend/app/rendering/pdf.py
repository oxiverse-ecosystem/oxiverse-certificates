"""SVG -> PDF rendering.

The SVG (with the QR already embedded at rect49) is the canonical visual
template; PDF is just a distribution format (and the original SVG is preserved
internally).

Backend strategy (best available is picked automatically):
  - Primary: Inkscape (installed on the dev/build machine) — pixel-perfect for
    the authored Inkscape template.
  - Fallback 1: resvg-py (pure wheel, no system deps).
  - Fallback 2: svglib + reportlab (pure-Python, no native deps).
"""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import tempfile

_MM_TO_PX = 96.0 / 25.4


def _normalize_units(svg_text: str) -> str:
    svg_text = re.sub(r'width="([\d.]+)mm"', r'width="\1"', svg_text)
    svg_text = re.sub(r'height="([\d.]+)mm"', r'height="\1"', svg_text)
    return svg_text


def _find_inkscape() -> str | None:
    candidates = [
        shutil.which("inkscape"),
        r"C:\Program Files\Inkscape\bin\inkscape.exe",
        r"C:\Program Files (x86)\Inkscape\bin\inkscape.exe",
    ]
    for c in candidates:
        if c and shutil.which(c) is not None or (c and os.path.isfile(c)):
            return c if os.path.isfile(c) else c
    # Re-check with is_file for the absolute windows paths
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


def svg_to_pdf(svg_text: str, qr_bytes: bytes | None = None) -> bytes:
    """Render ``svg_text`` (QR already embedded) to PDF bytes."""
    # 1. Inkscape (preferred, pixel-perfect for the authored template).
    ink = _find_inkscape()
    if ink:
        fd, tmp = tempfile.mkstemp(suffix=".svg")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(svg_text)
            out = tmp + ".pdf"
            res = subprocess.run(
                [ink, "--export-type=pdf", f"--export-filename={out}", tmp],
                capture_output=True, text=True,
            )
            if res.returncode == 0 and os.path.isfile(out):
                data = open(out, "rb").read()
                os.unlink(out)
                return data
        finally:
            os.unlink(tmp)

    # 2. resvg-py fallback.
    try:
        import resvg_py

        norm = _normalize_units(svg_text)
        width_px = max(1, round(float(re.search(r'width="([\d.]+)"', norm).group(1)) * 300 / 25.4))
        data = resvg_py.svg_to_bytes(svg_string=norm, width=width_px)
        img = io.BytesIO(data)
        from PIL import Image

        pil = Image.open(img).convert("RGB")
        buf = io.BytesIO()
        pil.save(buf, "PDF", resolution=300)
        return buf.getvalue()
    except Exception:
        pass

    # 3. svglib + reportlab fallback (strips the embedded image; QR may be absent
    #    in this path, but the PDF still renders the certificate body).
    from reportlab.lib.pagesizes import landscape
    from reportlab.pdfgen import canvas as _canvas
    from svglib.svglib import svg2rlg
    from reportlab.graphics import renderPDF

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
    buf = io.BytesIO()
    c = _canvas.Canvas(buf, pagesize=landscape((1123, 794)))
    renderPDF.draw(drawing, c, 0, 0)
    c.showPage()
    c.save()
    return buf.getvalue()
