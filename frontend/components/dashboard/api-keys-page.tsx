"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Copy, KeyRound, Plus, RefreshCw, ShieldCheck, Ban } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/components/providers/auth-provider";

type StoreOption = { id: string; name: string };
type APIKey = { id: string; name: string; description?: string | null; key_prefix: string; scopes: string[]; store_ids: string[]; expires_at?: string | null; last_used_at?: string | null; revoked_at?: string | null; created_at: string };
const scopeOptions = ["stores.read", "products.read", "inventory.read", "orders.read", "customers.read", "analytics.read"];

export function APIKeysPage() {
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

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await apiFetch("/api-keys", { cache: "no-store" });
      if (!response.ok) throw new Error(response.status === 403 ? "You do not have permission to manage API keys." : "Unable to load API keys.");
      setItems(await response.json() as APIKey[]);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load API keys."); }
    finally { setLoading(false); }
  }, [apiFetch]);

  useEffect(() => {
    void load();
    void apiFetch("/stores", { cache: "no-store" }).then(async response => {
      if (!response.ok) throw new Error("Unable to load stores.");
      const data = await response.json() as StoreOption[];
      setStores(data);
      setSelectedStores(data.map(store => store.id));
    }).catch(e => setError(e instanceof Error ? e.message : "Unable to load stores."));
  }, [load, apiFetch]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice(""); setOneTimeSecret("");
    try {
      const response = await apiFetch("/api-keys", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, description: description || null, scopes, store_ids: selectedStores, expires_at: expiresAt ? new Date(expiresAt).toISOString() : null }) });
      const payload = await response.json() as { detail?: string; key?: string };
      if (!response.ok || !payload.key) throw new Error(payload.detail || "Unable to create API key.");
      setOneTimeSecret(payload.key); setName(""); setDescription(""); setExpiresAt(""); setScopes(["stores.read"]); setNotice("API key created. Copy it now; it will not be shown again."); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to create API key."); }
    finally { setBusy(false); }
  }

  async function action(id: string, verb: "revoke" | "rotate") {
    if (verb === "revoke" && !window.confirm("Revoke this API key? Existing integrations using it will stop working.")) return;
    setBusy(true); setError(""); setNotice(""); setOneTimeSecret("");
    try {
      const response = await apiFetch("/api-keys/" + id + "/" + verb, { method: "POST" });
      const payload = await response.json() as { detail?: string; key?: string };
      if (!response.ok) throw new Error(payload.detail || "Action failed.");
      if (payload.key) { setOneTimeSecret(payload.key); setNotice("Key rotated. Copy the replacement now; it will not be shown again."); }
      else setNotice("API key revoked.");
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Action failed."); }
    finally { setBusy(false); }
  }

  return <>
    <PageHeading eyebrow="Administration" title="API key management" description="Create and manage credentials for trusted integrations and automation." action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw className="size-4" /> Refresh</Button>} />
    <div className="mb-5 flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"><ShieldCheck className="mt-0.5 size-5 shrink-0" /><p>Secrets are displayed only once. Store them in a secure secrets manager and never commit them to source control.</p></div>
    {error ? <div role="alert" className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</div> : null}
    {notice ? <div role="status" className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div> : null}
    {oneTimeSecret ? <Card className="mb-5 border-emerald-300"><CardHeader><CardTitle className="text-emerald-800">Copy your new API key</CardTitle></CardHeader><CardContent><div className="flex flex-col gap-2 sm:flex-row"><Input readOnly value={oneTimeSecret} className="font-mono text-xs" /><Button onClick={() => void navigator.clipboard.writeText(oneTimeSecret)}><Copy className="size-4" /> Copy key</Button></div><p className="mt-2 text-xs text-slate-500">This value cannot be retrieved after you leave this screen.</p></CardContent></Card> : null}
    <div className="grid gap-5 xl:grid-cols-[0.9fr_1.1fr]">
      <Card><CardHeader><CardTitle className="flex items-center gap-2"><Plus className="size-4" /> Create API key</CardTitle></CardHeader><CardContent><form onSubmit={create} className="space-y-4">
        <div><label className="mb-1.5 block text-xs font-medium">Key name</label><Input value={name} onChange={e => setName(e.target.value)} required minLength={2} maxLength={120} placeholder="e.g. n8n automation" /></div>
        <div><label className="mb-1.5 block text-xs font-medium">Description</label><Input value={description} onChange={e => setDescription(e.target.value)} maxLength={1000} placeholder="What will use this key?" /></div>
        <div><label className="mb-2 block text-xs font-medium">Allowed stores</label><div className="max-h-36 space-y-2 overflow-y-auto rounded-lg border p-3">{stores.length ? stores.map(store => <label key={store.id} className="flex items-center gap-2 text-xs text-slate-600"><input type="checkbox" checked={selectedStores.includes(store.id)} onChange={e => setSelectedStores(old => e.target.checked ? [...old, store.id] : old.filter(id => id !== store.id))} />{store.name}</label>) : <p className="text-xs text-slate-500">No accessible stores found.</p>}</div></div>
        <div><label className="mb-2 block text-xs font-medium">Permissions</label><div className="grid grid-cols-2 gap-2">{scopeOptions.map(scope => <label key={scope} className="flex items-center gap-2 text-xs text-slate-600"><input type="checkbox" checked={scopes.includes(scope)} onChange={e => setScopes(old => e.target.checked ? [...old, scope] : old.filter(x => x !== scope))} />{scope}</label>)}</div></div>
        <div><label className="mb-1.5 block text-xs font-medium">Expiration (optional)</label><Input type="datetime-local" value={expiresAt} onChange={e => setExpiresAt(e.target.value)} /></div>
        <Button type="submit" disabled={busy || !name.trim() || scopes.length === 0 || selectedStores.length === 0}><KeyRound className="size-4" /> {busy ? "Working…" : "Generate API key"}</Button>
      </form></CardContent></Card>
      <Card><CardHeader><CardTitle>Existing API keys</CardTitle></CardHeader><CardContent>
        {loading ? <p className="py-8 text-center text-sm text-slate-500">Loading…</p> : items.length === 0 ? <div className="py-8 text-center text-sm text-slate-500">No API keys have been created.</div> :
          <div className="space-y-3">{items.map(item => <div key={item.id} className="rounded-xl border border-border p-4">
            <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="font-semibold text-slate-900">{item.name}</p><p className="mt-1 font-mono text-xs text-slate-500">{item.key_prefix}••••••••</p><p className="mt-2 text-xs text-slate-500">Stores: {item.store_ids.length} · Scopes: {item.scopes.join(", ")}</p><p className="mt-1 text-xs text-slate-500">Created {new Date(item.created_at).toLocaleString()} · Last used {item.last_used_at ? new Date(item.last_used_at).toLocaleString() : "Never"}</p>{item.expires_at ? <p className="mt-1 text-xs text-slate-500">Expires {new Date(item.expires_at).toLocaleString()}</p> : null}</div>
              <span className={"rounded-full px-2.5 py-1 text-[11px] font-semibold " + (item.revoked_at ? "bg-slate-100 text-slate-500" : "bg-emerald-50 text-emerald-700")}>{item.revoked_at ? "Revoked" : "Active"}</span></div>
            {!item.revoked_at ? <div className="mt-3 flex gap-2"><Button size="sm" variant="secondary" disabled={busy} onClick={() => void action(item.id, "rotate")}><RefreshCw className="size-3.5" /> Rotate</Button><Button size="sm" variant="danger" disabled={busy} onClick={() => void action(item.id, "revoke")}><Ban className="size-3.5" /> Revoke</Button></div> : null}
          </div>)}</div>}
      </CardContent></Card>
    </div>
  </>;
}
