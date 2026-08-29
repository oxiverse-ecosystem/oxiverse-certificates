"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { startRegistration } from "@simplewebauthn/browser";
import {
  Download,
  FileJson,
  FileImage,
  LogOut,
  KeyRound,
  ShieldCheck,
  Award,
  Calendar,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InternShell } from "@/components/AppShell";
import { useAuth } from "@/lib/auth-context";
import {
  authMe,
  listHolderCertificates,
  downloadBlob,
  holderRegisterOptionsSession,
  holderRegisterSession,
  type CertificateSummary,
} from "@/lib/api";

export default function InternDashboard() {
  const router = useRouter();
  const { user, signOut, enabled, ready } = useAuth();
  const [uid, setUid] = useState<string | null>(null);
  const [certs, setCerts] = useState<CertificateSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [enrolling, setEnrolling] = useState(false);
  const [passkeyMsg, setPasskeyMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    if (!ready) return;
    if (!user) {
      router.replace("/intern/login");
      return;
    }
    (async () => {
      try {
        const me = await authMe();
        if (!me.recipient_user_id) {
          setPasskeyMsg({ ok: false, text: "No Oxiverse profile linked to this account." });
          setLoading(false);
          return;
        }
        setUid(me.recipient_user_id);
        setCerts(await listHolderCertificates(me.recipient_user_id));
      } catch (e: any) {
        setPasskeyMsg({ ok: false, text: "Failed to load: " + (e?.message || e) });
      } finally {
        setLoading(false);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router, user, enabled]);

  async function download(certId: string, ext: "pdf" | "svg" | "json") {
    try {
      const url = await downloadBlob(certId, ext);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${certId}.${ext}`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e: any) {
      alert("Download failed: " + (e?.message || e));
    }
  }

  async function enrollPasskey() {
    setEnrolling(true);
    setPasskeyMsg(null);
    try {
      const options = await holderRegisterOptionsSession();
      const credential = await startRegistration({ optionsJSON: options } as any);
      const res = await holderRegisterSession(credential);
      if (res?.ok) {
        setPasskeyMsg({ ok: true, text: "Passkey enrolled. You can now prove ownership of your certificate from any device." });
      } else {
        setPasskeyMsg({ ok: false, text: "Enrollment did not complete." });
      }
    } catch (e: any) {
      setPasskeyMsg({ ok: false, text: "Passkey enrollment failed: " + (e?.message || e) });
    } finally {
      setEnrolling(false);
    }
  }

  function logout() {
    signOut();
    router.replace("/intern/login");
  }

  return (
    <InternShell>
      {uid && (
        <div className="oxi-bg-container border oxi-border-outline rounded-xl mb-6">
          <div className="px-4 py-2 flex items-center gap-2 text-xs oxi-text-on-variant">
            <span className="font-medium oxi-text-on">Your recipient ID:</span>
            <code className="font-mono text-[#11203a]">{uid}</code>
          </div>
        </div>
      )}

      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold oxi-text-on">My Credentials</h1>
          <p className="text-sm oxi-text-on-variant">Your certificates, owned by your Oxiverse account.</p>
        </div>
        <Button className="oxi-btn-primary" onClick={enrollPasskey} disabled={enrolling}>
          <KeyRound className="h-4 w-4" /> {enrolling ? "Enrolling…" : "Add Passkey"}
        </Button>
      </div>

      {passkeyMsg && (
        <div className={`mb-4 rounded-md border p-3 text-sm ${passkeyMsg.ok ? "bg-emerald-50 border-emerald-200 text-emerald-700" : "bg-red-50 border-red-200 text-red-700"}`}>
          {passkeyMsg.text}
        </div>
      )}

      {loading ? (
        <p className="oxi-text-on-variant">Loading…</p>
      ) : certs.length === 0 ? (
        <Card>
          <CardContent className="p-8 text-center oxi-text-on-variant">No certificates issued to you yet.</CardContent>
        </Card>
      ) : (
        <div className="grid gap-4">
          {certs.map((c) => (
            <Card key={c.certificate_id}>
              <CardContent className="p-5 flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 oxi-text-on font-medium">
                    <Award className="h-4 w-4 text-[#006a61]" /> {c.recipient_name}
                  </div>
                  <div className="text-sm oxi-text-on-variant mt-1">{c.certificate_type}</div>
                  <div className="flex items-center gap-2 text-xs oxi-text-on-variant mt-1">
                    <Calendar className="h-3 w-3" /> Issued {fmt(c.issued_at)}
                  </div>
                  <div className="mt-1">
                    <StatusBadge status={c.status} />
                  </div>
                </div>
                <div className="flex items-center gap-1">
                  <Button variant="ghost" size="sm" title="Download PDF" onClick={() => download(c.certificate_id, "pdf")}>
                    <Download className="h-4 w-4" />
                  </Button>
                  <Button variant="ghost" size="sm" title="Download SVG" onClick={() => download(c.certificate_id, "svg")}>
                    <FileImage className="h-4 w-4" />
                  </Button>
                  <Button variant="ghost" size="sm" title="Download Credential JSON" onClick={() => download(c.certificate_id, "json")}>
                    <FileJson className="h-4 w-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <p className="mt-8 text-xs oxi-text-on-variant flex items-center gap-1">
        <ShieldCheck className="h-3 w-3" /> Save your passkey to any authenticator — Windows Hello, Touch ID, your phone, or a passkey manager (Proton Pass, Bitwarden, Google).
      </p>
    </InternShell>
  );
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    ACTIVE: "bg-[#E6F4EA] text-[#137333]",
    SUSPENDED: "bg-[#FFF3E0] text-[#E65100]",
    REVOKED: "bg-red-100 text-red-700",
    EXPIRED: "bg-slate-200 text-slate-600",
  };
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${map[status] || map.EXPIRED}`}>
      {status}
    </span>
  );
}

function fmt(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  } catch {
    return iso;
  }
}
