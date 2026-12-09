"use client";

import { useMemo, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Plus, RefreshCw, Search, Store as StoreIcon } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useStores } from "@/hooks/use-stores";
import { useAuth } from "@/components/providers/auth-provider";
import { Input } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";

type ConnectionFilter = "all" | "connected" | "not_connected" | "reauthorization_required";

export default function StoresPage() {
  const t = useTranslations("UI.StoresPage");
  const common = useTranslations("UI.Common");
  const nav = useTranslations("Dashboard");
  const { stores, isLoading, error, refresh } = useStores();
  const { apiFetch } = useAuth();
  const [name, setName] = useState("");
  const [merchantId, setMerchantId] = useState("");
  const [domain, setDomain] = useState("");
  const [currency, setCurrency] = useState("SAR");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [connectionFilter, setConnectionFilter] = useState<ConnectionFilter>("all");
  const [createOpen, setCreateOpen] = useState(false);

  const connectionCounts = useMemo(() => ({
    connected: stores.filter((store) => store.connected === true).length,
    notConnected: stores.filter((store) => store.connection_status === "not_connected").length,
    reauthorization: stores.filter((store) => store.connection_status === "reauthorization_required").length,
  }), [stores]);

  const filteredStores = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    return stores.filter((store) => {
      const matchesSearch = !query || [store.name, store.salla_store_id, store.domain]
        .some((value) => value?.toLocaleLowerCase().includes(query));
      const matchesConnection = connectionFilter === "all"
        || (connectionFilter === "connected" && store.connected === true)
        || (connectionFilter === "not_connected" && store.connection_status === "not_connected")
        || (connectionFilter === "reauthorization_required" && store.connection_status === "reauthorization_required");
      return matchesSearch && matchesConnection;
    });
  }, [stores, search, connectionFilter]);

  async function createStore(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setNotice("");
    try {
      const response = await apiFetch("/stores", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          salla_store_id: merchantId.trim() || null,
          domain: domain.trim() || null,
          currency_code: currency,
        }),
      });
      if (!response.ok) {
        let message = "Unable to create store (" + response.status + ")";
        try { const payload = (await response.json()) as { detail?: string }; message = payload.detail || message; } catch {}
        throw new Error(message);
      }
      setName("");
      setMerchantId("");
      setDomain("");
      setCurrency("SAR");
      setCreateOpen(false);
      setNotice(t("storeCreatedNotice"));
      await refresh();
    } catch (cause) {
      setFormError(cause instanceof Error ? cause.message : "Unable to create store");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeading eyebrow={nav("workspace")} title={common("stores")} description={t("description")}
        action={<Button variant="secondary" onClick={() => void refresh()} disabled={isLoading}><RefreshCw className="size-4" /> {common("refresh")}</Button>} />
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {formError ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{formError}</div> : null}
      {notice ? <div role="status" className="mb-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{notice}</div> : null}
      <div className="mb-5 flex justify-end"><Button onClick={() => setCreateOpen(true)}><Plus className="size-4" /> {t("registerStore")}</Button></div>
      <Dialog open={createOpen} onClose={() => { if (!saving) setCreateOpen(false); }} title={t("registerStore")} description={t("authorizationAutoCreate")}>
        <form onSubmit={createStore} className="grid gap-3 sm:grid-cols-2">
            <div><label htmlFor="store-name" className="mb-1.5 block text-xs font-medium text-slate-600">{t("storeName")}</label><Input id="store-name" value={name} onChange={(event) => setName(event.target.value)} required maxLength={200} /></div>
            <div><label htmlFor="merchant-id" className="mb-1.5 block text-xs font-medium text-slate-600">{t("merchantId")}</label><Input id="merchant-id" value={merchantId} onChange={(event) => setMerchantId(event.target.value)} maxLength={100} required /></div>
            <div><label htmlFor="store-domain" className="mb-1.5 block text-xs font-medium text-slate-600">{t("storeDomainOptional")}</label><Input id="store-domain" value={domain} onChange={(event) => setDomain(event.target.value)} maxLength={255} placeholder="store.salla.sa" /></div>
            <div className="flex items-end gap-2"><div className="min-w-0 flex-1"><label htmlFor="store-currency" className="mb-1.5 block text-xs font-medium text-slate-600">{t("currency")}</label><Input id="store-currency" value={currency} onChange={(event) => setCurrency(event.target.value.toUpperCase())} minLength={3} maxLength={3} required /></div><Button type="submit" disabled={saving}>{saving ? common("saving") : t("addStore")}</Button></div>
          <div className="flex justify-end sm:col-span-2"><Button type="submit" disabled={saving}>{saving ? common("saving") : t("addStore")}</Button></div>
        </form>
      </Dialog>

      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        <Card><CardContent className="py-4"><p className="text-xs font-medium text-slate-500">{t("connectedStores")}</p><p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{connectionCounts.connected}</p></CardContent></Card>
        <Card><CardContent className="py-4"><p className="text-xs font-medium text-slate-500">{t("notConnected")}</p><p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{connectionCounts.notConnected}</p></CardContent></Card>
        <Card><CardContent className="py-4"><p className="text-xs font-medium text-slate-500">{t("reauthorizationRequired")}</p><p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{connectionCounts.reauthorization}</p></CardContent></Card>
      </div>

      <Card><CardContent className="pt-5">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div><h2 className="text-sm font-semibold text-slate-900">{t("storeDirectory")}</h2><p className="mt-1 text-xs text-slate-500">{t("storesCount", { visible: filteredStores.length, total: stores.length })}</p></div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative sm:w-64"><Search className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" /><Input aria-label={t("searchStores")} className="ps-9" value={search} onChange={(event) => setSearch(event.target.value)} placeholder={t("searchPlaceholder")} /></div>
            <select aria-label={t("filterConnection")} value={connectionFilter} onChange={(event) => setConnectionFilter(event.target.value as ConnectionFilter)} className="h-10 rounded-lg border border-border bg-white px-3 text-sm text-slate-700 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100">
              <option value="all">{t("allConnections")}</option>
              <option value="connected">{common("connected")}</option>
              <option value="not_connected">{common("notConnected")}</option>
              <option value="reauthorization_required">{common("reauthorizationRequired")}</option>
            </select>
          </div>
        </div>
        {error ? <div className="py-10 text-center text-sm text-slate-500">{t("storeRecordsUnavailable")}</div> : isLoading ? <div className="py-14 text-center text-sm text-slate-400">{t("loadingStores")}</div> :
          stores.length === 0 ? <EmptyState icon={StoreIcon} title={t("noStoresFound")} description={t("noStoresDescription")} /> :
          filteredStores.length === 0 ? <div className="py-12 text-center"><p className="text-sm font-medium text-slate-700">{t("noMatchingStores")}</p><p className="mt-1 text-xs text-slate-500">{t("tryDifferentSearch")}</p><Button className="mt-3" variant="secondary" size="sm" onClick={() => { setSearch(""); setConnectionFilter("all"); }}>{common("clearFilters")}</Button></div> :
          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] text-left text-sm">
              <thead><tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                <th className="pb-3 pr-4">{t("storeName")}</th><th className="pb-3 pr-4">{t("merchantId")}</th><th className="pb-3 pr-4">{common("domain")}</th><th className="pb-3 pr-4">{common("currency")}</th><th className="pb-3 pr-4">{t("connection")}</th><th className="pb-3"> </th>
              </tr></thead>
              <tbody className="divide-y divide-slate-100">
                {filteredStores.map((store) => <tr key={store.id}>
                  <td className="py-4 pr-4 font-semibold text-slate-800">{store.name}</td>
                  <td className="py-4 pr-4 font-mono text-xs text-slate-500">{store.salla_store_id || "—"}</td>
                  <td className="py-4 pr-4 text-slate-600">{store.domain || "—"}</td>
                  <td className="py-4 pr-4 text-slate-600">{store.currency_code}</td>
                  <td className="py-4 pr-4"><Badge variant={store.connected === true ? "success" : store.connected === false ? "warning" : "muted"}>{store.connected === true ? common("connected") : store.connection_status === "reauthorization_required" ? common("reauthorizationRequired") : store.connection_status === "not_connected" ? common("notConnected") : store.connection_status?.replaceAll("_", " ") || common("unknown")}</Badge></td>
                  <td className="py-4 text-right"><Link href={"/stores/" + store.id} className="text-xs font-semibold text-blue-700 hover:underline">{t("manageStore")}</Link></td>
                </tr>)}
              </tbody>
            </table>
          </div>
        }
      </CardContent></Card>
    </>
  );
}
