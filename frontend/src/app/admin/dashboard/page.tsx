"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ShieldCheck,
  History,
  Building2,
  Plus,
  TrendingUp,
  CheckCircle2,
  PauseCircle,
  Ban,
  Clock,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { AdminShell } from "@/components/AppShell";
import { Brand } from "@/components/Brand";
import { getStats, type AdminStats } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function AdminOverview() {
  const router = useRouter();
  const { user, enabled, ready } = useAuth();
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!ready) return;
    if (!user && enabled) {
      router.replace("/admin");
      return;
    }
    (async () => {
      try {
        setStats(await getStats());
      } catch {
        setErr("Failed to load dashboard.");
      } finally {
        setLoading(false);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router, user, enabled, ready]);

  return (
    <AdminShell
      onIssue={() => router.push("/admin/credentials?issue=1")}
      kpis={stats ? [
        { label: "Total Issued", value: stats.total },
        { label: "Active", value: stats.active, tone: "valid" },
        { label: "Suspended", value: stats.suspended, tone: "pending" },
        { label: "Revoked", value: stats.revoked, tone: "revoked" },
      ] : []}
    >
      <div className="flex items-center justify-between mb-6 gap-4">
        <div>
          <h2 className="text-2xl font-bold oxi-text-on">Dashboard</h2>
          <p className="text-sm oxi-text-on-variant mt-1">
            Issuer overview for your Oxiverse credential network.
          </p>
        </div>
        <Link href="/admin/credentials?issue=1">
          <Button className="oxi-btn-primary">
            <Plus className="h-4 w-4" /> Issue Credential
          </Button>
        </Link>
      </div>

      {err && <p className="text-sm text-red-600 mb-4">{err}</p>}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <TrendingUp className="h-4 w-4 text-[#006a61]" /> Credentials by Type
              </CardTitle>
            </CardHeader>
            <CardContent>
              {loading ? (
                <p className="text-sm oxi-text-on-variant">Loading…</p>
              ) : stats && Object.keys(stats.by_type).length === 0 ? (
                <p className="text-sm oxi-text-on-variant">No credentials issued yet.</p>
              ) : (
                <div className="space-y-3">
                  {Object.entries(stats?.by_type || {}).map(([type, n]) => {
                    const pct = stats && stats.total ? Math.round((n / stats.total) * 100) : 0;
                    return (
                      <div key={type}>
                        <div className="flex items-center justify-between text-sm mb-1">
                          <span className="oxi-text-on font-medium">{type}</span>
                          <span className="oxi-text-on-variant">{n}</span>
                        </div>
                        <div className="h-2 rounded-full oxi-bg-container-2 overflow-hidden">
                          <div className="h-full bg-[#006a61]" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center justify-between text-base">
                <span className="flex items-center gap-2">
                  <Clock className="h-4 w-4 text-[#006a61]" /> Recent Issuances
                </span>
                <Link href="/admin/credentials" className="text-sm font-normal text-[#006a61] hover:underline">
                  View all
                </Link>
              </CardTitle>
            </CardHeader>
            <CardContent>
              {loading ? (
                <p className="text-sm oxi-text-on-variant">Loading…</p>
              ) : (
                <div className="divide-y divide-[var(--oxi-outline-variant)]">
                  {(stats?.recent || []).map((r) => (
                    <div key={r.certificate_id} className="flex items-center justify-between py-2.5">
                      <div>
                        <div className="text-sm font-medium oxi-text-on">{r.recipient_name}</div>
                        <div className="text-xs font-mono oxi-text-on-variant">{r.certificate_id}</div>
                      </div>
                      <span className="text-xs oxi-text-on-variant">{fmt(r.issued_at)}</span>
                    </div>
                  ))}
                  {(stats?.recent || []).length === 0 && (
                    <p className="text-sm oxi-text-on-variant">No issuances yet.</p>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Quick Actions</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-2">
              <Link href="/admin/credentials">
                <Button variant="outline" className="w-full justify-start">
                  <ShieldCheck className="h-4 w-4" /> Manage Credentials
                </Button>
              </Link>
              <Link href="/admin/audit">
                <Button variant="outline" className="w-full justify-start">
                  <History className="h-4 w-4" /> Audit Log
                </Button>
              </Link>
              <Link href="/admin/issuers">
                <Button variant="outline" className="w-full justify-start">
                  <Building2 className="h-4 w-4" /> Issuers
                </Button>
              </Link>
            </CardContent>
          </Card>

          <Card className="oxi-bg-container oxi-border-outline">
            <CardContent className="p-5 text-center">
              <Brand height={20} className="justify-center" />
              <p className="text-xs oxi-text-on-variant mt-2">
                Privacy-first verifiable credentials. Every action is cryptographically signed and recorded in the audit log.
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
    </AdminShell>
  );
}

function fmt(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  } catch {
    return iso;
  }
}
