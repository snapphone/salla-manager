"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type Locale = "en" | "ar";

const messages: Record<string, { en: string; ar: string }> = {
  "Workspace": { en: "Workspace", ar: "مساحة العمل" },
  "Overview": { en: "Overview", ar: "نظرة عامة" },
  "Stores": { en: "Stores", ar: "المتاجر" },
  "Operations": { en: "Operations", ar: "العمليات" },
  "Products": { en: "Products", ar: "المنتجات" },
  "Inventory": { en: "Inventory", ar: "المخزون" },
  "Orders": { en: "Orders", ar: "الطلبات" },
  "Customers": { en: "Customers", ar: "العملاء" },
  "Analytics": { en: "Analytics", ar: "التحليلات" },
  "Administration": { en: "Administration", ar: "الإدارة" },
  "Team": { en: "Team", ar: "الفريق" },
  "Activity logs": { en: "Activity logs", ar: "سجل النشاط" },
  "Settings": { en: "Settings", ar: "الإعدادات" },
  "Team & permissions": { en: "Team & permissions", ar: "الفريق والصلاحيات" },
  centralOperations: { en: "CENTRAL OPERATIONS", ar: "الإدارة المركزية" },
  signOut: { en: "Sign out", ar: "تسجيل الخروج" },
  superAdmin: { en: "Super Admin", ar: "المسؤول الأعلى" },
  staffAccount: { en: "Staff account", ar: "حساب موظف" },
  centralVisibility: { en: "Centralized visibility across your Salla stores", ar: "عرض موحد لجميع متاجر سلة" },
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
