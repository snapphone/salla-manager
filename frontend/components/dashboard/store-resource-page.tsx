"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Search, RefreshCw, Package, Warehouse, ShoppingBag, Users } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";
import { formatCurrency, formatDate } from "@/lib/utils";

type ResourceKey = "products" | "inventory" | "orders" | "customers";
type Row = Record<string, unknown>;
type Column = { key: string; label: string };
type InventoryMovementRecord = { id: string; variant_id: string; quantity_delta: number; reason: string; note: string | null; created_at: string };
type SyncJobRecord = {
  id: string;
  job_type: string;
  status: string;
  attempts: number;
  records_processed: number;
  error_message: string | null;
  created_at: string | null;
};

const configs: Record<ResourceKey, {
  title: string;
  description: string;
  endpoint: string;
  icon: typeof Package;
  columns: Column[];
  searchable: boolean;
  searchParam: string;
}> = {
  products: {
    title: "Products",
    description: "Product catalog and Salla variants synchronized from the selected store.",
    endpoint: "products",
    icon: Package,
    searchable: true,
    searchParam: "search",
    columns: [
      { key: "name", label: "product" },
      { key: "salla_product_id", label: "sallaId" },
      { key: "product_type", label: "type" },
      { key: "status", label: "status" },
      { key: "variants", label: "variants" },
    ],
  },
  inventory: {
    title: "Inventory",
    description: "Current stock, reserved quantities, and available stock for the selected store.",
    endpoint: "inventory",
    icon: Warehouse,
    searchable: true,
    searchParam: "search",
    columns: [
      { key: "product_name", label: "product" },
      { key: "sku", label: "sku" },
      { key: "quantity", label: "onHand" },
      { key: "reserved_quantity", label: "reserved" },
      { key: "available_quantity", label: "available" },
      { key: "is_unlimited", label: "stockType" },
    ],
  },
  orders: {
    title: "Orders",
    description: "Orders imported from Salla, including status, total, and order date.",
    endpoint: "orders",
    icon: ShoppingBag,
    searchable: true,
    searchParam: "status",
    columns: [
      { key: "salla_order_id", label: "orderId" },
      { key: "status", label: "status" },
      { key: "total_amount", label: "total" },
      { key: "currency_code", label: "currency" },
      { key: "placed_at", label: "placedAt" },
    ],
  },
  customers: {
    title: "Customers",
    description: "Customer records synchronized from the selected Salla store.",
    endpoint: "customers",
    icon: Users,
    searchable: true,
    searchParam: "search",
    columns: [
      { key: "name", label: "customer" },
      { key: "email", label: "email" },
      { key: "mobile", label: "mobile" },
      { key: "salla_customer_id", label: "sallaId" },
    ],
  },
};

function renderCell(row: Row, key: string, currency: string, locale: string, translate: (key: string) => string) {
  const value = row[key];
  if (key === "variants") {
    const variants = Array.isArray(value) ? value : [];
    const sku = variants.find((item) => item && typeof item === "object" && "sku" in item) as { sku?: string } | undefined;
    return <span className="text-slate-600">{variants.length} <span className="text-xs text-slate-400">{sku?.sku ? "· " + sku.sku : ""}</span></span>;
  }
  if (key === "is_unlimited") {
    return value ? <Badge variant="success">{translate("unlimited")}</Badge> : <Badge variant="muted">{translate("tracked")}</Badge>;
  }
  if (key === "status") {
    const normalized = String(value ?? "").toLowerCase().replaceAll(" ", "_");
    const knownStatuses = ["active", "inactive", "pending", "processing", "completed", "failed", "cancelled", "canceled", "delivered", "refunded", "draft", "published", "hidden", "expired", "scheduled", "running", "queued"];
    const label = knownStatuses.includes(normalized) ? translate(normalized) : String(value ?? "—");
    return <Badge variant={normalized.includes("cancel") ? "danger" : "muted"}>{label}</Badge>;
  }
  if (key === "total_amount") {
    return <span className="font-semibold text-slate-800">{formatCurrency(String(value ?? ""), currency, locale)}</span>;
  }
  if (key === "placed_at" || key === "updated_at") {
    return <span className="text-slate-500">{formatDate(typeof value === "string" ? value : null, locale)}</span>;
  }
  if (key === "available_quantity" && value === null && row.is_unlimited) {
    return <Badge variant="success">{translate("unlimited")}</Badge>;
  }
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? translate("yes") : translate("no");
  return <span className="text-slate-600">{String(value)}</span>;
}

