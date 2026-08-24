"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { History, Filter, User, FileText, ShieldX, RotateCcw, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { AdminShell } from "@/components/AppShell";
import { listAudit, type AuditEvent } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const ACTION_ICON: Record<string, React.ComponentType<{ className?: string }>> = {
  issue: Plus,
  revoke: ShieldX,
  suspend: ShieldX,
  restore: RotateCcw,
  intern_create: User,
  intern_login: User,
  holder_register: User,
};
const ACTION_COLOR: Record<string, string> = {
  issue: "text-[#006a61] bg-[#E6F4EA]",
  revoke: "text-red-600 bg-red-50",
  suspend: "text-amber-600 bg-amber-50",
  restore: "text-emerald-600 bg-emerald-50",
  intern_create: "text-sky-600 bg-sky-50",
  intern_login: "text-sky-600 bg-sky-50",
  holder_register: "text-sky-600 bg-sky-50",
};

export default function AdminAudit() {
  const router = useRouter();
  const { user, enabled } = useAuth();
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!user && enabled) {
      router.replace("/admin");
      return;
    }
    (async () => {
      try {
        setEvents(await listAudit(200));
      } catch (e: any) {
        setErr("Failed to load audit log: " + (e?.message || e));
      } finally {
        setLoading(false);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router, user, enabled]);

  return (
    <AdminShell>
      <div className="flex items-center justify-between mb-6 gap-4">
        <div>
          <h2 className="text-2xl font-bold oxi-text-on">Audit Log</h2>
          <p className="text-sm oxi-text-on-variant mt-1">
            Every issuance, revocation, and holder action is recorded here, signed and immutable.
          </p>
        </div>
        <Button variant="outline" size="sm" disabled>
          <Filter className="h-4 w-4" /> Filter
        </Button>
      </div>

      {err && <p className="text-sm text-red-600 mb-4">{err}</p>}

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          {loading ? (
            <p className="text-sm oxi-text-on-variant p-6">Loading…</p>
          ) : events.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-16 oxi-text-on-variant">
              <History className="h-8 w-8 mb-2" />
              <p className="text-sm">No audit events recorded yet.</p>
            </div>
          ) : (
            <ul className="divide-y divide-[var(--oxi-outline-variant)]">
              {events.map((e) => {
                const Icon = ACTION_ICON[e.action] || FileText;
                const tone = ACTION_COLOR[e.action] || "oxi-text-on-variant oxi-bg-container";
                return (
                  <li key={e.id} className="flex items-start gap-4 px-6 py-4">
                    <div className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0 ${tone}`}>
                      <Icon className="h-4 w-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-medium oxi-text-on text-sm">{labelFor(e.action)}</span>
                        {e.certificate_id && (
                          <code className="font-mono text-xs oxi-text-on-variant">{e.certificate_id}</code>
                        )}
                      </div>
                      {e.detail && <p className="text-sm oxi-text-on-variant mt-0.5 break-words">{e.detail}</p>}
                      <div className="flex items-center gap-3 mt-1 text-xs oxi-text-on-variant">
                        {e.actor && <span>by {e.actor}</span>}
                        {e.created_at && <span>· {fmt(e.created_at)}</span>}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </AdminShell>
  );
}

function labelFor(action: string): string {
  return action
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function fmt(iso: string): string {
  try {
    return new Date(iso).toLocaleString("en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}
