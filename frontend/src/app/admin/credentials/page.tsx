"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { format } from "date-fns";
import {
  Plus,
  Search,
  Download,
  Ban,
  PauseCircle,
  RotateCcw,
  ShieldCheck,
  FileJson,
  FileImage,
  Calendar as CalendarIcon,
  Trash2,
  UserPlus,
  KeyRound,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Calendar } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { AdminShell } from "@/components/AppShell";
import {
  adminLogout,
  listCertificates,
  issueCertificate,
  revokeCertificate,
  suspendCertificate,
  restoreCertificate,
  downloadBlob,
  createIntern,
  listInterns,
  deleteIntern,
  type CertificateSummary,
  type InternSummary,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function AdminCredentials() {
  const router = useRouter();
  const { user, signOut, enabled } = useAuth();
  const [certs, setCerts] = useState<CertificateSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [showIssue, setShowIssue] = useState(false);
  const [showInterns, setShowInterns] = useState(false);

  useEffect(() => {
    if (!user && enabled) {
      router.replace("/admin");
      return;
    }
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router, user, enabled]);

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

  const counts = {
    total: certs.length,
    active: certs.filter((c) => c.status === "ACTIVE").length,
    revoked: certs.filter((c) => c.status === "REVOKED").length,
    pending: certs.filter((c) => c.status === "SUSPENDED").length,
  };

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
    <AdminShell
      onIssue={() => setShowIssue((s) => !s)}
      kpis={[
        { label: "Total Issued", value: counts.total },
        { label: "Active Valid", value: counts.active, tone: "valid" },
        { label: "Revoked", value: counts.revoked, tone: "revoked" },
        { label: "Suspended", value: counts.pending, tone: "pending" },
      ]}
    >
      <div className="flex items-center justify-between mb-6 gap-4">
        <div>
          <h2 className="text-2xl font-bold oxi-text-on">Credential Management</h2>
          <p className="text-sm oxi-text-on-variant mt-1 max-w-2xl">
            View, issue, and manage verifiable credentials across the network. Changes here are cryptographically signed and immutable once broadcast.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setShowInterns((s) => !s)}>
            <UserPlus className="h-4 w-4" /> Interns
          </Button>
        </div>
      </div>

      {showInterns && (
        <InternsSection onClose={() => setShowInterns(false)} onError={(m) => alert(m)} />
      )}

      {showIssue && (
        <IssueForm
          onDone={() => {
            setShowIssue(false);
            load();
          }}
          onError={(m) => alert(m)}
        />
      )}

      <div className="oxi-card overflow-hidden">
        <div className="p-4 border-b oxi-border-outline flex flex-col sm:flex-row justify-between items-center gap-4 oxi-bg-container">
          <div className="relative w-full sm:w-auto flex-1 max-w-md">
            <Search className="absolute left-3 top-2.5 h-4 w-4 oxi-text-on-variant" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search by ID, Recipient, or Type..."
              className="w-full rounded-lg border oxi-border-outline pl-10 pr-4 py-2 text-sm outline-none focus:border-[#006a61] focus:ring-2 focus:ring-[#006a61]/20"
            />
          </div>
          <Button variant="outline" size="sm" disabled>
            <Download className="h-4 w-4" /> Export CSV
          </Button>
        </div>

        <div className="overflow-x-auto w-full">
          <table className="w-full text-left border-collapse min-w-[800px]">
            <thead className="oxi-bg-surface oxi-text-on-variant text-xs uppercase tracking-wider border-b oxi-border-outline">
              <tr>
                <th className="px-6 py-4 font-medium">Certificate ID</th>
                <th className="px-6 py-4 font-medium">Recipient</th>
                <th className="px-6 py-4 font-medium">Type</th>
                <th className="px-6 py-4 font-medium">Issued Date</th>
                <th className="px-6 py-4 font-medium">Status</th>
                <th className="px-6 py-4 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--oxi-outline-variant)] text-sm oxi-bg-raised">
              {loading && (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center oxi-text-on-variant">Loading…</td>
                </tr>
              )}
              {!loading && filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center oxi-text-on-variant">No certificates found.</td>
                </tr>
              )}
              {!loading &&
                filtered.map((c) => (
                  <tr key={c.certificate_id} className="hover:bg-[#f4f7ff] transition-colors group">
                    <td className="px-6 py-4 font-mono text-xs oxi-text-on-variant group-hover:text-[#11203a] transition-colors">
                      {c.certificate_id}
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full oxi-bg-container-2 text-[#11203a] flex items-center justify-center font-bold text-sm shrink-0">
                          {initials(c.recipient_name)}
                        </div>
                        <div className="truncate max-w-[150px]">{c.recipient_name}</div>
                      </div>
                    </td>
                    <td className="px-6 py-4 oxi-text-on-variant">{c.certificate_type}</td>
                    <td className="px-6 py-4 oxi-text-on-variant">{fmt(c.issued_at)}</td>
                    <td className="px-6 py-4">
                      <StatusBadge status={c.status} />
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center justify-end gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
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
        </div>
      </div>
    </AdminShell>
  );
}

function initials(name: string): string {
  return name
    .split(" ")
    .map((n) => n[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function fmt(iso: string): string {
  try {
    return format(new Date(iso), "dd MMM yyyy");
  } catch {
    return iso;
  }
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    ACTIVE: "bg-[#E6F4EA] text-[#137333]",
    SUSPENDED: "bg-[#FFF3E0] text-[#E65100]",
    REVOKED: "bg-red-100 text-red-700",
    EXPIRED: "bg-slate-200 text-slate-600",
  };
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${map[status] || map.EXPIRED}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-current opacity-70" />
      {status}
    </span>
  );
}

// --- Intern management ----------------------------------------------------
function InternsSection({ onClose, onError }: { onClose: () => void; onError: (m: string) => void }) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [interns, setInterns] = useState<InternSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);

  async function refresh() {
    try {
      setInterns(await listInterns());
    } catch (e: any) {
      onError("Failed to load interns: " + (e?.message || e));
    }
  }
  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function create() {
    if (!email || !name) {
      onError("Email and name are required.");
      return;
    }
    setBusy(true);
    try {
      const res = await createIntern(email, name);
      setBanner(`Intern created.\nID: ${res.recipient_user_id}\nEmail: ${res.email}\nPassword (share out-of-band, shown once):\n${res.password}`);
      setEmail("");
      setName("");
      await refresh();
    } catch (e: any) {
      onError("Create intern failed: " + (e?.message || e));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    setDeletingId(id);
    try {
      const res = await deleteIntern(id);
      setBanner(
        `Intern deleted.\nID: ${id}\nCertificates removed: ${res?.certificates_deleted ?? 0}`
      );
      setConfirmId(null);
      await refresh();
    } catch (e: any) {
      onError("Delete intern failed: " + (e?.message || e));
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <Card className="mb-6">
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>Intern accounts</CardTitle>
          <Button variant="ghost" size="sm" onClick={onClose}>Close</Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <label className="text-sm text-slate-600">
            Intern Email
            <Input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="intern@oxiverse.com" />
          </label>
          <label className="text-sm text-slate-600">
            Intern Name
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Rahul Kumar" />
          </label>
        </div>
        <div className="flex justify-end">
          <Button className="oxi-btn-primary" disabled={busy} onClick={create}>
            <UserPlus className="h-4 w-4" /> {busy ? "Creating…" : "Create Intern"}
          </Button>
        </div>
        {banner && (
          <div className="rounded-md bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-800 whitespace-pre-wrap">
            {banner}
            <div className="mt-2">
              <Button variant="outline" size="sm" onClick={() => setBanner(null)}>Dismiss</Button>
            </div>
          </div>
        )}
        <div className="rounded-md border border-slate-200 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-left text-slate-500">
                <th className="p-3 font-medium">Name</th>
                <th className="p-3 font-medium">Recipient ID</th>
                <th className="p-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {interns.length === 0 && (
                <tr>
                  <td colSpan={3} className="p-4 text-center text-slate-400">No interns yet.</td>
                </tr>
              )}
              {interns.map((i) => (
                <tr key={i.recipient_user_id} className="border-b border-slate-50">
                  <td className="p-3">{i.display_name}</td>
                  <td className="p-3 font-mono text-xs">{i.recipient_user_id}</td>
                  <td className="p-3 text-right">
                    {confirmId === i.recipient_user_id ? (
                      <div className="flex items-center justify-end gap-2">
                        <span className="text-xs text-red-600">Delete all their certs?</span>
                        <Button
                          variant="destructive"
                          size="sm"
                          disabled={deletingId === i.recipient_user_id}
                          onClick={() => remove(i.recipient_user_id)}
                        >
                          {deletingId === i.recipient_user_id ? "Deleting…" : "Confirm"}
                        </Button>
                        <Button variant="outline" size="sm" onClick={() => setConfirmId(null)}>
                          Cancel
                        </Button>
                      </div>
                    ) : (
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-red-600 hover:text-red-700"
                        onClick={() => setConfirmId(i.recipient_user_id)}
                      >
                        <Trash2 className="h-4 w-4" /> Delete
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

// --- Date picker field ----------------------------------------------------
function DateField({
  label,
  value,
  onChange,
  error,
}: {
  label: string;
  value: Date | undefined;
  onChange: (d: Date | undefined) => void;
  error?: string;
}) {
  return (
    <label className="text-sm text-slate-600">
      {label}
      <Popover>
        <PopoverTrigger asChild>
          <button
            type="button"
            className={`mt-1 flex w-full items-center gap-2 rounded-md border border-slate-300 px-3 py-2 text-left text-sm outline-none focus:border-[#006a61] ${value ? "text-slate-900" : "text-slate-400"}`}
          >
            <CalendarIcon className="h-4 w-4 text-slate-400" />
            {value ? format(value, "dd MMM yyyy") : "Pick a date"}
          </button>
        </PopoverTrigger>
        <PopoverContent className="w-auto p-0" align="start">
          <Calendar mode="single" selected={value} onSelect={onChange} initialFocus />
        </PopoverContent>
      </Popover>
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </label>
  );
}

// --- Issue certificate form (with calendar) ------------------------------
function IssueForm({ onDone, onError }: { onDone: () => void; onError: (m: string) => void }) {
  const [form, setForm] = useState({
    recipient_id: "",
    recipient_name: "",
    certificate_type: "participation",
    title: "",
    description: "",
    date_of_joining: undefined as Date | undefined,
    date_of_ending: undefined as Date | undefined,
    duration: "",
    mission_given: "",
    key_contributions: "",
    program: "",
  });
  const [interns, setInterns] = useState<InternSummary[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    listInterns().then(setInterns).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function selectIntern(uid: string) {
    const it = interns.find((i) => i.recipient_user_id === uid);
    if (it) setForm((f) => ({ ...f, recipient_id: it.recipient_user_id, recipient_name: it.display_name }));
  }

  async function submit() {
    if (!form.recipient_id || !form.recipient_name || !form.title) {
      onError("Recipient ID, name, and achievement title are required.");
      return;
    }
    if (form.date_of_joining && form.date_of_ending && form.date_of_ending < form.date_of_joining) {
      onError("Internship end must be on/after start.");
      return;
    }
    setBusy(true);
    try {
      const internshipFields = {
        date_of_joining: form.date_of_joining ? format(form.date_of_joining, "yyyy-MM-dd") : "",
        date_of_ending: form.date_of_ending ? format(form.date_of_ending, "yyyy-MM-dd") : "",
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
        achievement: { type: "Achievement", title: form.title, description: form.description },
        ...(hasInternship ? { internship: internshipFields } : {}),
      });
      onDone();
    } catch (e: any) {
      onError("Issue failed: " + (e?.message || e));
    } finally {
      setBusy(false);
    }
  }

  const field = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-[#006a61]";

  return (
    <Card className="mb-6">
      <CardHeader>
        <CardTitle>Issue a new certificate</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-4">
        <label className="text-sm text-slate-600 col-span-2">
          Recipient (select an intern or type a usr_… id)
          <select
            className={field}
            value={form.recipient_id}
            onChange={(e) => selectIntern(e.target.value)}
          >
            <option value="">— select intern —</option>
            {interns.map((i) => (
              <option key={i.recipient_user_id} value={i.recipient_user_id}>
                {i.display_name} ({i.recipient_user_id})
              </option>
            ))}
          </select>
        </label>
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
          <textarea className={field} rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="What was achieved…" />
        </label>
        <DateField label="Date of Joining" value={form.date_of_joining} onChange={(d) => setForm({ ...form, date_of_joining: d })} />
        <DateField label="Date of Ending" value={form.date_of_ending} onChange={(d) => setForm({ ...form, date_of_ending: d })} />
        <label className="text-sm text-slate-600">
          Duration
          <input className={field} value={form.duration} onChange={(e) => setForm({ ...form, duration: e.target.value })} placeholder="12 weeks" />
        </label>
        <label className="text-sm text-slate-600">
          Program
          <input className={field} value={form.program} onChange={(e) => setForm({ ...form, program: e.target.value })} placeholder="Oxiverse Builder Program" />
        </label>
        <label className="text-sm text-slate-600 col-span-2">
          Mission Given
          <input className={field} value={form.mission_given} onChange={(e) => setForm({ ...form, mission_given: e.target.value })} placeholder="Build the verification portal" />
        </label>
        <label className="text-sm text-slate-600 col-span-2">
          Key Contributions
          <textarea className={field} rows={2} value={form.key_contributions} onChange={(e) => setForm({ ...form, key_contributions: e.target.value })} placeholder="Shipped X, fixed Y…" />
        </label>
        <div className="col-span-2 flex justify-end gap-2">
          <Button variant="outline" onClick={onDone}>Cancel</Button>
          <Button className="oxi-btn-primary" disabled={busy} onClick={submit}>
            <Plus className="h-4 w-4" /> {busy ? "Issuing…" : "Issue Certificate"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
