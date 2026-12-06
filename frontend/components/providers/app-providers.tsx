"use client";

import type { ReactNode } from "react";
import { AuthProvider } from "@/components/providers/auth-provider";
import { LocaleProvider } from "@/components/providers/locale-provider";

export function AppProviders({ children }: { children: ReactNode }) {
  return <LocaleProvider><AuthProvider>{children}</AuthProvider></LocaleProvider>;
}
