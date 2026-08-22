"""SVG certificate renderer.

The visual template (certificate_v1.svg) lives SEPARATELY from the credential
data. Placeholders `{{placeholder}}` are substituted with recipient/credential
data. The QR data-URI is injected into the template's <image href>.

Keeping template and data apart lets us change the design (template_version
2.0) without touching the signed credential record.
"""
from __future__ import annotations

import html
from pathlib import Path

from app.config import settings

PLACEHOLDERS = [
    "recipient_name",
    "achievement_title",
    "achievement_description",
    "certificate_id",
    "issued_date",
    "issuer_name",
    "issuer_legal_name",
    "verify_url",
    "qr_data_uri",
    "status_label",
    "credential_id",
]


def render_svg(template_name: str, data: dict) -> str:
    path = Path(settings.template_dir) / template_name
    template = path.read_text(encoding="utf-8")
    for key in PLACEHOLDERS:
        # XML-escape substituted values so data like "Training & Validation"
        # cannot break the SVG (and cannot inject markup).
        template = template.replace("{{" + key + "}}", html.escape(str(data.get(key, ""))))
    return template
