"use client";
import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Plus, RefreshCw, Store as StoreIcon } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useStores } from "@/hooks/use-stores";
import { useAuth } from "@/components/providers/auth-provider";
import { Input } from "@/components/ui/input";

export default function StoresPage() {
  const { stores, isLoading, error, refresh } = useStores();
  const { apiFetch } = useAuth();
  const [name, setName] = useState("");
  const [merchantId, setMerchantId] = useState("");
  const [domain, setDomain] = useState("");
  const [currency, setCurrency] = useState("SAR");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const [notice, setNotice] = useState("");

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
      setNotice("Store record created. Complete Salla app authorization to activate its connection.");
      await refresh();
    } catch (cause) {
      setFormError(cause instanceof Error ? cause.message : "Unable to create store");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeading eyebrow="Workspace" title="Stores" description="Manage the independent Salla stores connected to your central workspace."
        action={<Button variant="secondary" onClick={() => void refresh()} disabled={isLoading}><RefreshCw className="size-4" /> Refresh</Button>} />
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {formError ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{formError}</div> : null}
      {notice ? <div role="status" className="mb-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{notice}</div> : null}
      <Card className="mb-5">
        <CardContent className="pt-5">
          <div className="mb-4 flex items-center gap-2"><Plus className="size-4 text-blue-700" /><h2 className="text-sm font-semibold text-slate-900">Register a store</h2></div>
          <form onSubmit={createStore} className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            <div><label htmlFor="store-name" className="mb-1.5 block text-xs font-medium text-slate-600">Store name</label><Input id="store-name" value={name} onChange={(event) => setName(event.target.value)} required maxLength={200} /></div>
            <div><label htmlFor="merchant-id" className="mb-1.5 block text-xs font-medium text-slate-600">Salla merchant ID</label><Input id="merchant-id" value={merchantId} onChange={(event) => setMerchantId(event.target.value)} maxLength={100} required /></div>
            <div><label htmlFor="store-domain" className="mb-1.5 block text-xs font-medium text-slate-600">Store domain (optional)</label><Input id="store-domain" value={domain} onChange={(event) => setDomain(event.target.value)} maxLength={255} placeholder="store.salla.sa" /></div>
            <div className="flex items-end gap-2"><div className="min-w-0 flex-1"><label htmlFor="store-currency" className="mb-1.5 block text-xs font-medium text-slate-600">Currency</label><Input id="store-currency" value={currency} onChange={(event) => setCurrency(event.target.value.toUpperCase())} minLength={3} maxLength={3} required /></div><Button type="submit" disabled={saving}>{saving ? "Saving…" : "Add store"}</Button></div>
          </form>
          <p className="mt-3 text-[11px] text-slate-400">Salla authorization can also create the store record automatically when the merchant installs your app.</p>
        </CardContent>
      </Card>
      <Card><CardContent className="pt-5">
        {error ? <div className="py-10 text-center text-sm text-slate-500">Store records could not be loaded.</div> : isLoading ? <div className="py-14 text-center text-sm text-slate-400">Loading stores…</div> :
          stores.length === 0 ? <EmptyState icon={StoreIcon} title="No stores found" description="When a Salla store is authorized or assigned to your account, it will appear here." /> :
          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] text-left text-sm">
              <thead><tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                <th className="pb-3 pr-4">Store name</th><th className="pb-3 pr-4">Salla merchant ID</th><th className="pb-3 pr-4">Domain</th><th className="pb-3 pr-4">Currency</th><th className="pb-3 pr-4">Connection</th><th className="pb-3"> </th>
              </tr></thead>
              <tbody className="divide-y divide-slate-100">
                {stores.map((store) => <tr key={store.id}>
                  <td className="py-4 pr-4 font-semibold text-slate-800">{store.name}</td>
                  <td className="py-4 pr-4 font-mono text-xs text-slate-500">{store.salla_store_id || "—"}</td>
                  <td className="py-4 pr-4 text-slate-600">{store.domain || "—"}</td>
                  <td className="py-4 pr-4 text-slate-600">{store.currency_code}</td>
                  <td className="py-4 pr-4"><Badge variant={store.connected === true ? "success" : store.connected === false ? "warning" : "muted"}>{store.connected === true ? "Connected" : store.connection_status === "reauthorization_required" ? "Reauthorization required" : store.connection_status === "not_connected" ? "Not connected" : store.connection_status?.replaceAll("_", " ") || "Unknown"}</Badge></td>
                  <td className="py-4 text-right"><Link href={"/products?store_id=" + store.id} className="text-xs font-semibold text-blue-700 hover:underline">Open store</Link></td>
                </tr>)}
              </tbody>
            </table>
          </div>
        }
      </CardContent></Card>
    </>
  );
}
