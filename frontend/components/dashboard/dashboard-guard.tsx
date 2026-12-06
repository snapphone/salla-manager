"use client";

import { useEffect, type ReactNode } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { LoaderCircle } from "lucide-react";
import { useAuth } from "@/components/providers/auth-provider";
import { DashboardShell } from "@/components/dashboard/dashboard-shell";

export function DashboardGuard({ children }: { children: ReactNode }) {
  const t = useTranslations("UI.Common");
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !user) router.replace("/login");
  }, [isLoading, user, router]);

  if (isLoading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center gap-3 text-sm text-slate-500">
        <LoaderCircle className="size-5 animate-spin" />
        {t("checkingSession")}
      </div>
    );
  }

  return <DashboardShell>{children}</DashboardShell>;
}
