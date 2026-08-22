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
import {
  useAuth,
} from "@/lib/auth-context";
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
  const { user, signOut, enabled } = useAuth();
  const [uid, setUid] = useState<string | null>(null);
  const [certs, setCerts] = useState<CertificateSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [enrolling, setEnrolling] = useState(false);
  const [passkeyMsg, setPasskeyMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    if (!user && enabled) {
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
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="font-bold tracking-widest text-sky-500 text-xl">OXIVERSE</div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-500">{user?.email || "Intern"}</span>
            <Button variant="ghost" size="sm" onClick={logout}>
              <LogOut className="h-4 w-4" /> Logout
            </Button>
          </div>
        </div>
      </header>

      {uid && (
        <div className="bg-slate-100 border-b border-slate-200">
          <div className="max-w-5xl mx-auto px-6 py-2 flex items-center gap-2 text-xs text-slate-500">
            <span className="font-medium text-slate-600">Your recipient ID:</span>
            <code className="font-mono text-slate-700">{uid}</code>
          </div>
        </div>
      )}

      <main className="max-w-5xl mx-auto px-6 py-8">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">My Credentials</h1>
            <p className="text-sm text-slate-500">
              Your certificates, owned by your Oxiverse account.
            </p>
          </div>
          <Button variant="primary" onClick={enrollPasskey} disabled={enrolling}>
            <KeyRound className="h-4 w-4" /> {enrolling ? "Enrolling…" : "Add Passkey"}
          </Button>
        </div>

        {passkeyMsg && (
          <div className={`mb-4 rounded-md border p-3 text-sm ${passkeyMsg.ok ? "bg-emerald-50 border-emerald-200 text-emerald-700" : "bg-red-50 border-red-200 text-red-700"}`}>
            {passkeyMsg.text}
          </div>
        )}

        {loading ? (
          <p className="text-slate-400">Loading…</p>
        ) : certs.length === 0 ? (
          <Card>
            <CardContent className="p-8 text-center text-slate-400">
              No certificates issued to you yet.
            </CardContent>
          </Card>
        ) : (
          <div className="grid gap-4">
            {certs.map((c) => (
              <Card key={c.certificate_id}>
                <CardContent className="p-5 flex items-center justify-between gap-4">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 text-slate-900 font-medium">
                      <Award className="h-4 w-4 text-sky-500" /> {c.recipient_name}
                    </div>
                    <div className="text-sm text-slate-500 mt-1">{c.certificate_type}</div>
                    <div className="flex items-center gap-2 text-xs text-slate-400 mt-1">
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

        <p className="mt-8 text-xs text-slate-400 flex items-center gap-1">
          <ShieldCheck className="h-3 w-3" /> Save your passkey to any authenticator — Windows Hello, Touch ID, your phone, or a passkey manager (Proton Pass, Bitwarden, Google).
        </p>
      </main>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    ACTIVE: "bg-emerald-100 text-emerald-700",
    SUSPENDED: "bg-amber-100 text-amber-700",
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
