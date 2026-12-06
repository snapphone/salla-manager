"use client";

import { Languages } from "lucide-react";
import { useLocale } from "@/components/providers/locale-provider";
import { Button } from "@/components/ui/button";

export function LanguageSwitcher() {
  const { locale, setLocale } = useLocale();
  const nextLocale = locale === "en" ? "ar" : "en";
  return (
    <Button
      type="button"
      variant="secondary"
      size="sm"
      onClick={() => setLocale(nextLocale)}
      aria-label={locale === "en" ? "Switch language to Arabic" : "تغيير اللغة إلى الإنجليزية"}
      title={locale === "en" ? "العربية" : "English"}
      className="shrink-0 gap-2"
    >
      <Languages className="size-4" />
      <span>{locale === "en" ? "العربية" : "English"}</span>
    </Button>
  );
}
