"""Application configuration.

All secrets are read from environment / .env. The issuer private key is stored
as a protected file (never in the database, never as plaintext in .env for
production). For production, swap the file-based signer for a KMS/HSM-backed
signer (see app/crypto/signer.py -> IssuerSigner interface).
"""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    admin_api_token: str = "dev-admin-token-change-me"
    database_url: str = "sqlite:///./oxiverse_certs.db"

    @property
    def resolved_database_url(self) -> str:
        """Database URL with backend-appropriate connect args / SSL.

        Supabase (and most managed Postgres) require TLS, so we force
        sslmode=require on Postgres URLs that don't already specify it.
        """
        url = self.database_url
        if url.startswith("postgresql+psycopg2://"):
            url = "postgresql+psycopg://" + url[len("postgresql+psycopg2://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        if "sslmode=" not in url:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}sslmode=require"
        return url

    issuer_name: str = "Oxiverse Systems"
    issuer_legal_name: str = "Oxiverse Systems LLP"

    # Resolved to an absolute path inside the backend dir by default so the key
    # never leaks into frontend bundles.
    issuer_key_path: str = str(BACKEND_DIR / "issuer_key.pem")

    verify_base_url: str = "https://verify.oxiverse.com"

    # WebAuthn RP origin. In prod this is the public verify site
    # (https://verify.oxiverse.com). In local dev the browser ceremony runs on
    # the Next.js dev origin (http://localhost:3001), and WebAuthn requires the
    # RP ID to be a registrable-domain *suffix* of the origin host — so for
    # localhost dev we MUST set this to the dev origin (rp_id becomes
    # "localhost"), NOT verify.oxiverse.com (which is not a suffix of localhost).
    webauthn_origin: str = "http://localhost:3001"

    # Supabase Auth (Phase 5). All optional: if unset, the backend runs in PoC
    # mode using the dev admin bearer token and placeholder profiles.
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""  # used to verify user JWTs server-side

    # Closed admin allowlist: only these emails may hold a Supabase account.
    # Public signup MUST also be disabled in the Supabase dashboard; this is
    # defense-in-depth so the backend refuses non-allowlisted signups even if
    # the dashboard toggle is ever re-enabled.
    admin_allowlist: list[str] = [
        "prasanna@oxiverse.com",
        "likhith@oxiverse.com",
        "niranjan@oxiverse.com",
    ]

    template_dir: Path = BACKEND_DIR / "app" / "templates"
    output_dir: str = str(BACKEND_DIR / "output")


settings = Settings()
