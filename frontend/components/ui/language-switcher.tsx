"use client";

import {Languages} from "lucide-react";
import {useLocale, useTranslations} from "next-intl";
import {useRouter} from "next/navigation";
import {Button} from "@/components/ui/button";

export function LanguageSwitcher() {
  const locale = useLocale();
  const t = useTranslations("Dashboard");
  const router = useRouter();
  const nextLocale = locale === "en" ? "ar" : "en";

  function changeLocale() {
    document.cookie = `NEXT_LOCALE=${nextLocale}; Path=/; Max-Age=31536000; SameSite=Lax`;
    router.refresh();
  }

  return (
    <Button type="button" variant="secondary" size="sm" onClick={changeLocale}
      aria-label={locale === "en" ? t("switchToArabic") : t("switchToEnglish")}
      className="shrink-0 gap-2">
      <Languages className="size-4" />
      <span>{locale === "en" ? t("arabic") : t("english")}</span>
    </Button>
  );
}
