// Frontend API client for Oxiverse Certificates backend.
// Backend is the brain/trust layer; this is the "face".

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

export interface VerificationResult {
  certificate_id: string;
  credential_id: string;
  status: "ACTIVE" | "SUSPENDED" | "REVOKED" | "EXPIRED";
  signature_valid: boolean;
  recipient_name: string;
  achievement_title: string;
  issuer_name: string;
  issued_at: string;
  expires_at: string | null;
  revoked_at: string | null;
  revocation_reason: string | null;
  cryptosuite?: string | null;
  issuer_did_key?: string | null;
  contexts?: string[] | null;
}

export interface CertificateSummary {
  certificate_id: string;
  credential_id: string;
  recipient_name: string;
  certificate_type: string;
  status: string;
  issued_at: string;
  template_version: string;
  credential_version: string;
}

function adminToken(): string {
  return localStorage.getItem("oxi_admin_token") || "";
}

async function jsonOrThrow(res: Response) {
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json();
}

// Public verification (no auth) — what a QR scan resolves to.
export async function verifyCertificate(
  certificateId: string
): Promise<VerificationResult> {
  const res = await fetch(`${API_BASE}/c/${encodeURIComponent(certificateId)}`);
  return jsonOrThrow(res);
}

export async function adminCheck(): Promise<boolean> {
  const res = await fetch(`${API_BASE}/admin/me`, {
    headers: { Authorization: `Bearer ${adminToken()}` },
  });
  return res.ok;
}

export async function adminLogin(token: string): Promise<boolean> {
  // Verify token server-side before storing locally.
  const res = await fetch(`${API_BASE}/admin/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (res.ok) {
    localStorage.setItem("oxi_admin_token", token);
    return true;
  }
  return false;
}

export function adminLogout() {
  localStorage.removeItem("oxi_admin_token");
}

export async function listCertificates(): Promise<CertificateSummary[]> {
  const res = await fetch(`${API_BASE}/admin/certificates`, {
    headers: { Authorization: `Bearer ${adminToken()}` },
  });
  return jsonOrThrow(res);
}

export async function issueCertificate(payload: {
  recipient_id: string;
  recipient_name: string;
  certificate_type: string;
  achievement: { type: string; title: string; description: string };
  valid_from?: string;
  expires_at?: string;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/admin/certificates`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${adminToken()}`,
    },
    body: JSON.stringify(payload),
  });
  return jsonOrThrow(res);
}

export async function revokeCertificate(
  certificateId: string,
  reason?: string
): Promise<any> {
  const res = await fetch(
    `${API_BASE}/admin/certificates/${encodeURIComponent(certificateId)}/revoke`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${adminToken()}`,
      },
      body: JSON.stringify({ reason: reason || "admin revoke", actor: "admin" }),
    }
  );
  return jsonOrThrow(res);
}

export async function suspendCertificate(
  certificateId: string,
  reason?: string
): Promise<any> {
  const res = await fetch(
    `${API_BASE}/admin/certificates/${encodeURIComponent(certificateId)}/suspend`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${adminToken()}`,
      },
      body: JSON.stringify({ reason: reason || "admin suspend", actor: "admin" }),
    }
  );
  return jsonOrThrow(res);
}

export async function restoreCertificate(certificateId: string): Promise<any> {
  const res = await fetch(
    `${API_BASE}/admin/certificates/${encodeURIComponent(certificateId)}/restore`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${adminToken()}` },
    }
  );
  return jsonOrThrow(res);
}

export function pdfUrl(certificateId: string): string {
  return `${API_BASE}/admin/certificates/${encodeURIComponent(
    certificateId
  )}/download.pdf?token=${encodeURIComponent(adminToken())}`;
}

export function svgUrl(certificateId: string): string {
  return `${API_BASE}/admin/certificates/${encodeURIComponent(
    certificateId
  )}/download.svg?token=${encodeURIComponent(adminToken())}`;
}

export function credentialUrl(certificateId: string): string {
  return `${API_BASE}/admin/certificates/${encodeURIComponent(
    certificateId
  )}/credential.json?token=${encodeURIComponent(adminToken())}`;
}

export function qrUrl(certificateId: string): string {
  return `${API_BASE}/c/${encodeURIComponent(certificateId)}/qr.png`;
}

// --- Holder verification (WebAuthn / passkeys, Phase 6) -------------------
export interface HolderVerifyResult {
  ok: boolean;
  holder_verified: boolean;
  recipient_user_id: string;
  certificate_id: string;
  verified_at: string;
}

export async function holderRegisterOptions(
  recipientUserId: string,
  recipientName: string
) {
  const res = await fetch(`${API_BASE}/holder/webauthn/register/options`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ recipient_user_id: recipientUserId, recipient_name: recipientName }),
  });
  return jsonOrThrow(res);
}

export async function holderRegister(
  recipientUserId: string,
  recipientName: string,
  credential: unknown
) {
  const res = await fetch(`${API_BASE}/holder/webauthn/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ recipient_user_id: recipientUserId, recipient_name: recipientName, credential }),
  });
  return jsonOrThrow(res);
}

export async function holderLoginOptions(recipientUserId: string) {
  const res = await fetch(`${API_BASE}/holder/webauthn/login/options`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ recipient_user_id: recipientUserId }),
  });
  return jsonOrThrow(res);
}

export async function holderLoginVerify(
  recipientUserId: string,
  certificateId: string,
  credential: unknown
): Promise<HolderVerifyResult> {
  const res = await fetch(`${API_BASE}/holder/webauthn/login/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      recipient_user_id: recipientUserId,
      certificate_id: certificateId,
      credential,
    }),
  });
  return jsonOrThrow(res);
}
