"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck, ScanLine, Lock, Fingerprint } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Brand } from "@/components/Brand";

export default function HomePage() {
  const router = useRouter();
  const [id, setId] = useState("");

  return (
    <div className="min-h-screen oxi-bg-surface flex flex-col" suppressHydrationWarning>
      <header className="border-b oxi-border-outline oxi-bg-raised">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <Brand height={22} />
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={() => router.push("/intern/login")}>
              <Fingerprint className="h-4 w-4" suppressHydrationWarning /> Intern
            </Button>
            <Button variant="ghost" size="sm" onClick={() => router.push("/admin")}>
              <Lock className="h-4 w-4" suppressHydrationWarning /> Admin
            </Button>
          </div>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center p-6">
        <div className="w-full max-w-xl text-center">
          <div className="inline-flex items-center gap-2 mb-4 text-[#006a61]">
            <ShieldCheck className="h-10 w-10" suppressHydrationWarning />
          </div>
          <h1 className="text-3xl font-bold oxi-text-on mb-2">
            Oxiverse Verifiable Credentials
          </h1>
          <p className="oxi-text-on-variant mb-8">
            Privacy-first, cryptographically signed certificates. Scan a QR or
            enter a certificate ID to verify.
          </p>

          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-2 mb-3 oxi-text-on-variant">
                <ScanLine className="h-4 w-4" suppressHydrationWarning /> Verify by certificate ID
              </div>
              <div className="flex gap-2" suppressHydrationWarning>
                <input
                  value={id}
                  onChange={(e) => setId(e.target.value)}
                  placeholder="OXI-INT-2026-8F4K29"
                  className="flex-1 rounded-md border oxi-border-outline px-3 py-2 font-mono text-sm outline-none focus:border-[#006a61] focus:ring-2 focus:ring-[#006a61]/20"
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && id.trim()) {
                      router.push(`/verify/${encodeURIComponent(id.trim())}`);
                    }
                  }}
                />
                <Button
                  className="oxi-btn-primary"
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
