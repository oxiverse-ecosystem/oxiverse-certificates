"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import Image from "next/image";
import {
  ShieldCheck,
  LayoutDashboard,
  Building2,
  History,
  Settings,
  Plus,
  LifeBuoy,
  LogOut,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Brand, BrandMark } from "@/components/Brand";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useAuth } from "@/lib/auth-context";

type NavItem = {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  active?: boolean;
};

const ADMIN_NAV: NavItem[] = [
  { label: "Dashboard", href: "/admin", icon: LayoutDashboard },
  { label: "Credentials", href: "/admin/credentials", icon: ShieldCheck },
  { label: "Issuers", href: "/admin/issuers", icon: Building2 },
  { label: "Audit Log", href: "/admin/audit", icon: History },
  { label: "Settings", href: "/admin/settings", icon: Settings },
];

export function AdminShell({
  children,
  kpis,
  onIssue,
}: {
  children: React.ReactNode;
  kpis?: { label: string; value: string | number; tone?: "default" | "valid" | "revoked" | "pending" }[];
  onIssue?: () => void;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { signOut, user } = useAuth();

  function logout() {
    signOut();
    router.replace("/admin");
  }

  return (
    <div className="min-h-screen flex" style={{ backgroundColor: "var(--oxi-surface)" }}>
      {/* Sidebar */}
      <aside
        className="hidden md:flex w-64 flex-col border-r fixed inset-y-0 z-50"
        style={{ borderColor: "var(--oxi-outline-variant)", backgroundColor: "var(--oxi-surface-raised)" }}
      >
        <div className="flex items-center gap-3 px-4 pt-5 pb-6">
          <div
            className="w-10 h-10 rounded-full overflow-hidden border shrink-0 flex items-center justify-center"
            style={{ borderColor: "var(--oxi-outline-variant)", backgroundColor: "var(--oxi-surface-container)" }}
          >
            <Image
              src="/oxiverse-logo.svg"
              alt="Oxiverse"
              width={40}
              height={40}
              className="w-full h-full object-contain"
            />
          </div>
          <div>
            <Brand height={18} className="!gap-0" />
            <p className="text-xs mt-0.5" style={{ color: "var(--oxi-on-surface-variant)" }}>
              Admin Console
            </p>
          </div>
        </div>

        <nav className="flex-1 flex flex-col gap-1 px-3">
          {ADMIN_NAV.map((item) => {
            const active = pathname === item.href || (item.href !== "/admin" && pathname.startsWith(item.href));
            const Icon = item.icon;
            return (
              <Link
                key={item.label}
                href={item.href}
                className={`oxi-nav-item ${active ? "oxi-nav-item-active" : ""}`}
              >
                <Icon className="text-[20px]" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="px-3 mb-4">
          <Button className="w-full oxi-btn-primary" onClick={onIssue}>
            <Plus className="h-[18px]" /> Issue New Credential
          </Button>
        </div>

        <div className="border-t pt-3 flex flex-col gap-1 px-3 pb-4" style={{ borderColor: "var(--oxi-outline-variant)" }}>
          <Link href="/admin" className="oxi-nav-item">
            <LifeBuoy className="text-[18px]" /> Support
          </Link>
          <button onClick={logout} className="oxi-nav-item text-left">
            <LogOut className="text-[18px]" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 md:ml-64 w-full">
        <header className="border-b" style={{ borderColor: "var(--oxi-outline-variant)", backgroundColor: "var(--oxi-surface-raised)" }}>
          <div className="max-w-6xl mx-auto px-6 py-3 flex items-center justify-between">
            <div className="flex items-center gap-2 md:hidden">
              <BrandMark size={26} />
              <Brand height={16} />
            </div>
            <div className="hidden md:block text-sm" style={{ color: "var(--oxi-on-surface-variant)" }}>
              Signed in as{" "}
              <span className="font-medium" style={{ color: "var(--oxi-on-surface)" }}>
                {user?.email || "admin@oxiverse.com"}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <ThemeToggle />
              <Button variant="ghost" size="sm" onClick={logout} className="md:hidden">
                <LogOut className="h-4 w-4" /> Logout
              </Button>
            </div>
          </div>
        </header>

        {kpis && kpis.length > 0 && (
          <div className="max-w-6xl mx-auto px-6 pt-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {kpis.map((k) => (
                <div key={k.label} className="oxi-kpi">
                  <div className="text-sm font-medium" style={{ color: "var(--oxi-on-surface-variant)" }}>
                    {k.label}
                  </div>
                  <div className="text-2xl font-bold" style={{ color: "var(--oxi-on-surface)" }}>
                    {k.value}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="max-w-6xl mx-auto px-6 py-6">{children}</div>
      </main>
    </div>
  );
}

export function InternShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { signOut, user } = useAuth();

  function logout() {
    signOut();
    router.replace("/intern/login");
  }

  return (
    <div className="min-h-screen" style={{ backgroundColor: "var(--oxi-surface)" }}>
      <header className="border-b" style={{ borderColor: "var(--oxi-outline-variant)", backgroundColor: "var(--oxi-surface-raised)" }}>
        <div className="max-w-5xl mx-auto px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Image src="/oxiverse-logo.svg" alt="Oxiverse" width={28} height={28} className="rounded-full" />
            <Brand height={18} />
          </div>
          <div className="flex items-center gap-3">
            <span className="text-sm" style={{ color: "var(--oxi-on-surface-variant)" }}>
              {user?.email || "Intern"}
            </span>
            <ThemeToggle />
            <Button variant="ghost" size="sm" onClick={logout}>
              <LogOut className="h-4 w-4" /> Logout
            </Button>
          </div>
        </div>
      </header>
      <main className="max-w-5xl mx-auto px-6 py-8">{children}</main>
    </div>
  );
}
