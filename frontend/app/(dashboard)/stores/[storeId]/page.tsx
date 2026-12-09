"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";
import { ArrowLeft, ExternalLink, RefreshCw, Save, Store as StoreIcon, Link2, Unplug } from "lucide-react";
import { useParams } from "next/navigation";
import { PageHeading } from "@/components/dashboard/page-heading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/components/providers/auth-provider";

type StoreRecord = {
  id: string;
  name: string;
  salla_store_id: string | null;
  domain: string | null;
  currency_code: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

type StoreConnection = {
  store_id: string;
  connection_id?: string;
  provider?: string;
  external_account_id?: string | null;
  connected: boolean;
  status: string;
  granted_scopes?: string[];
  access_token_expires_at?: string | null;
};

function formatDate(value: string | null | undefined, locale: string, unavailable = "Not available") {
  if (!value) return unavailable;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? unavailable : new Intl.DateTimeFormat(locale, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export default function StoreDetailsPage() {
  const locale = useLocale();
  const dateLocale = locale === "ar" ? "ar-SA" : "en-US";
  const t = useTranslations("UI.StoreDetail");
  const common = useTranslations("UI.Common");
  const params = useParams<{ storeId: string }>();
  const storeId = params.storeId;
  const { apiFetch } = useAuth();
  const [store, setStore] = useState<StoreRecord | null>(null);
  const [connection, setConnection] = useState<StoreConnection | null>(null);
  const [name, setName] = useState("");
  const [domain, setDomain] = useState("");
  const [currency, setCurrency] = useState("SAR");
  const [isActive, setIsActive] = useState(true);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [connectionAction, setConnectionAction] = useState<"reauthorize" | "disconnect" | null>(null);

  const load = useCallback(async () => {
    if (!storeId) return;
    setLoading(true);
    setError("");
    try {
      const [storeResponse, connectionResponse] = await Promise.all([
        apiFetch("/stores/" + encodeURIComponent(storeId), { cache: "no-store" }),
        apiFetch("/stores/" + encodeURIComponent(storeId) + "/connection", { cache: "no-store" }),
      ]);
      if (!storeResponse.ok) {
        let message = t("unableLoad") + " (" + storeResponse.status + ")";
        try { const payload = (await storeResponse.json()) as { detail?: string }; message = payload.detail || message; } catch {}
        throw new Error(message);
      }
      const record = (await storeResponse.json()) as StoreRecord;
      setStore(record);
      setName(record.name);
      setDomain(record.domain || "");
      setCurrency(record.currency_code);
      setIsActive(record.is_active);
      if (connectionResponse.ok) {
        setConnection((await connectionResponse.json()) as StoreConnection);
      } else {
        setConnection(null);
      }
    } catch (cause) {
      setStore(null);
      setConnection(null);
      setError(cause instanceof Error ? cause.message : t("unableLoad"));
    } finally {
      setLoading(false);
    }
  }, [apiFetch, storeId, t]);

  useEffect(() => { void load(); }, [load]);

  async function saveStore(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!store) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/stores/" + encodeURIComponent(store.id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          domain: domain.trim(),
          currency_code: currency.trim().toUpperCase(),
          is_active: isActive,
        }),
      });
      if (!response.ok) {
        let message = t("unableUpdate") + " (" + response.status + ")";
        try { const payload = (await response.json()) as { detail?: string }; message = payload.detail || message; } catch {}
        throw new Error(message);
      }
      const updated = (await response.json()) as StoreRecord;
      setStore(updated);
      setName(updated.name);
      setDomain(updated.domain || "");
      setCurrency(updated.currency_code);
      setIsActive(updated.is_active);
      setNotice(t("saved"));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("unableUpdate"));
    } finally {
      setSaving(false);
    }
  }

  async function reauthorizeSalla() {
    if (!store || connectionAction) return;
    if (!window.confirm(t("reauthorizeConfirm"))) return;
    setConnectionAction("reauthorize");
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/stores/" + encodeURIComponent(store.id) + "/reauthorize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      const payload = (await response.json().catch(() => ({}))) as { detail?: string; authorization_url?: string };
      if (!response.ok) throw new Error(payload.detail || t("reauthorizeFailed"));
      if (!payload.authorization_url || !payload.authorization_url.startsWith("https://s.salla.sa/apps/install/")) {
        throw new Error(t("reauthorizeFailed"));
      }
      window.location.assign(payload.authorization_url);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("reauthorizeFailed"));
      setConnectionAction(null);
    }
  }

  async function disconnectSalla() {
    if (!store || connectionAction) return;
    if (!window.confirm(t("disconnectConfirm"))) return;
    setConnectionAction("disconnect");
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/stores/" + encodeURIComponent(store.id) + "/disconnect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      const payload = (await response.json().catch(() => ({}))) as { detail?: string; status?: string; connected?: boolean };
      if (!response.ok) throw new Error(payload.detail || t("disconnectFailed"));
      setConnection((current) => current ? { ...current, connected: false, status: payload.status || "disconnected" } : {
        store_id: store.id, connected: false, status: payload.status || "disconnected",
      });
      setNotice(t("disconnected"));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("disconnectFailed"));
    } finally {
      setConnectionAction(null);
    }
  }

  const connectionLabel = connection?.connected
    ? common("connected")
    : connection?.status === "reauthorization_required"
      ? common("reauthorizationRequired")
      : connection?.status === "not_connected"
        ? common("notConnected")
        : connection?.status?.replaceAll("_", " ") || common("unknown");

  return (
    <>
      <PageHeading
        eyebrow={t("eyebrow")}
        title={store?.name || t("title")}
        description={t("description")}
        action={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => void load()} disabled={loading}>
              <RefreshCw className="size-4" /> {t("refresh")}
            </Button>
            <Link href="/stores" className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-border bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2">
              <ArrowLeft className="size-4" /> {t("back")}
            </Link>
          </div>
        }
      />

      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {notice ? <div role="status" className="mb-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{notice}</div> : null}

      {loading ? (
        <div className="py-16 text-center text-sm text-slate-400">{t("loading")}</div>
      ) : !store ? (
        <Card><CardContent className="py-12 text-center">
          <StoreIcon className="mx-auto mb-3 size-8 text-slate-300" />
          <p className="text-sm font-semibold text-slate-800">{t("unavailable")}</p>
          <p className="mt-1 text-xs text-slate-500">{t("unavailableDescription")}</p>
          <Link href="/stores" className="mt-4 inline-block text-sm font-semibold text-blue-700 hover:underline">{t("return")}</Link>
        </CardContent></Card>
      ) : (
        <div className="grid gap-5 xl:grid-cols-[1.15fr_0.85fr]">
          <Card>
            <CardHeader>
              <CardTitle>{t("configuration")}</CardTitle>
              <p className="text-xs text-slate-500">{t("configurationHelp")}</p>
            </CardHeader>
            <CardContent>
              <form onSubmit={saveStore} className="space-y-4">
                <div>
                  <label htmlFor="detail-store-name" className="mb-1.5 block text-xs font-medium text-slate-600">{t("storeName")}</label>
                  <Input id="detail-store-name" value={name} onChange={(event) => setName(event.target.value)} required maxLength={200} />
                </div>
                <div>
                  <label htmlFor="detail-store-domain" className="mb-1.5 block text-xs font-medium text-slate-600">{t("storeDomain")}</label>
                  <Input id="detail-store-domain" value={domain} onChange={(event) => setDomain(event.target.value)} maxLength={255} placeholder="store.salla.sa" />
                </div>
                <div>
                  <label htmlFor="detail-store-currency" className="mb-1.5 block text-xs font-medium text-slate-600">{t("currencyCode")}</label>
                  <Input id="detail-store-currency" value={currency} onChange={(event) => setCurrency(event.target.value.toUpperCase())} minLength={3} maxLength={3} required />
                  <p className="mt-1 text-[11px] text-slate-400">{t("currencyHelp")}</p>
                </div>
                <label className="flex items-center gap-2 rounded-lg border border-border px-3 py-3 text-sm text-slate-700">
                  <input type="checkbox" checked={isActive} onChange={(event) => setIsActive(event.target.checked)} className="size-4 rounded border-slate-300 accent-blue-600" />
                  {t("activeStore")}
                </label>
                <Button type="submit" disabled={saving || !name.trim() || currency.trim().length !== 3}>
                  <Save className="size-4" /> {saving ? t("saving") : t("saveChanges")}
                </Button>
              </form>
            </CardContent>
          </Card>

          <div className="space-y-5">
            <Card>
              <CardHeader><div className="flex items-center justify-between gap-3"><CardTitle>{t("sallaConnection")}</CardTitle><Badge variant={connection?.connected ? "success" : connection?.status === "reauthorization_required" ? "warning" : "muted"}>{connectionLabel}</Badge></div></CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex justify-between gap-4"><span className="text-slate-500">{t("merchantId")}</span><span className="break-all text-right font-mono text-xs text-slate-700">{store.salla_store_id || "—"}</span></div>
                <div className="flex justify-between gap-4"><span className="text-slate-500">{t("externalAccount")}</span><span className="break-all text-right font-mono text-xs text-slate-700">{connection?.external_account_id || "—"}</span></div>
                <div className="flex justify-between gap-4"><span className="text-slate-500">{t("tokenExpires")}</span><span className="text-right text-xs text-slate-700">{formatDate(connection?.access_token_expires_at, dateLocale, t("notAvailable"))}</span></div>
                <div className="border-t border-slate-100 pt-3">
                  <p className="mb-2 text-xs font-medium text-slate-500">{t("grantedScopes")}</p>
                  {connection?.granted_scopes?.length ? <div className="flex flex-wrap gap-1.5">{connection.granted_scopes.map((scope) => <Badge key={scope} variant="muted">{scope}</Badge>)}</div> : <p className="text-xs text-slate-400">{t("noScopes")}</p>}
                </div>
                <p className="rounded-lg bg-slate-50 px-3 py-2 text-[11px] leading-5 text-slate-500">{t("credentialsNotice")}</p>
                <div className="grid gap-2 sm:grid-cols-2">
                  <Button type="button" onClick={() => void reauthorizeSalla()} disabled={connectionAction !== null || !store.salla_store_id}>
                    <Link2 className="size-4" /> {connectionAction === "reauthorize" ? t("reauthorizing") : t("reauthorize")}
                  </Button>
                  <Button type="button" variant="destructive" onClick={() => void disconnectSalla()} disabled={connectionAction !== null || !connection?.connected}>
                    <Unplug className="size-4" /> {connectionAction === "disconnect" ? t("disconnecting") : t("disconnect")}
                  </Button>
                </div>
                <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] leading-5 text-amber-800">{t("disconnectScopeNotice")}</p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle>{t("recordInfo")}</CardTitle></CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex justify-between gap-4"><span className="text-slate-500">{t("storeId")}</span><span className="break-all text-right font-mono text-[11px] text-slate-600">{store.id}</span></div>
                <div className="flex justify-between gap-4"><span className="text-slate-500">{t("created")}</span><span className="text-right text-xs text-slate-700">{formatDate(store.created_at, dateLocale, t("notAvailable"))}</span></div>
                <div className="flex justify-between gap-4"><span className="text-slate-500">{t("lastUpdated")}</span><span className="text-right text-xs text-slate-700">{formatDate(store.updated_at, dateLocale, t("notAvailable"))}</span></div>
                <div className="flex justify-between gap-4"><span className="text-slate-500">{t("recordStatus")}</span><Badge variant={store.is_active ? "success" : "muted"}>{store.is_active ? common("active") : common("inactive")}</Badge></div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle>{t("storeOperations")}</CardTitle><p className="text-xs text-slate-500">{t("storeOperationsHelp")}</p></CardHeader>
              <CardContent className="grid gap-2 sm:grid-cols-2">
                <Link href={"/products?store_id=" + store.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50">{t("products")} <ExternalLink className="size-3.5 text-slate-400" /></Link>
                <Link href={"/inventory?store_id=" + store.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50">{t("inventory")} <ExternalLink className="size-3.5 text-slate-400" /></Link>
                <Link href={"/orders?store_id=" + store.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50">{t("orders")} <ExternalLink className="size-3.5 text-slate-400" /></Link>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
