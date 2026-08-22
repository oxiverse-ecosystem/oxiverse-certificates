"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Plus,
  Search,
  Download,
  Ban,
  PauseCircle,
  RotateCcw,
  LogOut,
  ShieldCheck,
  FileJson,
  FileImage,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  adminLogout,
  listCertificates,
  issueCertificate,
  revokeCertificate,
  suspendCertificate,
  restoreCertificate,
  downloadBlob,
  type CertificateSummary,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function AdminDashboard() {
  const router = useRouter();
  const { user, signOut, enabled } = useAuth();
  const [certs, setCerts] = useState<CertificateSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [showIssue, setShowIssue] = useState(false);

  async function load() {
    setLoading(true);
    try {
      setCerts(await listCertificates());
    } catch {
      router.replace("/admin");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!user && enabled) {
      router.replace("/admin");
      return;
    }
    load();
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

  const filtered = certs.filter(
    (c) =>
      c.certificate_id.toLowerCase().includes(query.toLowerCase()) ||
      c.recipient_name.toLowerCase().includes(query.toLowerCase())
  );

  async function act(
    fn: (id: string, reason?: string) => Promise<any>,
    id: string,
    reason?: string
  ) {
    try {
      await fn(id, reason);
      load();
    } catch (e: any) {
      alert("Action failed: " + (e?.message || e));
    }
  }

  function logout() {
    adminLogout();
    signOut();
    router.replace("/admin");
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="font-bold tracking-widest text-sky-500 text-xl">OXIVERSE</div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-500">{user?.email || "Admin"}</span>
            <Button variant="ghost" size="sm" onClick={logout}>
              <LogOut className="h-4 w-4" /> Logout
            </Button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-8" suppressHydrationWarning>
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Certificates</h1>
            <p className="text-sm text-slate-500">
              Issue, revoke, suspend, and manage verifiable credentials.
            </p>
          </div>
          <Button variant="primary" onClick={() => setShowIssue((s) => !s)}>
            <Plus className="h-4 w-4" /> Issue Certificate
          </Button>
        </div>

        {showIssue && (
          <IssueForm
            onDone={() => {
              setShowIssue(false);
              load();
            }}
            onError={(m) => alert(m)}
          />
        )}

        <div className="relative mb-4">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by ID or recipient…"
            className="w-full rounded-md border border-slate-300 pl-9 pr-3 py-2 text-sm outline-none focus:border-sky-500"
          />
        </div>

        <Card>
          <CardContent className="p-0">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-left text-slate-500">
                  <th className="p-3 font-medium">Certificate ID</th>
                  <th className="p-3 font-medium">Recipient</th>
                  <th className="p-3 font-medium">Type</th>
                  <th className="p-3 font-medium">Issued</th>
                  <th className="p-3 font-medium">Status</th>
                  <th className="p-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {loading && (
                  <tr>
                    <td colSpan={6} className="p-6 text-center text-slate-400">
                      Loading…
                    </td>
                  </tr>
                )}
                {!loading && filtered.length === 0 && (
                  <tr>
                    <td colSpan={6} className="p-6 text-center text-slate-400">
                      No certificates found.
                    </td>
                  </tr>
                )}
                {!loading &&
                  filtered.map((c) => (
                    <tr key={c.certificate_id} className="border-b border-slate-50 hover:bg-slate-50">
                      <td className="p-3 font-mono text-xs">{c.certificate_id}</td>
                      <td className="p-3">{c.recipient_name}</td>
                      <td className="p-3 text-slate-600">{c.certificate_type}</td>
                      <td className="p-3 text-slate-600">{fmt(c.issued_at)}</td>
                      <td className="p-3">
                        <StatusBadge status={c.status} />
                      </td>
                      <td className="p-3">
                        <div className="flex items-center justify-end gap-1">
                          <Button variant="ghost" size="sm" title="Download PDF" onClick={() => download(c.certificate_id, "pdf")}>
                            <Download className="h-4 w-4" />
                          </Button>
                          <Button variant="ghost" size="sm" title="Download SVG" onClick={() => download(c.certificate_id, "svg")}>
                            <FileImage className="h-4 w-4" />
                          </Button>
                          <Button variant="ghost" size="sm" title="Download Credential JSON" onClick={() => download(c.certificate_id, "json")}>
                            <FileJson className="h-4 w-4" />
                          </Button>
                          {c.status === "ACTIVE" && (
                            <>
                              <Button variant="ghost" size="sm" title="Suspend" onClick={() => act(suspendCertificate, c.certificate_id, "admin suspend")}>
                                <PauseCircle className="h-4 w-4 text-amber-500" />
                              </Button>
                              <Button variant="ghost" size="sm" title="Revoke" onClick={() => act(revokeCertificate, c.certificate_id, "admin revoke")}>
                                <Ban className="h-4 w-4 text-red-500" />
                              </Button>
                            </>
                          )}
                          {c.status !== "ACTIVE" && (
                            <Button variant="ghost" size="sm" title="Restore" onClick={() => act(restoreCertificate, c.certificate_id)}>
                              <RotateCcw className="h-4 w-4 text-emerald-500" />
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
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

function IssueForm({
  onDone,
  onError,
}: {
  onDone: () => void;
  onError: (m: string) => void;
}) {
  const [form, setForm] = useState({
    recipient_id: "",
    recipient_name: "",
    certificate_type: "participation",
    title: "",
    description: "",
    date_of_joining: "",
    date_of_ending: "",
    duration: "",
    mission_given: "",
    key_contributions: "",
    program: "",
  });
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (!form.recipient_id || !form.recipient_name || !form.title) {
      onError("Recipient ID, name, and achievement title are required.");
      return;
    }
    setBusy(true);
    try {
      const internshipFields = {
        date_of_joining: form.date_of_joining,
        date_of_ending: form.date_of_ending,
        duration: form.duration,
        mission_given: form.mission_given,
        key_contributions: form.key_contributions,
        program: form.program,
      };
      const hasInternship = Object.values(internshipFields).some((v) => v);
      await issueCertificate({
        recipient_id: form.recipient_id,
        recipient_name: form.recipient_name,
        certificate_type: form.certificate_type,
        achievement: {
          type: "Achievement",
          title: form.title,
          description: form.description,
        },
        ...(hasInternship ? { internship: internshipFields } : {}),
      });
      onDone();
    } catch (e: any) {
      onError("Issue failed: " + (e?.message || e));
    } finally {
      setBusy(false);
    }
  }

  const field = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500";

  return (
    <Card className="mb-6">
      <CardHeader>
        <CardTitle>Issue a new certificate</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-4">
        <label className="text-sm text-slate-600">
          Recipient ID (usr_…)
          <input className={field} value={form.recipient_id} onChange={(e) => setForm({ ...form, recipient_id: e.target.value })} placeholder="usr_7H2K9Q" />
        </label>
        <label className="text-sm text-slate-600">
          Recipient Name
          <input className={field} value={form.recipient_name} onChange={(e) => setForm({ ...form, recipient_name: e.target.value })} placeholder="Rahul Kumar" />
        </label>
        <label className="text-sm text-slate-600">
          Certificate Type
          <input className={field} value={form.certificate_type} onChange={(e) => setForm({ ...form, certificate_type: e.target.value })} placeholder="participation" />
        </label>
        <label className="text-sm text-slate-600">
          Achievement Title
          <input className={field} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Pre-Operator Training & Validation" />
        </label>
        <label className="text-sm text-slate-600 col-span-2">
          Description
          <textarea className={field} rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </label>
        <label className="text-sm text-slate-600">
          Date of Joining
          <input className={field} value={form.date_of_joining} onChange={(e) => setForm({ ...form, date_of_joining: e.target.value })} placeholder="2026-01-05" />
        </label>
        <label className="text-sm text-slate-600">
          Date of Ending
          <input className={field} value={form.date_of_ending} onChange={(e) => setForm({ ...form, date_of_ending: e.target.value })} placeholder="2026-07-05" />
        </label>
        <label className="text-sm text-slate-600">
          Duration
          <input className={field} value={form.duration} onChange={(e) => setForm({ ...form, duration: e.target.value })} placeholder="6 months" />
        </label>
        <label className="text-sm text-slate-600">
          Program
          <input className={field} value={form.program} onChange={(e) => setForm({ ...form, program: e.target.value })} placeholder="Intern Participation" />
        </label>
        <label className="text-sm text-slate-600 col-span-2">
          Mission Given
          <input className={field} value={form.mission_given} onChange={(e) => setForm({ ...form, mission_given: e.target.value })} placeholder="Privacy-first search indexing" />
        </label>
        <label className="text-sm text-slate-600 col-span-2">
          Key Contributions
          <input className={field} value={form.key_contributions} onChange={(e) => setForm({ ...form, key_contributions: e.target.value })} placeholder="Built the crawler health-check" />
        </label>
        <div className="col-span-2 flex justify-end gap-2">
          <Button variant="outline" onClick={onDone}>Cancel</Button>
          <Button variant="primary" disabled={busy} onClick={submit}>
            {busy ? "Issuing…" : "Issue"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function fmt(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}
