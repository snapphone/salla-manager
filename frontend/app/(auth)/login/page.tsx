"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { ArrowRight, LockKeyhole, Store } from "lucide-react";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { LanguageSwitcher } from "@/components/ui/language-switcher";

export default function LoginPage() {
  const t = useTranslations("UI.Login");
  const router = useRouter();
  const { login, isAuthenticated, isLoading } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      router.replace("/dashboard");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("signIn"));
    } finally {
      setSubmitting(false);
    }
  }

  useEffect(() => {
    if (!isLoading && isAuthenticated) router.replace("/dashboard");
  }, [isLoading, isAuthenticated, router]);

  return (
    <main className="grid min-h-screen bg-white lg:grid-cols-[1fr_0.9fr]">
      <section className="relative hidden overflow-hidden bg-[#111b2e] p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex size-11 items-center justify-center rounded-xl bg-blue-500">
            <Store className="size-6" />
          </div>
          <div>
            <p className="font-semibold tracking-wide">Salla Manager</p>
            <p className="text-xs text-slate-400">Central store operations</p>
          </div>
        </div>
        <div className="relative z-10 max-w-xl pb-12">
          <p className="mb-4 text-sm font-semibold uppercase tracking-[0.22em] text-blue-300">
            One workspace. Every store.
          </p>
          <h1 className="text-5xl font-semibold leading-[1.12] tracking-tight">
            Manage your Salla operations with clarity.
          </h1>
          <p className="mt-6 max-w-lg text-base leading-8 text-slate-300">
            {t("heroDescription")} {""}
            team across independent stores.
          </p>
        </div>
        <div className="text-xs text-slate-500">Internal operations platform</div>
        <div className="absolute -right-24 top-1/3 size-96 rounded-full border border-white/10" />
        <div className="absolute -right-8 top-[42%] size-64 rounded-full border border-blue-300/20" />
      </section>

      <section className="relative flex items-center justify-center px-4 py-16 sm:px-6 sm:py-12">
        <div className="w-full max-w-md">
          <div className="absolute end-4 top-4 sm:end-6 sm:top-6"><LanguageSwitcher /></div>
          <div className="mb-10 flex items-center gap-3 lg:hidden">
            <div className="flex size-10 items-center justify-center rounded-xl bg-blue-600 text-white">
              <Store className="size-5" />
            </div>
            <span className="font-semibold text-slate-900">Salla Manager</span>
          </div>
          <div className="mb-8">
            <p className="text-sm font-semibold text-blue-700">Welcome back</p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
              Sign in to your workspace
            </h2>
            <p className="mt-3 text-sm leading-6 text-slate-500">
              {t("signInDescription")} {""}
              provide dashboard access.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label htmlFor="email" className="mb-2 block text-sm font-medium text-slate-700">
                Work email
              </label>
              <Input
                id="email"
                type="email"
                autoComplete="username"
                placeholder="admin@company.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />
            </div>
            <div>
              <label htmlFor="password" className="mb-2 block text-sm font-medium text-slate-700">
                Password
              </label>
              <div className="relative">
                <LockKeyhole className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  placeholder=t("enterPassword")
                  className="ps-10"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
              </div>
            </div>
            {error ? (
              <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
                {error}
              </div>
            ) : null}
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? t("signingIn") : t("signIn")}
              {!submitting ? <ArrowRight className="size-4" /> : null}
            </Button>
          </form>
          <p className="mt-8 text-center text-xs leading-5 text-slate-400">
            Access is controlled by your assigned role and store permissions.
          </p>
        </div>
      </section>
    </main>
  );
}
