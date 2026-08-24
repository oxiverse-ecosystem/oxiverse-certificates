"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Building2, Plus, ShieldCheck, KeyRound } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { AdminShell } from "@/components/AppShell";
import { useAuth } from "@/lib/auth-context";

export default function AdminIssuers() {
  const router = useRouter();
  const { user, enabled } = useAuth();
  const [showCreate, setShowCreate] = useState(false);

  useEffect(() => {
    if (!user && enabled) {
      router.replace("/admin");
      return;
    }
  }, [router, user, enabled]);

  return (
    <AdminShell>
      <div className="flex items-center justify-between mb-6 gap-4">
        <div>
          <h2 className="text-2xl font-bold oxi-text-on">Issuers</h2>
          <p className="text-sm oxi-text-on-variant mt-1">
            Organizations and sub-issuers authorized to mint credentials under your trust root.
          </p>
        </div>
        <Button className="oxi-btn-primary" onClick={() => setShowCreate((s) => !s)}>
          <Plus className="h-4 w-4" /> Add Issuer
        </Button>
      </div>

      {showCreate && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>Register a new issuer</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <label className="text-sm text-slate-600">
                Issuer Name
                <input className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-[#006a61]" placeholder="Oxiverse Labs" />
              </label>
              <label className="text-sm text-slate-600">
                Issuer DID
                <input className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm font-mono outline-none focus:border-[#006a61]" placeholder="did:key:z6Mk…" />
              </label>
            </div>
            <div className="flex justify-end">
              <Button className="oxi-btn-primary" disabled>
                Create Issuer
              </Button>
            </div>
            <p className="text-xs text-amber-600">
              Multi-issuer support is on the roadmap. The Oxiverse root issuer is currently the only
              authorized signer; this form is a preview of the upcoming flow.
            </p>
          </CardContent>
        </Card>
      )}

      {/* Current root issuer */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="h-4 w-4 text-[#006a61]" /> Active Issuers
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center gap-4 p-4 rounded-xl border oxi-border-outline oxi-bg-container">
            <div className="w-11 h-11 rounded-full oxi-bg-raised border oxi-border-outline flex items-center justify-center">
              <Building2 className="h-5 w-5 text-[#006a61]" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="font-medium oxi-text-on">Oxiverse Root Issuer</div>
              <div className="text-xs font-mono oxi-text-on-variant truncate">did:key:z6MkiaCnYvZdrX8732gXvzWAWvpf7R4nvVDCurM4E5qPi1r3</div>
            </div>
            <span className="text-xs px-2.5 py-1 rounded-full bg-[#E6F4EA] text-[#137333] font-medium">Active</span>
          </div>
          <p className="text-xs oxi-text-on-variant mt-3 flex items-center gap-1">
            <KeyRound className="h-3 w-3" /> This issuer signs every credential issued from the console.
          </p>
        </CardContent>
      </Card>
    </AdminShell>
  );
}
