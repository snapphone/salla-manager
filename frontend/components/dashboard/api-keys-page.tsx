"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Copy, KeyRound, Plus, RefreshCw, ShieldCheck, Ban } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";
import { useAuth } from "@/components/providers/auth-provider";

type StoreOption = { id: string; name: string };
type APIKey = { id: string; name: string; description?: string | null; key_prefix: string; scopes: string[]; store_ids: string[]; expires_at?: string | null; last_used_at?: string | null; revoked_at?: string | null; created_at: string };
const scopeOptions = ["stores.read", "products.read", "inventory.read", "orders.read", "customers.read", "analytics.read"];

export function APIKeysPage() {
  const locale = useLocale();
  const dateLocale = locale === "ar" ? "ar-SA" : "en-US";
  const t = useTranslations("UI.ApiKeysPage");
  const { apiFetch } = useAuth();
  const [items, setItems] = useState<APIKey[]>([]);
  const [stores, setStores] = useState<StoreOption[]>([]);
  const [selectedStores, setSelectedStores] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [scopes, setScopes] = useState<string[]>(["stores.read"]);
  const [expiresAt, setExpiresAt] = useState("");
  const [oneTimeSecret, setOneTimeSecret] = useState("");
  const [createOpen, setCreateOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await apiFetch("/api-keys", { cache: "no-store" });
      if (!response.ok) throw new Error(response.status === 403 ? t("permissionDenied") : t("unableLoad"));
      setItems(await response.json() as APIKey[]);
    } catch (e) { setError(e instanceof Error ? e.message : t("unableLoad")); }
    finally { setLoading(false); }
  }, [apiFetch, t]);

  useEffect(() => {
    void load();
    void apiFetch("/stores", { cache: "no-store" }).then(async response => {
      if (!response.ok) throw new Error(t("unableLoadStores"));
      const data = await response.json() as StoreOption[];
      setStores(data);
      setSelectedStores(data.map(store => store.id));
    }).catch(e => setError(e instanceof Error ? e.message : "Unable to load stores."));
  }, [load, apiFetch, t]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice(""); setOneTimeSecret("");
    try {
      const response = await apiFetch("/api-keys", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, description: description || null, scopes, store_ids: selectedStores, expires_at: expiresAt ? new Date(expiresAt).toISOString() : null }) });
      const payload = await response.json() as { detail?: string; key?: string };
      if (!response.ok || !payload.key) throw new Error(payload.detail || t("unableCreate"));
      setOneTimeSecret(payload.key); setName(""); setDescription(""); setExpiresAt(""); setScopes(["stores.read"]); setNotice(t("createdNotice")); setCreateOpen(false); await load();
    } catch (e) { setError(e instanceof Error ? e.message : t("unableCreate")); }
    finally { setBusy(false); }
  }

  async function action(id: string, verb: "revoke" | "rotate") {
    if (verb === "revoke" && !window.confirm(t("confirmRevoke"))) return;
    setBusy(true); setError(""); setNotice(""); setOneTimeSecret("");
    try {
      const response = await apiFetch("/api-keys/" + id + "/" + verb, { method: "POST" });
      const payload = await response.json() as { detail?: string; key?: string };
      if (!response.ok) throw new Error(payload.detail || t("actionFailed"));
      if (payload.key) { setOneTimeSecret(payload.key); setNotice(t("rotatedNotice")); }
      else setNotice(t("revokedNotice"));
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : t("actionFailed")); }
    finally { setBusy(false); }
  }

  return <>
    <PageHeading eyebrow={t("eyebrow")} title={t("title")} description={t("description")} action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw className="size-4" /> {t("refresh")}</Button>} />
    <div className="mb-5 flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"><ShieldCheck className="mt-0.5 size-5 shrink-0" /><p>{t("securityNotice")}</p></div>
    {error ? <div role="alert" className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</div> : null}
    {notice ? <div role="status" className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div> : null}
    {oneTimeSecret ? <Card className="mb-5 border-emerald-300"><CardHeader><CardTitle className="text-emerald-800">{t("copyTitle")}</CardTitle></CardHeader><CardContent><div className="flex flex-col gap-2 sm:flex-row"><Input readOnly value={oneTimeSecret} className="font-mono text-xs" /><Button onClick={() => void navigator.clipboard.writeText(oneTimeSecret)}><Copy className="size-4" /> {t("copyKey")}</Button></div><p className="mt-2 text-xs text-slate-500">{t("oneTimeSecret")}</p></CardContent></Card> : null}
    <div className="mb-5 flex justify-end"><Button onClick={() => setCreateOpen(true)}><Plus className="size-4" /> {t("createTitle")}</Button></div>
    <Dialog open={createOpen} onClose={() => { if (!busy) setCreateOpen(false); }} title={t("createTitle")} description={t("description")}>
      <form onSubmit={create} className="space-y-4">
        {error ? <p role="alert" className="text-sm text-rose-700">{error}</p> : null}
        <div><label className="mb-1.5 block text-xs font-medium">{t("keyName")}</label><Input value={name} onChange={e => setName(e.target.value)} required minLength={2} maxLength={120} placeholder={t("keyNamePlaceholder")} /></div>
        <div><label className="mb-1.5 block text-xs font-medium">{t("descriptionLabel")}</label><Input value={description} onChange={e => setDescription(e.target.value)} maxLength={1000} placeholder={t("keyDescriptionPlaceholder")} /></div>
        <div><label className="mb-2 block text-xs font-medium">{t("allowedStores")}</label><div className="max-h-36 space-y-2 overflow-y-auto rounded-lg border p-3">{stores.length ? stores.map(store => <label key={store.id} className="flex items-center gap-2 text-xs text-slate-600"><input type="checkbox" checked={selectedStores.includes(store.id)} onChange={e => setSelectedStores(old => e.target.checked ? [...old, store.id] : old.filter(id => id !== store.id))} />{store.name}</label>) : <p className="text-xs text-slate-500">{t("noAccessibleStores")}</p>}</div></div>
        <div><label className="mb-2 block text-xs font-medium">{t("permissions")}</label><div className="grid grid-cols-2 gap-2">{scopeOptions.map(scope => <label key={scope} className="flex items-center gap-2 text-xs text-slate-600"><input type="checkbox" checked={scopes.includes(scope)} onChange={e => setScopes(old => e.target.checked ? [...old, scope] : old.filter(x => x !== scope))} />{scope}</label>)}</div></div>
        <div><label className="mb-1.5 block text-xs font-medium">{t("expiration")}</label><Input type="datetime-local" value={expiresAt} onChange={e => setExpiresAt(e.target.value)} /></div>
        <Button type="submit" disabled={busy || !name.trim() || scopes.length === 0 || selectedStores.length === 0}><KeyRound className="size-4" /> {busy ? t("working") : t("generate")}</Button>
      </form>
    </Dialog>
    <Card><CardHeader><CardTitle>{t("existingTitle")}</CardTitle></CardHeader><CardContent>
        {loading ? <p className="py-8 text-center text-sm text-slate-500">{t("loading")}</p> : items.length === 0 ? <div className="py-8 text-center text-sm text-slate-500">{t("noKeys")}</div> :
          <div className="space-y-3">{items.map(item => <div key={item.id} className="rounded-xl border border-border p-4">
            <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="font-semibold text-slate-900">{item.name}</p><p className="mt-1 font-mono text-xs text-slate-500">{item.key_prefix}••••••••</p><p className="mt-2 text-xs text-slate-500">{t("storesCountLabel", { count: item.store_ids.length })} · {t("scopes")}: {item.scopes.join(", ")}</p><p className="mt-1 text-xs text-slate-500">{t("created")} {new Date(item.created_at).toLocaleString(dateLocale)} · {t("lastUsed")} {item.last_used_at ? new Date(item.last_used_at).toLocaleString(dateLocale) : t("never")}</p>{item.expires_at ? <p className="mt-1 text-xs text-slate-500">{t("expires")} {new Date(item.expires_at).toLocaleString(dateLocale)}</p> : null}</div>
              <span className={"rounded-full px-2.5 py-1 text-[11px] font-semibold " + (item.revoked_at ? "bg-slate-100 text-slate-500" : "bg-emerald-50 text-emerald-700")}>{item.revoked_at ? t("revoked") : t("active")}</span></div>
            {!item.revoked_at ? <div className="mt-3 flex gap-2"><Button size="sm" variant="secondary" disabled={busy} onClick={() => void action(item.id, "rotate")}><RefreshCw className="size-3.5" /> {t("rotate")}</Button><Button size="sm" variant="danger" disabled={busy} onClick={() => void action(item.id, "revoke")}><Ban className="size-3.5" /> {t("revoke")}</Button></div> : null}
          </div>)}</div>}
      </CardContent></Card>
  </>;
}
