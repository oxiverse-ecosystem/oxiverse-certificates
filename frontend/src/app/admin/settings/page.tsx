"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Settings, User, KeyRound, Copy, Check, ShieldCheck, Palette } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Brand } from "@/components/Brand";
import { AdminShell } from "@/components/AppShell";
import { useAuth } from "@/lib/auth-context";

export default function AdminSettings() {
  const router = useRouter();
  const { user, enabled } = useAuth();
  const [mode, setMode] = useState<string>("");
  const [copied, setCopied] = useState(false);

  const ISSUER_DID = "did:key:z6MkiaCnYvZdrX8732gXvzWAWvpf7R4nvVDCurM4E5qPi1r3";

  useEffect(() => {
    if (!user && enabled) {
      router.replace("/admin");
      return;
    }
    fetch(`${process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000"}/auth/status`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => setMode(d?.mode || (enabled ? "supabase" : "poc-dev-token")))
      .catch(() => setMode(enabled ? "supabase" : "poc-dev-token"));
  }, [router, user, enabled]);

  function copyDid() {
    navigator.clipboard?.writeText(ISSUER_DID).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  }

  return (
    <AdminShell>
      <div className="mb-6">
        <h2 className="text-2xl font-bold oxi-text-on">Settings</h2>
        <p className="text-sm oxi-text-on-variant mt-1">Console preferences and issuer identity.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <User className="h-4 w-4 text-[#006a61]" /> Account
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <Row label="Signed in as" value={user?.email || "admin@oxiverse.com"} />
            <Row label="Auth mode" value={mode === "supabase" ? "Supabase (OAuth/JWT)" : "PoC dev token"} />
            <Row label="Role" value="Issuer Admin" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-[#006a61]" /> Issuer Identity
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div>
              <div className="text-xs oxi-text-on-variant mb-1">Issuer DID (root signer)</div>
              <div className="flex items-center gap-2">
                <code className="flex-1 font-mono text-xs oxi-text-on oxi-bg-container rounded-md px-3 py-2 truncate">
                  {ISSUER_DID}
                </code>
                <Button variant="ghost" size="sm" onClick={copyDid} title="Copy DID">
                  {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
                </Button>
              </div>
            </div>
            <p className="text-xs oxi-text-on-variant flex items-center gap-1">
              <KeyRound className="h-3 w-3" /> This DID is embedded in every credential and verified on scan.
            </p>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Palette className="h-4 w-4 text-[#006a61]" /> Branding
            </CardTitle>
          </CardHeader>
          <CardContent className="flex items-center justify-between">
            <div>
              <div className="text-sm oxi-text-on font-medium">Console wordmark</div>
              <p className="text-xs oxi-text-on-variant mt-1">The Oxiverse mark shown across the admin console.</p>
            </div>
            <Brand height={22} />
          </CardContent>
        </Card>
      </div>
    </AdminShell>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between border-b oxi-border-outline pb-2 last:border-0 last:pb-0">
      <span className="oxi-text-on-variant">{label}</span>
      <span className="font-medium oxi-text-on">{value}</span>
    </div>
  );
}