export function StoreResourcePage({ resource }: { resource: ResourceKey }) {
  const locale = useLocale();
  const dateLocale = locale === "ar" ? "ar-SA" : "en-US";
  const t = useTranslations("UI.ResourcePage");
  const common = useTranslations("UI.Common");
  const config = configs[resource];
  const description = resource === "products" ? t("productsDescription") : resource === "inventory" ? t("inventoryDescription") : resource === "orders" ? t("ordersDescription") : t("customersDescription");
  const { stores, isLoading: storesLoading } = useStores();
  const { apiFetch } = useAuth();
  const [storeId, setStoreId] = useState("");
  const [rows, setRows] = useState<Row[]>([]);
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [offset, setOffset] = useState(0);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState("");
  const [syncJobs, setSyncJobs] = useState<SyncJobRecord[]>([]);
  const [jobsLoading, setJobsLoading] = useState(false);
  const [adjustmentVariant, setAdjustmentVariant] = useState<Row | null>(null);
  const [quantityDelta, setQuantityDelta] = useState("1");
  const [adjustmentReason, setAdjustmentReason] = useState("manual_correction");
  const [adjustmentNote, setAdjustmentNote] = useState("");
  const [adjusting, setAdjusting] = useState(false);
  const [movements, setMovements] = useState<InventoryMovementRecord[]>([]);
  const [movementsLoading, setMovementsLoading] = useState(false);

  useEffect(() => {
    if (storeId || !stores.length) return;
    const requestedStoreId = new URLSearchParams(window.location.search).get("store_id");
    const requestedStore = requestedStoreId
      ? stores.find((store) => store.id === requestedStoreId)
      : undefined;
    setStoreId(requestedStore?.id || stores[0].id);
  }, [stores, storeId]);

  const selectedStore = useMemo(() => stores.find((store) => store.id === storeId), [stores, storeId]);

  const loadSyncJobs = useCallback(async () => {
    if (!storeId) {
      setSyncJobs([]);
      return;
    }
    setJobsLoading(true);
    try {
      const response = await apiFetch("/stores/" + storeId + "/sync-jobs?limit=5", { cache: "no-store" });
      if (!response.ok) throw new Error(t("unableSync"));
      const payload = (await response.json()) as { items?: SyncJobRecord[] };
      setSyncJobs(Array.isArray(payload.items) ? payload.items : []);
    } catch {
      setSyncJobs([]);
    } finally {
      setJobsLoading(false);
    }
  }, [apiFetch, storeId, t]);

  useEffect(() => { void loadSyncJobs(); }, [loadSyncJobs]);

  useEffect(() => {
    if (!storeId) {
      setRows([]);
      return;
    }
    let active = true;
    setLoading(true);
    setError("");
    const params = new URLSearchParams({ limit: "50", offset: String(offset) });
    if (config.searchable && appliedSearch) params.set(config.searchParam, appliedSearch);
    void apiFetch("/stores/" + storeId + "/" + config.endpoint + "?" + params.toString(), { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error(t("unableLoadRecords") + " (" + response.status + ")");
        const payload = (await response.json()) as { items?: Row[] };
        if (active) setRows(Array.isArray(payload.items) ? payload.items : []);
      })
      .catch((cause: unknown) => {
        if (active) {
          setRows([]);
          setError(cause instanceof Error ? cause.message : t("unableLoadRecords"));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [apiFetch, appliedSearch, config.endpoint, config.searchParam, config.searchable, config.title, offset, reloadKey, storeId, t]);

  useEffect(() => {
    if (resource !== "inventory" || !storeId) { setMovements([]); return; }
    let active = true;
    setMovementsLoading(true);
    void apiFetch("/stores/" + storeId + "/inventory/movements?limit=10", { cache: "no-store" })
      .then(async (response) => { if (!response.ok) throw new Error(t("unableLoadRecords")); const payload = (await response.json()) as { items?: InventoryMovementRecord[] }; if (active) setMovements(Array.isArray(payload.items) ? payload.items : []); })
      .catch(() => { if (active) setMovements([]); })
      .finally(() => { if (active) setMovementsLoading(false); });
    return () => { active = false; };
  }, [apiFetch, reloadKey, resource, storeId, t]);

  async function submitAdjustment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!storeId || !adjustmentVariant) return;
    const delta = Number(quantityDelta);
    if (!Number.isSafeInteger(delta) || delta === 0) { setSyncMessage(t("enterWholeNumber")); return; }
    setAdjusting(true); setSyncMessage("");
    try {
      const response = await apiFetch("/stores/" + storeId + "/inventory/" + String(adjustmentVariant.variant_id) + "/adjustments", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ quantity_delta: delta, reason: adjustmentReason, note: adjustmentNote.trim() || null }) });
      const payload = (await response.json()) as { detail?: string };
      if (!response.ok) throw new Error(payload.detail || t("syncFailed") + " (" + response.status + ")");
      setAdjustmentVariant(null); setQuantityDelta("1"); setAdjustmentNote(""); setSyncMessage(t("syncSaved")); setReloadKey((value) => value + 1);
    } catch (cause) { setSyncMessage(cause instanceof Error ? cause.message : t("syncFailed")); }
    finally { setAdjusting(false); }
  }

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAppliedSearch(search.trim());
    setOffset(0);
  }

  async function queueSync() {
    if (!storeId) return;
    setSyncing(true);
    setSyncMessage("");
    try {
      const response = await apiFetch("/stores/" + storeId + "/sync-jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job_type: resource }),
      });
      const payload = (await response.json()) as { job?: { id?: string }; duplicate?: boolean; detail?: string };
      if (!response.ok) throw new Error(payload.detail || t("unableSync") + " (" + response.status + ")");
      setSyncMessage(payload.duplicate ? t("duplicateSync") : t("syncQueued"));
      await loadSyncJobs();
    } catch (cause) {
      setSyncMessage(cause instanceof Error ? cause.message : t("unableSync"));
    } finally {
      setSyncing(false);
    }
  }

  const Icon = config.icon;

  return (
    <>
      <PageHeading eyebrow={t("storeOperations")} title={t(resource)} description={description} />
      <Card className="mb-5">
        <CardContent className="flex flex-col gap-3 pt-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="w-full sm:max-w-sm">
            <label htmlFor="store-select" className="mb-2 block text-xs font-semibold text-slate-600">{t("selectedStore")}</label>
            <Select id="store-select" className="w-full" value={storeId} onChange={(event) => { setStoreId(event.target.value); setOffset(0); }} disabled={storesLoading || stores.length === 0}>
              {stores.length === 0 ? <option value="">{t("noStoresAvailable")}</option> : null}
              {stores.map((store) => <option key={store.id} value={store.id}>{store.name}</option>)}
            </Select>
          </div>
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-end">
            {config.searchable ? (
              <form onSubmit={submitSearch} className="flex w-full gap-2 sm:w-[320px]">
                <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder={resource === "orders" ? t("searchOrders") : t("searchResource", { resource: t(resource).toLowerCase() })} />
                <Button type="submit" variant="secondary"><Search className="size-4" /> {t("search")}</Button>
              </form>
            ) : null}
            <Button variant="secondary" onClick={() => setReloadKey((value) => value + 1)} disabled={loading}>
              <RefreshCw className="size-4" /> {t("refresh")}
            </Button>
            <Button variant="ghost" onClick={() => void loadSyncJobs()} disabled={jobsLoading}>
              {t("jobs")}
            </Button>
            <Button onClick={() => void queueSync()} disabled={!storeId || syncing || selectedStore?.connected === false}>
              <RefreshCw className={"size-4 " + (syncing ? "animate-spin" : "")} />
              {syncing ? t("queueing") : t("syncNow")}
            </Button>
          </div>
        </CardContent>
      </Card>

      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {syncMessage ? <div role="status" className="mb-5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800">{syncMessage}</div> : null}
      <Dialog open={resource === "inventory" && Boolean(adjustmentVariant)} onClose={() => { if (!adjusting) setAdjustmentVariant(null); }} title={adjustmentVariant ? t("adjustmentTitle", { product: String(adjustmentVariant.product_name || t("variant")) }) : t("adjustStock")}>
        {adjustmentVariant ? <form onSubmit={submitAdjustment} className="grid gap-3 sm:grid-cols-2">
          {syncMessage ? <p role="alert" className="text-sm text-rose-700 sm:col-span-2">{syncMessage}</p> : null}
          <p className="text-xs text-slate-500 sm:col-span-2">{t("skuLabel", { sku: String(adjustmentVariant.sku || "—") })}</p>
          <Input aria-label={t("quantityChange")} type="number" step="1" value={quantityDelta} onChange={(event) => setQuantityDelta(event.target.value)} required />
          <Input aria-label={t("reason")} value={adjustmentReason} onChange={(event) => setAdjustmentReason(event.target.value)} minLength={3} maxLength={100} required />
          <Input className="sm:col-span-2" aria-label={t("adjustmentNote")} placeholder={t("optionalNote")} value={adjustmentNote} onChange={(event) => setAdjustmentNote(event.target.value)} maxLength={2000} />
          <div className="flex gap-2 sm:col-span-2"><Button type="submit" disabled={adjusting}>{adjusting ? t("saving") : t("saveAdjustment")}</Button><Button type="button" variant="secondary" onClick={() => setAdjustmentVariant(null)} disabled={adjusting}>{t("cancel")}</Button></div>
        </form> : null}
      </Dialog>
      {syncJobs.length ? (
        <Card className="mb-5">
          <CardContent className="pt-5">
            <div className="mb-3 flex items-center justify-between">
              <p className="text-sm font-semibold text-slate-800">{t("recentSyncJobs")}</p>
              <span className="text-[11px] text-slate-400">{jobsLoading ? t("refreshing") : t("latestFive")}</span>
            </div>
            <div className="space-y-2">
              {syncJobs.map((job) => (
                <div key={job.id} className="flex flex-col gap-2 rounded-lg bg-slate-50 px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between">
                  <div><p className="text-xs font-semibold text-slate-700">{["products", "inventory", "orders", "customers"].includes(job.job_type) ? t(job.job_type as never) : job.job_type} {t("syncSuffix")}</p><p className="mt-1 font-mono text-[10px] text-slate-400">{job.id.slice(0, 8)} · {job.records_processed} {t("records")} · {t("attempt")} {job.attempts}</p>{job.error_message ? <p className="mt-1 text-[11px] text-rose-600">{job.error_message}</p> : null}</div>
                  <Badge variant={job.status === "completed" ? "success" : job.status === "failed" ? "danger" : job.status === "queued" ? "warning" : "default"}>{job.status === "completed" ? t("completed") : job.status === "failed" ? t("failed") : job.status === "queued" ? t("queued") : job.status === "running" ? t("running") : job.status}</Badge>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      ) : null}
      <Card>
        <CardContent className="pt-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="text-sm font-semibold text-slate-800">{selectedStore?.name || t("storeRecords")}</p>
              <p className="mt-1 text-xs text-slate-400">{loading ? t("loadingRecords") : rows.length + " " + t("pageRecords")}</p>
            </div>
            <Badge variant="muted">{selectedStore?.currency_code || "—"}</Badge>
          </div>
          {storesLoading || loading ? <div className="py-14 text-center text-sm text-slate-400">{t("loadingRecords")}</div> :
            error ? <EmptyState icon={Icon} title={t("unableLoadRecords")} description={error} /> :
            !storeId ? <EmptyState icon={Icon} title={t("noStoreSelected")} description={t("assignStoreDescription")} /> :
            rows.length === 0 ? <EmptyState icon={Icon} title={appliedSearch ? t("noMatchingRecords") : offset > 0 ? t("noMoreRecords") : t("noSyncedRecords")} description={appliedSearch ? t("tryDifferentSearch") : offset > 0 ? t("noMorePageRecords") : t("noSyncedRecords")} /> :
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead><tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                  {config.columns.map((column) => <th key={column.key} className="pb-3 pr-5">{t(column.label as never)}</th>)}
                  {resource === "inventory" ? <th className="pb-3 pr-5">{common("actions")}</th> : null}
                </tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((row, index) => <tr key={String(row.id || row.variant_id || index)} className="hover:bg-slate-50/70">
                    {config.columns.map((column) => <td key={column.key} className="py-3.5 pr-5">{renderCell(row, column.key, selectedStore?.currency_code || "SAR", dateLocale, (key) => t(key as never))}</td>)}
                    {resource === "inventory" ? <td className="py-3.5 pr-5"><Button size="sm" variant="secondary" disabled={Boolean(row.is_unlimited)} onClick={() => { setAdjustmentVariant(row); setQuantityDelta("1"); }}>{t("adjustStock")}</Button></td> : null}
                    {resource === "products" ? <td className="py-3.5 pr-5"><a href={"/products/" + encodeURIComponent(String(row.id)) + "?store_id=" + encodeURIComponent(storeId)} className="inline-flex h-8 items-center rounded-lg border border-border bg-white px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50">{t("viewDetails")}</a></td> : null}
                  </tr>)}
                </tbody>
              </table>
            </div>
          }
          {!storesLoading && storeId && (rows.length > 0 || offset > 0) ? (
            <div className="mt-4 flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs text-slate-400">{rows.length ? t("showingRecords", { from: offset + 1, to: offset + rows.length }) : t("noMorePageRecords")}</p>
              <div className="flex gap-2">
                <Button variant="secondary" size="sm" onClick={() => setOffset((value) => Math.max(0, value - 50))} disabled={offset === 0 || loading}>{t("previousPage")}</Button>
                <Button variant="secondary" size="sm" onClick={() => setOffset((value) => value + 50)} disabled={rows.length < 50 || loading}>{t("nextPage")}</Button>
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>
      {resource === "inventory" ? <Card className="mt-5"><CardContent className="pt-5"><div className="mb-3 flex items-center justify-between"><div><p className="text-sm font-semibold text-slate-800">{t("recentMovements")}</p><p className="text-xs text-slate-400">{t("latestAuditedAdjustments")}</p></div><Badge variant="muted">{movementsLoading ? common("loading") : movements.length + " " + t("records")}</Badge></div>
        {movements.length ? <div className="overflow-x-auto"><table className="w-full min-w-[600px] text-left text-sm"><thead><tr className="border-b border-border text-[11px] uppercase text-slate-400"><th className="pb-2">{t("date")}</th><th className="pb-2">{t("variant")}</th><th className="pb-2">{t("change")}</th><th className="pb-2">{t("reason")}</th><th className="pb-2">{t("note")}</th></tr></thead><tbody className="divide-y divide-slate-100">{movements.map((movement) => <tr key={movement.id}><td className="py-3 pr-3 text-slate-500">{formatDate(movement.created_at, dateLocale)}</td><td className="py-3 pr-3 font-mono text-xs">{movement.variant_id.slice(0, 8)}</td><td className={"py-3 pr-3 font-semibold " + (movement.quantity_delta > 0 ? "text-emerald-700" : "text-rose-700")}>{movement.quantity_delta > 0 ? "+" : ""}{movement.quantity_delta}</td><td className="py-3 pr-3">{movement.reason}</td><td className="py-3 text-slate-500">{movement.note || "—"}</td></tr>)}</tbody></table></div> : <p className="py-6 text-center text-sm text-slate-400">{movementsLoading ? t("loadingMovements") : t("noMovements")}</p>}
      </CardContent></Card> : null}
    </>
  );
}
