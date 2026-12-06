"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { Save, Settings, RefreshCw, KeyRound } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";

export function StoreSettingsPage() {
  const { apiFetch } = useAuth();
  const { stores, isLoading: storesLoading } = useStores();
  const [storeId, setStoreId] = useState("");
  const [settings, setSettings] = useState<Record<string, unknown>>({});
  const [selectedKey, setSelectedKey] = useState("");
  const [newKey, setNewKey] = useState("");
  const [valueText, setValueText] = useState("{}");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!storeId && stores.length) setStoreId(stores[0].id);
  }, [stores, storeId]);

  const load = useCallback(async () => {
    if (!storeId) return;
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/stores/" + storeId + "/settings", { cache: "no-store" });
      if (!response.ok) throw new Error("Unable to load settings (" + response.status + ")");
      const payload = (await response.json()) as { settings?: Record<string, unknown> };
      const values = payload.settings || {};
      setSettings(values);
      const firstKey = Object.keys(values)[0] || "";
      setSelectedKey(firstKey);
      setValueText(firstKey ? JSON.stringify(values[firstKey], null, 2) : "{}");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load settings");
      setSettings({});
    } finally {
      setLoading(false);
    }
  }, [apiFetch, storeId]);

  useEffect(() => { void load(); }, [load]);

  function chooseKey(key: string) {
    setSelectedKey(key);
    setNewKey("");
    setValueText(JSON.stringify(settings[key], null, 2));
    setNotice("");
  }

  async function saveSetting(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = (newKey || selectedKey).trim();
    if (!storeId || !key) return;
    let parsed: unknown;
    try {
      parsed = JSON.parse(valueText);
    } catch {
      setError("Value must be valid JSON.");
      return;
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      setError("Setting value must be a JSON object.");
      return;
    }
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/stores/" + storeId + "/settings/" + encodeURIComponent(key), {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ value: parsed }),
      });
      if (!response.ok) {
        let message = "Unable to save setting (" + response.status + ")";
        try { const payload = (await response.json()) as { detail?: string }; message = payload.detail || message; } catch {}
        throw new Error(message);
      }
      setNotice("Setting saved.");
      setNewKey("");
      await load();
      setSelectedKey(key);
      setValueText(JSON.stringify(parsed, null, 2));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save setting");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeading eyebrow="Administration" title="Store settings" description="Read and update JSON settings for a selected store." action={<div className="flex gap-2"><Link href="/api-keys" className="inline-flex h-10 items-center justify-center gap-2 whitespace-nowrap rounded-lg border border-border bg-white px-4 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"><KeyRound className="size-4" /> API keys</Link><Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw className="size-4" /> Refresh</Button></div>} />
      <div className="mb-5 max-w-sm">
        <label htmlFor="settings-store" className="mb-2 block text-xs font-semibold text-slate-600">Store</label>
        <Select id="settings-store" className="w-full" value={storeId} onChange={(event) => setStoreId(event.target.value)} disabled={storesLoading || !stores.length}>
          {stores.map((store) => <option key={store.id} value={store.id}>{store.name}</option>)}
        </Select>
      </div>
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {notice ? <div role="status" className="mb-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{notice}</div> : null}
      <div className="grid gap-5 xl:grid-cols-[0.8fr_1.2fr]">
        <Card>
          <CardHeader><CardTitle>Setting keys</CardTitle><p className="text-xs text-slate-500">Existing settings stored for this store.</p></CardHeader>
          <CardContent>
            {error ? <p className="py-8 text-center text-sm text-slate-500">Settings could not be loaded.</p> :
              loading || storesLoading ? <p className="py-8 text-center text-sm text-slate-400">Loading settings…</p> :
              Object.keys(settings).length === 0 ? <EmptyState icon={Settings} title="No settings yet" description="Create the first store setting using a JSON object." /> :
              <div className="space-y-1">
                {Object.keys(settings).sort().map((key) => <button key={key} onClick={() => chooseKey(key)} className={"flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left text-sm " + (selectedKey === key && !newKey ? "bg-blue-50 font-semibold text-blue-800" : "text-slate-600 hover:bg-slate-50")}>
                  <span className="truncate">{key}</span><Badge variant="muted">JSON</Badge>
                </button>)}
              </div>
            }
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>{newKey ? "Create setting" : selectedKey ? "Edit setting" : "New setting"}</CardTitle><p className="text-xs text-slate-500">Values must be valid JSON objects. Do not store credentials or access tokens here.</p></CardHeader>
          <CardContent>
            <form onSubmit={saveSetting} className="space-y-4">
              <div><label htmlFor="setting-key" className="mb-1.5 block text-xs font-medium text-slate-600">Setting key</label>
                <Input id="setting-key" value={newKey || selectedKey} onChange={(event) => { setNewKey(event.target.value); setNotice(""); }} placeholder="e.g. fulfillment_preferences" required maxLength={120} />
              </div>
              <div><label htmlFor="setting-value" className="mb-1.5 block text-xs font-medium text-slate-600">JSON value</label>
                <textarea id="setting-value" value={valueText} onChange={(event) => setValueText(event.target.value)} rows={12} spellCheck={false} className="w-full rounded-lg border border-border bg-slate-950 p-4 font-mono text-xs leading-6 text-slate-100 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100" />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={saving || !storeId}><Save className="size-4" /> {saving ? "Saving…" : "Save setting"}</Button>
                <Button type="button" variant="secondary" onClick={() => { setNewKey(""); setSelectedKey(""); setValueText("{}"); }}>New key</Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
