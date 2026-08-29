// Frontend API client for Oxiverse Certificates backend.
// Backend is the brain/trust layer; this is the "face".
//
// Auth: when Supabase is configured, admin/holder calls send the Supabase-issued
// access token as a Bearer header (verified server-side by the backend). When
// Supabase is absent, we fall back to the PoC dev admin token (localStorage).

import { currentAccessToken } from "@/lib/supabase";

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

// Dev-token fallback (PoC mode only; Supabase disabled).
function devToken(): string {
  return localStorage.getItem("oxi_admin_token") || "";
}

// Resolves the auth header value: Supabase JWT if signed in, else dev token.
async function authHeader(): Promise<string> {
  const jwt = await currentAccessToken();
  if (jwt) return `Bearer ${jwt}`;
  return `Bearer ${devToken()}`;
}

async function jsonOrThrow(res: Response) {
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json();
}

// Wraps a fetch so network/CORS failures become a clean thrown Error (instead of
// an unhandled promise rejection / console "NetworkError"). Callers already
// catch, but this keeps the failure deterministic.
async function apiFetch(url: string, init?: RequestInit): Promise<Response> {
  try {
    return fetch(url, init);
  } catch (e: any) {
    throw new Error(`network: ${e?.message || e}`);
  }
}

// Public verification (no auth) — what a QR scan resolves to.
export async function verifyCertificate(
  certificateId: string
): Promise<VerificationResult> {
  const res = await apiFetch(`${API_BASE}/c/${encodeURIComponent(certificateId)}`);
  return jsonOrThrow(res);
}

export async function adminCheck(): Promise<boolean> {
  try {
    const res = await apiFetch(`${API_BASE}/admin/me`, {
      headers: { Authorization: await authHeader() },
    });
    return res.ok;
  } catch {
    return false;
  }
}

export async function adminLogin(token: string): Promise<boolean> {
  // Verify dev token server-side before storing locally (Supabase path uses the
  // Supabase session instead — see lib/auth-context.tsx).
  const res = await apiFetch(`${API_BASE}/admin/me`, {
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
  const res = await apiFetch(`${API_BASE}/admin/certificates`, {
    headers: { Authorization: await authHeader() },
  });
  return jsonOrThrow(res);
}

export async function issueCertificate(payload: {
  recipient_id: string;
  recipient_name: string;
  certificate_type: string;
  achievement: { type: string; title: string; description: string };
  internship?: {
    date_of_joining?: string;
    date_of_ending?: string;
    duration?: string;
    mission_given?: string;
    key_contributions?: string;
    program?: string;
  };
  valid_from?: string;
  expires_at?: string;
}): Promise<any> {
  const res = await apiFetch(`${API_BASE}/admin/certificates`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: await authHeader(),
    },
    body: JSON.stringify(payload),
  });
  return jsonOrThrow(res);
}

export async function revokeCertificate(
  certificateId: string,
  reason?: string
): Promise<any> {
  const res = await apiFetch(
    `${API_BASE}/admin/certificates/${encodeURIComponent(certificateId)}/revoke`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: await authHeader(),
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
  const res = await apiFetch(
    `${API_BASE}/admin/certificates/${encodeURIComponent(certificateId)}/suspend`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: await authHeader(),
      },
      body: JSON.stringify({ reason: reason || "admin suspend", actor: "admin" }),
    }
  );
  return jsonOrThrow(res);
}

export async function restoreCertificate(certificateId: string): Promise<any> {
  const res = await apiFetch(
    `${API_BASE}/admin/certificates/${encodeURIComponent(certificateId)}/restore`,
    {
      method: "POST",
      headers: { Authorization: await authHeader() },
    }
  );
  return jsonOrThrow(res);
}

// Secure download: fetch with the auth header and return a blob object URL
// (avoids leaking the JWT in a query string). Caller must revoke the URL.
export async function downloadBlob(
  certificateId: string,
  ext: "pdf" | "svg" | "json"
): Promise<string> {
  // Send the admin token as ?token= (not the Authorization header). This makes
  // it a simple CORS GET with no preflight, which avoids the header/cors
  // quirks some browsers hit on the Authorization header path.
  // require_admin_flex accepts both Authorization header and ?token=.
  // NOTE: the JSON route is /credential (no ".json" in the path) — some native
  // HTTP clients mangle a dotted path segment, so we avoid dots in the route.
  const seg = ext === "json" ? "credential" : `download.${ext}`;
  const jwt = await currentAccessToken();
  const dev = devToken();
  const token = jwt || dev;
  const url = `${API_BASE}/admin/certificates/${encodeURIComponent(certificateId)}/${seg}?cb=${Date.now()}${token ? `&token=${encodeURIComponent(token)}` : ""}`;
  const res = await apiFetch(url, { headers: { Origin: window.location.origin } });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status} ${url} :: ${body}`);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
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
  const res = await apiFetch(`${API_BASE}/holder/webauthn/register/options`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: await authHeader() },
    body: JSON.stringify({ recipient_user_id: recipientUserId, recipient_name: recipientName }),
  });
  return jsonOrThrow(res);
}

export async function holderRegister(
  recipientUserId: string,
  recipientName: string,
  credential: unknown
) {
  const res = await apiFetch(`${API_BASE}/holder/webauthn/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: await authHeader() },
    body: JSON.stringify({ recipient_user_id: recipientUserId, recipient_name: recipientName, credential }),
  });
  return jsonOrThrow(res);
}

