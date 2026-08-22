"""QR code generation (true black & white) with the Oxiverse logo stamped in.

Adopted from the original Oxiverse certificate_generator: the QR encodes ONLY a
tiny verification URL, rendered as pure #000000 on #FFFFFF (max print/scanner
contrast), with the Oxiverse logo stamped in the centre on a clean white chip.

    https://verify.oxiverse.com/c/OXI-INT-2026-8F4K29

This keeps the QR small and lets the verification server own revocation,
status updates, and corrections without changing the printed certificate.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path

import segno
from PIL import Image, ImageDraw

from app.config import settings

# --- Geometry -----------------------------------------------------------------
TARGET_INNER_PX = 720
QUIET_ZONE = 4  # modules of white quiet zone around the code
CHIP_FRACTION = 0.24  # logo chip covers this fraction of the QR image
LOGO_FRACTION = 0.9   # logo fills this fraction of the chip
CHIP_RADIUS_FRACTION = 0.22

DEFAULT_CHIP_FILL = (255, 255, 255, 255)
DARK = (0, 0, 0, 255)
LIGHT = (255, 255, 255, 255)

_LOGO_DIR = settings.template_dir / "static"
_LOGO_VARIANTS = {
    "bw": _LOGO_DIR / "oxiverse-logo-bw.svg",
    "black": _LOGO_DIR / "oxiverse-logo-black.svg",
    "white": _LOGO_DIR / "oxiverse-logo-white.svg",
    "grayscale": _LOGO_DIR / "oxiverse-logo-grayscale.svg",
    "color": _LOGO_DIR / "oxiverse-logo-cleaned.svg",
}


def _scale_for_target(qr, target_inner_px: int) -> int:
    w, h = qr.symbol_size()
    total_modules = max(w, h) + 2 * QUIET_ZONE
    return max(8, round(target_inner_px / total_modules))


def _rasterize_logo_svg(logo_path: Path, size: int) -> Image.Image:
    """Rasterize an SVG logo to a square RGBA PIL image (Inkscape if present)."""
    svg_text = Path(logo_path).read_text(encoding="utf-8")
    # Try Inkscape (installed on the dev machine) first; the logo is simple art.
    import shutil
    import subprocess

    ink = shutil.which("inkscape") or r"C:\Program Files\Inkscape\bin\inkscape.exe"
    if Path(ink).is_file():
        import os

        work = Path(os.environ.get("TEMP", Path.home())) / f"_oxlogo_{os.getpid()}.svg"
        out = work.with_suffix(".png")
        work.write_text(svg_text, encoding="utf-8")
        try:
            res = subprocess.run(
                [ink, "--export-type=png", f"--export-width={size}", f"--export-filename={out}", str(work)],
                capture_output=True, text=True,
            )
            if res.returncode == 0 and out.is_file():
                return Image.open(out).convert("RGBA")
        finally:
            work.unlink(missing_ok=True)
            out.unlink(missing_ok=True)
    raise RuntimeError("Inkscape required to rasterize the Oxiverse logo QR chip.")


def _load_logo(logo_path: Path, chip_px: int) -> Image.Image:
    return _rasterize_logo_svg(Path(logo_path), size=round(chip_px * 1.5))


def _paste_chip(img: Image.Image, logo: Image.Image, chip_px: int, chip_fill) -> None:
    chip = Image.new("RGBA", (chip_px, chip_px), (0, 0, 0, 0))
    radius = max(4, int(chip_px * CHIP_RADIUS_FRACTION))
    if chip_fill:
        ImageDraw.Draw(chip).rounded_rectangle(
            [0, 0, chip_px - 1, chip_px - 1], radius, fill=chip_fill
        )
    max_logo = int(chip_px * LOGO_FRACTION)
    ratio = min(max_logo / logo.width, max_logo / logo.height, 1.0)
    w = max(4, int(logo.width * ratio))
    h = max(4, int(logo.height * ratio))
    logo = logo.resize((w, h), Image.LANCZOS)
    chip.alpha_composite(logo, ((chip_px - w) // 2, (chip_px - h) // 2))
    pos = ((img.width - chip_px) // 2, (img.height - chip_px) // 2)
    img.alpha_composite(chip, pos)


def build_qr_with_logo(verify_url: str, logo_variant: str = "bw", *, chip_bg: str = "white") -> Image.Image:
    """Return a PIL RGBA image of the QR code (true B&W) with the logo chip."""
    qr = segno.make(verify_url, error="h")
    scale = _scale_for_target(qr, TARGET_INNER_PX)
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=scale, border=QUIET_ZONE, dark=DARK, light=LIGHT)
    img = Image.open(buf).convert("RGBA")

    if logo_variant in ("plain", "none", ""):
        return img

    logo_path = _LOGO_VARIANTS.get(logo_variant, _LOGO_VARIANTS["bw"])
    if logo_path is None or not Path(logo_path).is_file():
        return img
    logo = _load_logo(logo_path, max(16, int(min(img.size) * CHIP_FRACTION)))
    fill = DEFAULT_CHIP_FILL if chip_bg == "white" else {
        "blue": (12, 43, 130, 255), "black": (17, 24, 39, 255),
        "transparent": None, "none": None,
    }.get(chip_bg, DEFAULT_CHIP_FILL)
    _paste_chip(img, logo, max(16, int(min(img.size) * CHIP_FRACTION)), chip_fill=fill)
    return img


def qr_png_bytes(url: str, *, logo_variant: str = "bw", chip_bg: str = "white") -> bytes:
    """PNG bytes of the true-B&W QR (optionally with logo chip)."""
    img = build_qr_with_logo(url, logo_variant, chip_bg=chip_bg)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def qr_png_data_uri(url: str, *, logo_variant: str = "bw", chip_bg: str = "white") -> str:
    b64 = base64.b64encode(qr_png_bytes(url, logo_variant=logo_variant, chip_bg=chip_bg)).decode()
    return f"data:image/png;base64,{b64}"


# Backwards-compatible default export used by the service (true B&W, Oxiverse logo).
def qr_png_bytes_default(url: str) -> bytes:
    return qr_png_bytes(url, logo_variant="bw", chip_bg="white")
