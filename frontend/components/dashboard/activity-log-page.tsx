"use client";

import { useCallback, useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Activity, RefreshCw } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";
import { formatDate } from "@/lib/utils";

type AuditRecord = {
  id: string;
  actor_user_id: string | null;
  store_id: string | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  details: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
};

export function ActivityLogPage() {
  const locale = useLocale();
  const dateLocale = locale === "ar" ? "ar-SA" : "en-US";
  const t = useTranslations("UI.ActivityPage");
  const common = useTranslations("UI.Common");
  const { apiFetch } = useAuth();
  const { stores, isLoading: storesLoading } = useStores();
  const [storeId, setStoreId] = useState("");
  const [action, setAction] = useState("");
  const [appliedAction, setAppliedAction] = useState("");
  const [rows, setRows] = useState<AuditRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!storeId && stores.length) setStoreId(stores[0].id);
  }, [stores, storeId]);

  const load = useCallback(async () => {
    if (!storeId) return;
    setLoading(true);
    setError("");
    try {
      const query = "?store_id=" + encodeURIComponent(storeId) + "&limit=100" +
        (appliedAction ? "&action=" + encodeURIComponent(appliedAction) : "");
      const response = await apiFetch("/audit-logs" + query, { cache: "no-store" });
      if (!response.ok) {
        let message = "Unable to load activity logs (" + response.status + ")";
        try { const payload = (await response.json()) as { detail?: string }; message = payload.detail || message; } catch {}
        throw new Error(message);
      }
      const payload = (await response.json()) as { items?: AuditRecord[] };
      setRows(Array.isArray(payload.items) ? payload.items : []);
    } catch (cause) {
      setRows([]);
      setError(cause instanceof Error ? cause.message : t("recordsUnavailable"));
    } finally {
      setLoading(false);
    }
  }, [apiFetch, appliedAction, storeId, t]);

  useEffect(() => { void load(); }, [load]);

  return (
    <>
      <PageHeading eyebrow={t("eyebrow")} title={t("title")} description={t("description")} action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw className="size-4" /> {t("refresh")}</Button>} />
      <Card className="mb-5"><CardContent className="flex flex-col gap-3 pt-5 sm:flex-row sm:items-end">
        <div className="w-full sm:max-w-sm"><label htmlFor="activity-store" className="mb-2 block text-xs font-semibold text-slate-600">{t("store")}</label>
          <Select id="activity-store" className="w-full" value={storeId} onChange={(event) => setStoreId(event.target.value)} disabled={storesLoading || !stores.length}>
            {stores.map((store) => <option key={store.id} value={store.id}>{store.name}</option>)}
          </Select>
        </div>
        <form className="flex w-full gap-2 sm:max-w-md" onSubmit={(event) => { event.preventDefault(); setAppliedAction(action.trim()); }}>
          <Input value={action} onChange={(event) => setAction(event.target.value)} placeholder={t("filterPlaceholder")} />
          <Button type="submit" variant="secondary">{t("filter")}</Button>
        </form>
      </CardContent></Card>
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      <Card><CardContent className="pt-5">
        {error ? <div className="py-10 text-center text-sm text-slate-500">{t("recordsUnavailable")}</div> : loading || storesLoading ? <div className="py-12 text-center text-sm text-slate-400">{t("loading")}</div> :
          rows.length === 0 ? <EmptyState icon={Activity} title={t("noRecords")} description={t("noRecordsDescription")} /> :
          <div className="space-y-0 divide-y divide-slate-100">
            {rows.map((row) => <div key={row.id} className="flex flex-col gap-2 py-4 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0">
                <p className="text-sm font-semibold text-slate-800">{row.action}</p>
                <p className="mt-1 text-xs text-slate-500">{row.resource_type || t("resource")} · {row.resource_id || "—"}</p>
                <p className="mt-1 break-all font-mono text-[10px] text-slate-400">{t("actor")}: {row.actor_user_id || t("system")}</p>
                {Object.keys(row.details || {}).length ? <pre className="mt-2 max-w-3xl overflow-x-auto rounded-lg bg-slate-50 p-2 text-[10px] text-slate-500">{JSON.stringify(row.details, null, 2)}</pre> : null}
              </div>
              <p className="shrink-0 text-xs text-slate-400">{formatDate(row.created_at, dateLocale)}</p>
            </div>)}
          </div>
        }
      </CardContent></Card>
    </>
  );
}
