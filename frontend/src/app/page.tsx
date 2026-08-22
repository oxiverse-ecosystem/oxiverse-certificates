"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck, ScanLine, Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

export default function HomePage() {
  const router = useRouter();
  const [id, setId] = useState("");

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col" suppressHydrationWarning>
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="font-bold tracking-widest text-sky-500 text-xl">OXIVERSE</div>
          <Button variant="ghost" size="sm" onClick={() => router.push("/admin")}>
            <Lock className="h-4 w-4" /> Admin
          </Button>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center p-6">
        <div className="w-full max-w-xl text-center">
          <div className="inline-flex items-center gap-2 mb-4 text-emerald-600">
            <ShieldCheck className="h-10 w-10" />
          </div>
          <h1 className="text-3xl font-bold text-slate-900 mb-2">
            Oxiverse Verifiable Credentials
          </h1>
          <p className="text-slate-500 mb-8">
            Privacy-first, cryptographically signed certificates. Scan a QR or
            enter a certificate ID to verify.
          </p>

          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-2 mb-3 text-slate-500">
                <ScanLine className="h-4 w-4" /> Verify by certificate ID
              </div>
              <div className="flex gap-2" suppressHydrationWarning>
                <input
                  value={id}
                  onChange={(e) => setId(e.target.value)}
                  placeholder="OXI-INT-2026-8F4K29"
                  className="flex-1 rounded-md border border-slate-300 px-3 py-2 font-mono text-sm outline-none focus:border-sky-500"
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && id.trim()) {
                      router.push(`/verify/${encodeURIComponent(id.trim())}`);
                    }
                  }}
                />
                <Button
                  variant="primary"
                  disabled={!id.trim()}
                  onClick={() => router.push(`/verify/${encodeURIComponent(id.trim())}`)}
                >
                  Verify
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
