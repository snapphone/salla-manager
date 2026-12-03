"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  Boxes,
  ChevronDown,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Settings,
  ShoppingBag,
  Store,
  Users,
  Warehouse,
  X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type NavItem = { label: string; href: string; icon: LucideIcon };

const primaryNav: NavItem[] = [
  { label: "Overview", href: "/dashboard", icon: LayoutDashboard },
  { label: "Stores", href: "/stores", icon: Store },
];

const operationsNav: NavItem[] = [
  { label: "Products", href: "/products", icon: Package },
  { label: "Inventory", href: "/inventory", icon: Warehouse },
  { label: "Orders", href: "/orders", icon: ShoppingBag },
  { label: "Customers", href: "/customers", icon: Users },
  { label: "Analytics", href: "/analytics", icon: BarChart3 },
];

const administrationNav: NavItem[] = [
  { label: "Team", href: "/team", icon: Boxes },
  { label: "Activity logs", href: "/activity", icon: Activity },
  { label: "Settings", href: "/settings", icon: Settings },
];

function NavigationGroup({
  title,
  items,
  pathname,
  onNavigate,
}: {
  title: string;
  items: NavItem[];
  pathname: string;
  onNavigate: () => void;
}) {
  return (
    <div className="mb-7">
      <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
        {title}
      </p>
      <div className="space-y-1">
        {items.map((item) => {
          const active =
            pathname === item.href ||
            (item.href !== "/dashboard" && pathname.startsWith(item.href + "/"));
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={cn(
                "flex h-10 items-center gap-3 rounded-lg px-3 text-[13px] font-medium transition",
                active
                  ? "bg-blue-500/15 text-blue-200"
                  : "text-slate-400 hover:bg-white/5 hover:text-white",
              )}
            >
              <Icon className={cn("size-[17px]", active ? "text-blue-300" : "text-slate-500")} />
              {item.label}
              {active ? <span className="ml-auto size-1.5 rounded-full bg-blue-300" /> : null}
            </Link>
          );
        })}
      </div>
    </div>
  );
}

export function DashboardShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const closeMobile = () => setMobileOpen(false);

  return (
    <div className="min-h-screen bg-background">
      {mobileOpen ? (
        <button
          aria-label="Close navigation"
          className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden"
          onClick={closeMobile}
        />
      ) : null}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-[264px] flex-col bg-sidebar px-4 pb-4 pt-5 transition-transform duration-200",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0",
        )}
      >
        <div className="mb-9 flex items-center justify-between px-2">
          <Link href="/dashboard" className="flex items-center gap-3" onClick={closeMobile}>
            <div className="flex size-10 items-center justify-center rounded-xl bg-blue-500 text-white shadow-lg shadow-blue-950/30">
              <Store className="size-5" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-wide text-white">Salla Manager</p>
              <p className="mt-0.5 text-[10px] tracking-wide text-slate-500">CENTRAL OPERATIONS</p>
            </div>
          </Link>
          <button
            className="rounded-lg p-2 text-slate-400 hover:bg-white/10 lg:hidden"
            onClick={closeMobile}
            aria-label="Close menu"
          >
            <X className="size-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto">
          <NavigationGroup title="Workspace" items={primaryNav} pathname={pathname} onNavigate={closeMobile} />
          <NavigationGroup title="Operations" items={operationsNav} pathname={pathname} onNavigate={closeMobile} />
          <NavigationGroup title="Administration" items={administrationNav} pathname={pathname} onNavigate={closeMobile} />
        </nav>

        <div className="rounded-xl border border-white/10 bg-white/[0.04] p-3">
          <div className="flex items-center gap-2">
            <div className="flex size-8 items-center justify-center rounded-lg bg-slate-700 text-xs font-semibold text-slate-200">
              {user?.full_name.slice(0, 1).toUpperCase() || "U"}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-slate-200">{user?.full_name}</p>
              <p className="truncate text-[10px] text-slate-500">
                {user?.is_platform_admin ? "Super Admin" : "Staff account"}
              </p>
            </div>
            <ChevronDown className="size-3.5 text-slate-500" />
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="mt-3 w-full justify-start text-slate-400 hover:bg-white/10 hover:text-white"
            onClick={() => void logout()}
          >
            <LogOut className="size-4" />
            Sign out
          </Button>
        </div>
      </aside>

      <div className="min-h-screen lg:pl-[264px]">
        <header className="sticky top-0 z-20 flex h-[68px] items-center justify-between border-b border-border bg-white/90 px-5 backdrop-blur md:px-8">
          <div className="flex items-center gap-3">
            <button
              aria-label="Open navigation"
              className="rounded-lg border border-border p-2 text-slate-600 hover:bg-slate-50 lg:hidden"
              onClick={() => setMobileOpen(true)}
            >
              <Menu className="size-4" />
            </button>
            <div>
              <p className="text-sm font-semibold text-slate-900">Operations workspace</p>
              <p className="hidden text-[11px] text-slate-500 sm:block">
                Centralized visibility across your Salla stores
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-xs font-semibold text-slate-800">{user?.full_name}</p>
              <p className="text-[10px] text-slate-500">{user?.email}</p>
            </div>
            <div className="flex size-9 items-center justify-center rounded-full bg-blue-50 text-sm font-semibold text-blue-700">
              {user?.full_name.slice(0, 1).toUpperCase() || "U"}
            </div>
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1600px] px-5 py-7 md:px-8 md:py-9">
          {children}
        </main>
      </div>
    </div>
  );
}