export async function holderLoginOptions(recipientUserId: string) {
  const res = await apiFetch(`${API_BASE}/holder/webauthn/login/options`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: await authHeader() },
    body: JSON.stringify({ recipient_user_id: recipientUserId }),
  });
  return jsonOrThrow(res);
}

export async function holderLoginVerify(
  recipientUserId: string,
  certificateId: string,
  credential: unknown
): Promise<HolderVerifyResult> {
  const res = await apiFetch(`${API_BASE}/holder/webauthn/login/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: await authHeader() },
    body: JSON.stringify({
      recipient_user_id: recipientUserId,
      certificate_id: certificateId,
      credential,
    }),
  });
  return jsonOrThrow(res);
}

// --- Public holder verification (Option B: passkey IS the identity) ------
// No Supabase sign-in required. The server derives the recipient from the
// certificate and scopes the challenge to that recipient's passkeys.
export async function holderPublicOptions(certificateId: string) {
  const res = await apiFetch(`${API_BASE}/holder/webauthn/public/options`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ certificate_id: certificateId }),
  });
  return jsonOrThrow(res);
}

export async function holderPublicVerify(
  certificateId: string,
  credential: unknown
): Promise<HolderVerifyResult> {
  const res = await apiFetch(`${API_BASE}/holder/webauthn/public/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ certificate_id: certificateId, credential }),
  });
  return jsonOrThrow(res);
}

// --- Intern accounts (admin creates, intern logs in) ---------------------
export interface InternSummary {
  email: string;
  recipient_user_id: string;
  display_name: string;
  created_at: string | null;
}

export async function createIntern(email: string, name: string): Promise<any> {
  const res = await apiFetch(`${API_BASE}/admin/interns`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: await authHeader(),
    },
    body: JSON.stringify({ email, name }),
  });
  return jsonOrThrow(res);
}

export async function listInterns(): Promise<InternSummary[]> {
  const res = await apiFetch(`${API_BASE}/admin/interns`, {
    headers: { Authorization: await authHeader() },
  });
  return jsonOrThrow(res);
}

export async function deleteIntern(recipientUserId: string): Promise<any> {
  const res = await apiFetch(
    `${API_BASE}/admin/interns/${encodeURIComponent(recipientUserId)}`,
    { method: "DELETE", headers: { Authorization: await authHeader() } }
  );
  return jsonOrThrow(res);
}

export async function listHolderCertificates(recipientUserId: string): Promise<CertificateSummary[]> {
  const res = await apiFetch(
    `${API_BASE}/holder/${encodeURIComponent(recipientUserId)}/certificates`,
    { headers: { Authorization: await authHeader() } }
  );
  return jsonOrThrow(res);
}

// --- Intern passkey enrollment (uses the logged-in Supabase session) -----
export async function holderRegisterOptionsSession(): Promise<any> {
  const res = await apiFetch(`${API_BASE}/holder/webauthn/register/options`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: await authHeader() },
    body: JSON.stringify({}),
  });
  return jsonOrThrow(res);
}

export async function holderRegisterSession(credential: unknown): Promise<any> {
  const res = await apiFetch(`${API_BASE}/holder/webauthn/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: await authHeader() },
    body: JSON.stringify({ credential }),
  });
  return jsonOrThrow(res);
}

export async function authMe(): Promise<{ recipient_user_id: string | null; email: string | null }> {
  const res = await apiFetch(`${API_BASE}/auth/me`, {
    headers: { Authorization: await authHeader() },
  });
  return jsonOrThrow(res);
}

// --- Admin audit + stats (read-only dashboard surfaces) -----------------
export interface AuditEvent {
  id: number;
  action: string;
  certificate_id: string | null;
  actor: string | null;
  detail: string | null;
  created_at: string | null;
}

export async function listAudit(limit = 100): Promise<AuditEvent[]> {
  const res = await apiFetch(
    `${API_BASE}/admin/audit?limit=${limit}`,
    { headers: { Authorization: await authHeader() } }
  );
  return jsonOrThrow(res);
}

export interface AdminStats {
  total: number;
  active: number;
  suspended: number;
  revoked: number;
  expired: number;
  by_type: Record<string, number>;
  recent: { certificate_id: string; recipient_name: string; issued_at: string; status: string }[];
}

// Derived client-side from the certificates list (backend has no /admin/stats
// endpoint yet). Cheap and accurate for the scale this console handles.
export async function getStats(): Promise<AdminStats> {
  const certs = await listCertificates();
  const by_type: Record<string, number> = {};
  for (const c of certs) by_type[c.certificate_type] = (by_type[c.certificate_type] || 0) + 1;
  const recent = [...certs]
    .sort((a, b) => (b.issued_at || "").localeCompare(a.issued_at || ""))
    .slice(0, 5)
    .map((c) => ({
      certificate_id: c.certificate_id,
      recipient_name: c.recipient_name,
      issued_at: c.issued_at,
      status: c.status,
    }));
  return {
    total: certs.length,
    active: certs.filter((c) => c.status === "ACTIVE").length,
    suspended: certs.filter((c) => c.status === "SUSPENDED").length,
    revoked: certs.filter((c) => c.status === "REVOKED").length,
    expired: certs.filter((c) => c.status === "EXPIRED").length,
    by_type,
    recent,
  };
}

