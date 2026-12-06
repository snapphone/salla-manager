import type { Metadata } from "next";
import type { ReactNode } from "react";
import {NextIntlClientProvider} from "next-intl";
import {getLocale, getMessages} from "next-intl/server";
import {AppProviders} from "@/components/providers/app-providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "Salla Manager",
  description: "Central operations dashboard for multiple Salla stores",
};

export default async function RootLayout({children}: {children: ReactNode}) {
  const locale = await getLocale();
  const messages = await getMessages();

  return (
    <html lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>
      <body>
        <NextIntlClientProvider locale={locale} messages={messages}>
          <AppProviders>{children}</AppProviders>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
