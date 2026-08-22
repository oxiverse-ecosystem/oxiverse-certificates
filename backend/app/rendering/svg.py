"""SVG certificate renderer (Oxiverse Inkscape template).

Adopted from the original certificate_generator: the visual template
(``static/certificate.svg``) lives SEPARATELY from the credential data, and the
QR PNG is stamped inside the template's ``rect49`` QR box.

The engine's generic VC fields are mapped onto the template's placeholder names:
  recipient_name, certificate_id, issued_date, issuer_name, issuer_legal_name,
  verify_url, status_label, achievement title/description. The internship-era
  fields (DOJ/DOE/DURATION/MISSION_GIVEN/KEY_CONTRIBUTIONS/PROGRAM) are filled
  from the achievement where available, else left as the template default.

Keeping template and data apart lets us change the design (template_version 2.0)
without touching the signed credential record.
"""
from __future__ import annotations

import base64
import html
import re
from pathlib import Path

from app.config import settings

_TEMPLATE = "certificate.svg"  # lives in static/ alongside logo variants

# Template placeholder -> engine data key (or literal fallback).
_PLACEHOLDERS = {
    "{{recipient_name}}": "recipient_name",
    "{{CREDENTIAL_ID}}": "certificate_id",
    "{{ISSUED_DATE}}": "issued_date",
    "{{DOJ}}": "date_of_joining",
    "{{DOE}}": "date_of_ending",
    "{{DURATION}}": "duration",
    "{{MISSION_GIVEN}}": "mission_given",
    "{{KEY_CONTRIBUTIONS}}": "key_contributions",
    "{{PROGRAM}}": "program",
    # The original Inkscape template has a stray-brace typo for duration; accept both forms.
    "{{DURATION}}": "duration",
    "{DURATION}}": "duration",
    "{{issuer_name}}": "issuer_name",
    "{{issuer_legal_name}}": "issuer_legal_name",
    "{{verify_url}}": "verify_url",
    "{{status_label}}": "status_label",
    "{{achievement_title}}": "achievement_title",
    "{{achievement_description}}": "achievement_description",
    "{{VALID_FROM}}": "valid_from",
    "{{EXPIRES_AT}}": "expires_at",
}

_QR_BOX_RE = re.compile(
    r'<rect\b(?=[^>]*\bid\s*=\s*"rect49")[^>]*/>', re.DOTALL
)
_QR_BOX_MARGIN_MM = 1.2
_ATTR_RE = re.compile(r'\b(x|y|width|height)="([\d.]+)"')


def render_svg(data: dict, *, template_name: str = _TEMPLATE) -> str:
    """Substitute placeholders and embed the QR PNG into rect49."""
    template_path = settings.template_dir / "static" / template_name
    template = Path(template_path).read_text(encoding="utf-8")

    for placeholder, key in _PLACEHOLDERS.items():
        value = data.get(key, "")
        template = template.replace(placeholder, html.escape(str(value)))

    # Embed QR (true B&W logo QR) at the rect49 box, if provided.
    qr_png = data.get("qr_png")
    if qr_png:
        template = _embed_qr(template, qr_png)
    return template


def _embed_qr(svg_text: str, qr_png: bytes) -> str:
    match = _QR_BOX_RE.search(svg_text)
    if not match:
        # No QR box in this template; skip embedding (template carries its own).
        return svg_text
    rect = match.group(0)
    attrs = {k: float(v) for k, v in _ATTR_RE.findall(rect)}
    if not {"x", "y", "width", "height"} <= set(attrs):
        return svg_text
    size = min(attrs["width"], attrs["height"]) - _QR_BOX_MARGIN_MM
    if size <= 0:
        return svg_text
    x = attrs["x"] + (attrs["width"] - size) / 2
    y = attrs["y"] + (attrs["height"] - size) / 2
    data_uri = "data:image/png;base64," + base64.b64encode(qr_png).decode("ascii")
    image = (
        f'<image\n  id="qr_code"\n  xlink:href="{data_uri}"\n'
        f'  x="{x:.4f}"\n  y="{y:.4f}"\n  width="{size:.4f}"\n  height="{size:.4f}"\n'
        f'  preserveAspectRatio="xMidYMid meet" />'
    )
    return svg_text[: match.start()] + image + rect + svg_text[match.end():]
