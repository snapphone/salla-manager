"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity, BarChart3, Boxes, ChevronDown, LayoutDashboard, LogOut,
  Menu, Package, Settings, ShoppingBag, Store, Users, Warehouse, X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useAuth } from "@/components/providers/auth-provider";
import {useLocale, useTranslations} from "next-intl";
import { LanguageSwitcher } from "@/components/ui/language-switcher";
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
const pageTitles: Record<string, string> = {
  "/dashboard": "Overview", "/stores": "Stores", "/products": "Products",
  "/inventory": "Inventory", "/orders": "Orders", "/customers": "Customers",
  "/analytics": "Analytics", "/team": "Team & permissions",
  "/activity": "Activity logs", "/settings": "Settings",
};

function NavigationGroup({
  title, items, pathname, onNavigate,
}: {
  title: string; items: NavItem[]; pathname: string; onNavigate: () => void;
}) {
  const t = useTranslations("Dashboard");
  return (
    <div className="mb-7">
      <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">{t(title === "Workspace" ? "workspace" : title === "Operations" ? "operations" : "administration")}</p>
      <div className="space-y-1">
        {items.map((item) => {
          const active = pathname === item.href ||
            (item.href !== "/dashboard" && pathname.startsWith(item.href + "/"));
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={cn(
                "group flex h-10 items-center gap-3 rounded-lg px-3 text-[13px] font-medium transition-colors",
                active ? "bg-blue-500/15 text-blue-100 shadow-sm shadow-blue-950/10" :
                  "text-slate-400 hover:bg-white/[0.07] hover:text-white",
              )}
            >
              <Icon className={cn("size-[17px] shrink-0 transition-colors",
                active ? "text-blue-300" : "text-slate-500 group-hover:text-slate-300")} />
              <span>{t(item.label === "Overview" ? "overview" : item.label === "Stores" ? "stores" : item.label === "Products" ? "products" : item.label === "Inventory" ? "inventory" : item.label === "Orders" ? "orders" : item.label === "Customers" ? "customers" : item.label === "Analytics" ? "analytics" : item.label === "Team" ? "team" : "activityLogs")}</span>
              {active ? <span className="ms-auto size-1.5 rounded-full bg-blue-300" /> : null}
            </Link>
          );
        })}
      </div>
    </div>
  );
}

export function DashboardShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const {direction} = useLocale();
  const t = useTranslations("Dashboard");
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const pageTitle = t(pageTitles[pathname] === "Overview" ? "overview" : pageTitles[pathname] === "Stores" ? "stores" : pageTitles[pathname] === "Products" ? "products" : pageTitles[pathname] === "Inventory" ? "inventory" : pageTitles[pathname] === "Orders" ? "orders" : pageTitles[pathname] === "Customers" ? "customers" : pageTitles[pathname] === "Analytics" ? "analytics" : pageTitles[pathname] === "Team & permissions" ? "teamPermissions" : pageTitles[pathname] === "Activity logs" ? "activityLogs" : "settings");
  const closeMobile = () => setMobileOpen(false);

  return (
    <div className="min-h-screen bg-background">
      {mobileOpen ? (
        <button type="button" aria-label={t("closeNavigation")}
          className="fixed inset-0 z-30 bg-slate-950/55 backdrop-blur-[2px] lg:hidden"
          onClick={closeMobile} />
      ) : null}

      <aside aria-label={t("workspace")}
        className={cn(
          "fixed inset-y-0 start-0 z-40 flex w-[264px] flex-col border-e border-white/[0.06] bg-sidebar px-4 pb-4 pt-5 shadow-2xl shadow-slate-950/10 transition-transform duration-200 motion-reduce:transition-none",
          mobileOpen ? "translate-x-0" : direction === "rtl" ? "translate-x-full lg:translate-x-0" : "-translate-x-full lg:translate-x-0",
        )}>
        <div className="mb-9 flex items-center justify-between px-2">
          <Link href="/dashboard" className="flex items-center gap-3" onClick={closeMobile}>
            <div className="flex size-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-400 to-blue-700 text-white shadow-lg shadow-blue-950/30">
              <Store className="size-5" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-wide text-white">Salla Manager</p>
              <p className="mt-0.5 text-[10px] tracking-[0.16em] text-slate-500">{t("centralOperations")}</p>
            </div>
          </Link>
          <button type="button" className="rounded-lg p-2 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
            onClick={closeMobile} aria-label={t("closeNavigation")}>
            <X className="size-4" />
          </button>
        </div>

        <nav id="main-navigation" className="flex-1 overflow-y-auto" aria-label={t("workspace")}>
          <NavigationGroup title="Workspace" items={primaryNav} pathname={pathname} onNavigate={closeMobile} />
          <NavigationGroup title="Operations" items={operationsNav} pathname={pathname} onNavigate={closeMobile} />
          <NavigationGroup title="Administration" items={administrationNav} pathname={pathname} onNavigate={closeMobile} />
        </nav>

        <div className="rounded-xl border border-white/10 bg-white/[0.04] p-3">
          <div className="flex items-center gap-2">
            <div className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-slate-700 text-xs font-semibold text-slate-200">
              {user?.full_name.slice(0, 1).toUpperCase() || "U"}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-slate-200">{user?.full_name}</p>
              <p className="truncate text-[10px] text-slate-500">
                {user?.is_platform_admin ? t(user?.is_platform_admin ? "superAdmin" : "staffAccount")}
              </p>
            </div>
            <ChevronDown aria-hidden="true" className="size-3.5 text-slate-500" />
          </div>
          <Button variant="ghost" size="sm"
            className="mt-3 w-full justify-start text-slate-400 hover:bg-white/10 hover:text-white"
            onClick={() => void logout()}>
            <LogOut className="size-4" />
            {t("signOut")}
          </Button>
        </div>
      </aside>

      <div className="min-h-screen ltr:lg:pl-[264px] rtl:lg:pr-[264px]">
        <header className="sticky top-0 z-20 flex min-h-[68px] items-center justify-between gap-4 border-b border-border/80 bg-white/90 px-5 backdrop-blur-xl md:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button type="button" aria-label={t("openNavigation")} aria-expanded={mobileOpen}
              aria-controls="main-navigation"
              className="rounded-lg border border-border bg-white p-2 text-slate-600 shadow-sm transition hover:bg-slate-50 lg:hidden"
              onClick={() => setMobileOpen(true)}>
              <Menu className="size-4" />
            </button>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-slate-900">{pageTitle}</p>
              <p className="hidden text-[11px] text-slate-500 sm:block">
                {t("centralVisibility")}
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-3">
            <LanguageSwitcher />
            <div className="hidden text-end sm:block">
              <p className="text-xs font-semibold text-slate-800">{user?.full_name}</p>
              <p className="text-[10px] text-slate-500">{user?.email}</p>
            </div>
            <div aria-label={user?.full_name ? "Signed in as " + user.full_name : "Signed in"}
              className="flex size-9 items-center justify-center rounded-full bg-blue-50 text-sm font-semibold text-blue-700 ring-2 ring-blue-100">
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
