"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type Locale = "en" | "ar";

const messages: Record<string, { en: string; ar: string }> = {\n  "Workspace": { en: "Workspace", ar: "مساحة العمل" },\n  "Overview": { en: "Overview", ar: "نظرة عامة" },\n  "Stores": { en: "Stores", ar: "المتاجر" },\n  "Operations": { en: "Operations", ar: "العمليات" },\n  "Products": { en: "Products", ar: "المنتجات" },\n  "Inventory": { en: "Inventory", ar: "المخزون" },\n  "Orders": { en: "Orders", ar: "الطلبات" },\n  "Customers": { en: "Customers", ar: "العملاء" },\n  "Analytics": { en: "Analytics", ar: "التحليلات" },\n  "Administration": { en: "Administration", ar: "الإدارة" },\n  "Team": { en: "Team", ar: "الفريق" },\n  "Activity logs": { en: "Activity logs", ar: "سجل النشاط" },\n  "Settings": { en: "Settings", ar: "الإعدادات" },\n  "Team & permissions": { en: "Team & permissions", ar: "الفريق والصلاحيات" },
  workspace: { en: "Workspace", ar: "مساحة العمل" },
  overview: { en: "Overview", ar: "نظرة عامة" },
  stores: { en: "Stores", ar: "المتاجر" },
  operations: { en: "Operations", ar: "العمليات" },
  products: { en: "Products", ar: "المنتجات" },
  inventory: { en: "Inventory", ar: "المخزون" },
  orders: { en: "Orders", ar: "الطلبات" },
  customers: { en: "Customers", ar: "العملاء" },
  analytics: { en: "Analytics", ar: "التحليلات" },
  administration: { en: "Administration", ar: "الإدارة" },
  team: { en: "Team", ar: "الفريق" },
  activityLogs: { en: "Activity logs", ar: "سجل النشاط" },
  settings: { en: "Settings", ar: "الإعدادات" },
  teamPermissions: { en: "Team & permissions", ar: "الفريق والصلاحيات" },
  workspaceFallback: { en: "Workspace", ar: "مساحة العمل" },
  centralOperations: { en: "CENTRAL OPERATIONS", ar: "الإدارة المركزية" },
  signOut: { en: "Sign out", ar: "تسجيل الخروج" },
  superAdmin: { en: "Super Admin", ar: "المسؤول الأعلى" },
  staffAccount: { en: "Staff account", ar: "حساب موظف" },
  centralVisibility: { en: "Centralized visibility across your Salla stores", ar: "عرض موحد لجميع متاجر سلة" },
  language: { en: "Language", ar: "اللغة" },
  arabic: { en: "العربية", ar: "العربية" },
  english: { en: "English", ar: "English" },
};

type LocaleContextValue = {
  locale: Locale;
  direction: "ltr" | "rtl";
  setLocale: (locale: Locale) => void;
  t: (key: string) => string;
  formatNumber: (value: number, options?: Intl.NumberFormatOptions) => string;
  formatDate: (value: string | number | Date, options?: Intl.DateTimeFormatOptions) => string;
};

const LocaleContext = createContext<LocaleContextValue | null>(null);

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("en");

  useEffect(() => {
    const saved = window.localStorage.getItem("salla-manager-locale");
    if (saved === "ar" || saved === "en") setLocaleState(saved);
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
    document.documentElement.setAttribute("data-locale", locale);
  }, [locale]);

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    window.localStorage.setItem("salla-manager-locale", next);
  }, []);

  const t = useCallback((key: string) => messages[key]?.[locale] ?? key, [locale]);
  const value = useMemo<LocaleContextValue>(() => ({
    locale,
    direction: locale === "ar" ? "rtl" : "ltr",
    setLocale,
    t,
    formatNumber: (number, options) => new Intl.NumberFormat(locale === "ar" ? "ar-SA" : "en-US", options).format(number),
    formatDate: (date, options) => new Intl.DateTimeFormat(locale === "ar" ? "ar-SA" : "en-GB", options).format(new Date(date)),
  }), [locale, setLocale, t]);

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

export function useLocale() {
  const context = useContext(LocaleContext);
  if (!context) throw new Error("useLocale must be used within LocaleProvider");
  return context;
}
