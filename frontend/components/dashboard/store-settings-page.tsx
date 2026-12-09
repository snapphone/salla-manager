"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Save, Settings, RefreshCw, KeyRound } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Dialog } from "@/components/ui/dialog";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";

export function StoreSettingsPage() {
  const t = useTranslations("UI.SettingsPage");
  const common = useTranslations("UI.Common");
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
  const [dialogOpen, setDialogOpen] = useState(false);

  useEffect(() => {
    if (!storeId && stores.length) setStoreId(stores[0].id);
  }, [stores, storeId]);

  const load = useCallback(async () => {
    if (!storeId) return;
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/stores/" + storeId + "/settings", { cache: "no-store" });
      if (!response.ok) throw new Error(t("unableLoad") + " (" + response.status + ")");
      const payload = (await response.json()) as { settings?: Record<string, unknown> };
      const values = payload.settings || {};
      setSettings(values);
      const firstKey = Object.keys(values)[0] || "";
      setSelectedKey(firstKey);
      setValueText(firstKey ? JSON.stringify(values[firstKey], null, 2) : "{}");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("unableLoad"));
      setSettings({});
    } finally {
      setLoading(false);
    }
  }, [apiFetch, storeId, t]);

  useEffect(() => { void load(); }, [load]);

  function chooseKey(key: string) {
    setSelectedKey(key);
    setNewKey("");
    setValueText(JSON.stringify(settings[key], null, 2));
    setNotice("");
    setDialogOpen(true);
  }

  async function saveSetting(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = (newKey || selectedKey).trim();
    if (!storeId || !key) return;
    let parsed: unknown;
    try {
      parsed = JSON.parse(valueText);
    } catch {
      setError(t("invalidJson"));
      return;
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      setError(t("objectRequired"));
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
        let message = t("unableSave") + " (" + response.status + ")";
        try { const payload = (await response.json()) as { detail?: string }; message = payload.detail || message; } catch {}
        throw new Error(message);
      }
      setNotice(t("saved"));
      setDialogOpen(false);
      setNewKey("");
      await load();
      setSelectedKey(key);
      setValueText(JSON.stringify(parsed, null, 2));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("unableSave"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeading eyebrow={t("eyebrow")} title={t("title")} description={t("description")} action={<div className="flex gap-2"><Link href="/api-keys" className="inline-flex h-10 items-center justify-center gap-2 whitespace-nowrap rounded-lg border border-border bg-white px-4 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"><KeyRound className="size-4" /> {t("apiKeys")}</Link><Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw className="size-4" /> {common("refresh")}</Button></div>} />
      <div className="mb-5 max-w-sm">
        <label htmlFor="settings-store" className="mb-2 block text-xs font-semibold text-slate-600">{t("store")}</label>
        <Select id="settings-store" className="w-full" value={storeId} onChange={(event) => setStoreId(event.target.value)} disabled={storesLoading || !stores.length}>
          {stores.map((store) => <option key={store.id} value={store.id}>{store.name}</option>)}
        </Select>
      </div>
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {notice ? <div role="status" className="mb-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{notice}</div> : null}
      <div className="grid gap-5 xl:grid-cols-[0.8fr_1.2fr]">
        <Card>
          <CardHeader><CardTitle>{t("settingKeys")}</CardTitle><p className="text-xs text-slate-500">{t("existingSettings")}</p></CardHeader>
          <CardContent>
            {error ? <p className="py-8 text-center text-sm text-slate-500">{t("couldNotLoad")}</p> :
              loading || storesLoading ? <p className="py-8 text-center text-sm text-slate-400">{t("loading")}</p> :
              Object.keys(settings).length === 0 ? <EmptyState icon={Settings} title={t("noSettings")} description={t("noSettingsDescription")} /> :
              <div className="space-y-1">
                {Object.keys(settings).sort().map((key) => <button key={key} onClick={() => chooseKey(key)} className={"flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left text-sm " + (selectedKey === key && !newKey ? "bg-blue-50 font-semibold text-blue-800" : "text-slate-600 hover:bg-slate-50")}>
                  <span className="truncate">{key}</span><Badge variant="muted">JSON</Badge>
                </button>)}
              </div>
            }
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>{newKey ? t("createSetting") : selectedKey ? t("editSetting") : t("newSetting")}</CardTitle><p className="text-xs text-slate-500">{t("jsonObjectHelp")}</p></CardHeader>
          <CardContent><Button onClick={() => { setNewKey(""); setSelectedKey(""); setValueText("{}"); setDialogOpen(true); }}>{t("newSetting")}</Button></CardContent>
        </Card>
      </div>
      <Dialog open={dialogOpen} onClose={() => { if (!saving) setDialogOpen(false); }} title={newKey ? t("createSetting") : selectedKey ? t("editSetting") : t("newSetting")} description={t("jsonObjectHelp")}>
        <form onSubmit={saveSetting} className="space-y-4">
          {error ? <p role="alert" className="text-sm text-rose-700">{error}</p> : null}
              <div><label htmlFor="setting-key" className="mb-1.5 block text-xs font-medium text-slate-600">{t("settingKey")}</label>
                <Input id="setting-key" value={newKey || selectedKey} onChange={(event) => { setNewKey(event.target.value); setNotice(""); }} placeholder={t("keyPlaceholder")} required maxLength={120} />
              </div>
              <div><label htmlFor="setting-value" className="mb-1.5 block text-xs font-medium text-slate-600">{t("jsonValue")}</label>
                <textarea id="setting-value" dir="ltr" value={valueText} onChange={(event) => setValueText(event.target.value)} rows={12} spellCheck={false} className="w-full rounded-lg border border-border bg-slate-950 p-4 font-mono text-xs leading-6 text-slate-100 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100" />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={saving || !storeId}><Save className="size-4" /> {saving ? common("saving") : t("saveSetting")}</Button>
                <Button type="button" variant="secondary" onClick={() => { setNewKey(""); setSelectedKey(""); setValueText("{}"); }}>{t("newKey")}</Button>
              </div>
        </form>
      </Dialog>
    </>
  );
}
