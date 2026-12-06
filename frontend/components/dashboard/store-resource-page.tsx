"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Search, RefreshCw, Package, Warehouse, ShoppingBag, Users } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";
import { formatCurrency, formatDate } from "@/lib/utils";

type ResourceKey = "products" | "inventory" | "orders" | "customers";
type Row = Record<string, unknown>;
type Column = { key: string; label: string };
type InventoryMovementRecord = { id: string; variant_id: string; quantity_delta: number; reason: string; note: string | null; created_at: string };
type ProductDetail = { id: string; salla_product_id: string; name: string; description: string | null; product_type: string | null; status: string | null; is_active: boolean; variants: Array<{ id: string; salla_variant_id: string | null; sku: string | null; barcode: string | null; name: string | null; price: string | null; options: Record<string, unknown>; inventory: { quantity: number; reserved_quantity: number; available_quantity: number | null; is_unlimited: boolean; updated_at: string | null } | null }> };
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
      { key: "name", label: "Product" },
      { key: "salla_product_id", label: "Salla ID" },
      { key: "product_type", label: "Type" },
      { key: "status", label: "Status" },
      { key: "variants", label: "Variants" },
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
      { key: "product_name", label: "Product" },
      { key: "sku", label: "SKU" },
      { key: "quantity", label: "On hand" },
      { key: "reserved_quantity", label: "Reserved" },
      { key: "available_quantity", label: "Available" },
      { key: "is_unlimited", label: "Stock type" },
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
      { key: "salla_order_id", label: "Order ID" },
      { key: "status", label: "Status" },
      { key: "total_amount", label: "Total" },
      { key: "currency_code", label: "Currency" },
      { key: "placed_at", label: "Placed at" },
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
      { key: "name", label: "Customer" },
      { key: "email", label: "Email" },
      { key: "mobile", label: "Mobile" },
      { key: "salla_customer_id", label: "Salla ID" },
    ],
  },
};

function renderCell(row: Row, key: string, currency: string) {
  const value = row[key];
  if (key === "variants") {
    const variants = Array.isArray(value) ? value : [];
    const sku = variants.find((item) => item && typeof item === "object" && "sku" in item) as { sku?: string } | undefined;
    return <span className="text-slate-600">{variants.length} <span className="text-xs text-slate-400">{sku?.sku ? "· " + sku.sku : ""}</span></span>;
  }
  if (key === "is_unlimited") {
    return value ? <Badge variant="success">Unlimited</Badge> : <Badge variant="muted">Tracked</Badge>;
  }
  if (key === "status") {
    return <Badge variant={String(value).toLowerCase().includes("cancel") ? "danger" : "muted"}>{String(value ?? "—")}</Badge>;
  }
  if (key === "total_amount") {
    return <span className="font-semibold text-slate-800">{formatCurrency(String(value ?? ""), currency)}</span>;
  }
  if (key === "placed_at" || key === "updated_at") {
    return <span className="text-slate-500">{formatDate(typeof value === "string" ? value : null)}</span>;
  }
  if (key === "available_quantity" && value === null && row.is_unlimited) {
    return <Badge variant="success">Unlimited</Badge>;
  }
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return <span className="text-slate-600">{String(value)}</span>;
}

export function StoreResourcePage({ resource }: { resource: ResourceKey }) {
  const config = configs[resource];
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
  const [selectedProduct, setSelectedProduct] = useState<ProductDetail | null>(null);
  const [productDetailLoading, setProductDetailLoading] = useState(false);
  const [productDetailError, setProductDetailError] = useState("");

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
      if (!response.ok) throw new Error("Unable to load sync jobs");
      const payload = (await response.json()) as { items?: SyncJobRecord[] };
      setSyncJobs(Array.isArray(payload.items) ? payload.items : []);
    } catch {
      setSyncJobs([]);
    } finally {
      setJobsLoading(false);
    }
  }, [apiFetch, storeId]);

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
        if (!response.ok) throw new Error("Unable to load " + config.title.toLowerCase() + " (" + response.status + ")");
        const payload = (await response.json()) as { items?: Row[] };
        if (active) setRows(Array.isArray(payload.items) ? payload.items : []);
      })
      .catch((cause: unknown) => {
        if (active) {
          setRows([]);
          setError(cause instanceof Error ? cause.message : "Unable to load data");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [apiFetch, appliedSearch, config.endpoint, config.searchParam, config.searchable, config.title, offset, reloadKey, storeId]);

  useEffect(() => {
    if (resource !== "inventory" || !storeId) { setMovements([]); return; }
    let active = true;
    setMovementsLoading(true);
    void apiFetch("/stores/" + storeId + "/inventory/movements?limit=10", { cache: "no-store" })
      .then(async (response) => { if (!response.ok) throw new Error("Unable to load movements"); const payload = (await response.json()) as { items?: InventoryMovementRecord[] }; if (active) setMovements(Array.isArray(payload.items) ? payload.items : []); })
      .catch(() => { if (active) setMovements([]); })
      .finally(() => { if (active) setMovementsLoading(false); });
    return () => { active = false; };
  }, [apiFetch, reloadKey, resource, storeId]);

  async function submitAdjustment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!storeId || !adjustmentVariant) return;
    const delta = Number(quantityDelta);
    if (!Number.isSafeInteger(delta) || delta === 0) { setSyncMessage("Enter a non-zero whole-number quantity change."); return; }
    setAdjusting(true); setSyncMessage("");
    try {
      const response = await apiFetch("/stores/" + storeId + "/inventory/" + String(adjustmentVariant.variant_id) + "/adjustments", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ quantity_delta: delta, reason: adjustmentReason, note: adjustmentNote.trim() || null }) });
      const payload = (await response.json()) as { detail?: string };
      if (!response.ok) throw new Error(payload.detail || "Inventory adjustment failed (" + response.status + ")");
      setAdjustmentVariant(null); setQuantityDelta("1"); setAdjustmentNote(""); setSyncMessage("Stock adjustment saved and audit logged."); setReloadKey((value) => value + 1);
    } catch (cause) { setSyncMessage(cause instanceof Error ? cause.message : "Inventory adjustment failed"); }
    finally { setAdjusting(false); }
  }

  async function viewProduct(productId: string) {
    if (!storeId) return;
    setSelectedProduct(null);
    setProductDetailError("");
    setProductDetailLoading(true);
    try {
      const response = await apiFetch("/stores/" + storeId + "/products/" + productId, { cache: "no-store" });
      if (!response.ok) throw new Error("Unable to load product details (" + response.status + ")");
      setSelectedProduct((await response.json()) as ProductDetail);
    } catch (cause) {
      setProductDetailError(cause instanceof Error ? cause.message : "Unable to load product details");
    } finally {
      setProductDetailLoading(false);
    }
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
      if (!response.ok) throw new Error(payload.detail || "Unable to queue synchronization (" + response.status + ")");
      setSyncMessage(payload.duplicate ? "A matching sync job is already queued or running." : "Sync job queued. The background worker will process it.");
      await loadSyncJobs();
    } catch (cause) {
      setSyncMessage(cause instanceof Error ? cause.message : "Unable to queue synchronization");
    } finally {
      setSyncing(false);
    }
  }

  const Icon = config.icon;

  return (
    <>
      <PageHeading eyebrow="Store operations" title={config.title} description={config.description} />
      <Card className="mb-5">
        <CardContent className="flex flex-col gap-3 pt-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="w-full sm:max-w-sm">
            <label htmlFor="store-select" className="mb-2 block text-xs font-semibold text-slate-600">Selected store</label>
            <Select id="store-select" className="w-full" value={storeId} onChange={(event) => { setStoreId(event.target.value); setOffset(0); }} disabled={storesLoading || stores.length === 0}>
              {stores.length === 0 ? <option value="">No stores available</option> : null}
              {stores.map((store) => <option key={store.id} value={store.id}>{store.name}</option>)}
            </Select>
          </div>
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-end">
            {config.searchable ? (
              <form onSubmit={submitSearch} className="flex w-full gap-2 sm:w-[320px]">
                <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder={resource === "orders" ? "Filter by order status…" : "Search " + config.title.toLowerCase() + "…"} />
                <Button type="submit" variant="secondary"><Search className="size-4" /> Search</Button>
              </form>
            ) : null}
            <Button variant="secondary" onClick={() => setReloadKey((value) => value + 1)} disabled={loading}>
              <RefreshCw className="size-4" /> Refresh
            </Button>
            <Button variant="ghost" onClick={() => void loadSyncJobs()} disabled={jobsLoading}>
              Jobs
            </Button>
            <Button onClick={() => void queueSync()} disabled={!storeId || syncing || selectedStore?.connected === false}>
              <RefreshCw className={"size-4 " + (syncing ? "animate-spin" : "")} />
              {syncing ? "Queueing…" : "Sync now"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {syncMessage ? <div role="status" className="mb-5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800">{syncMessage}</div> : null}
      {resource === "inventory" && adjustmentVariant ? <Card className="mb-5"><CardContent className="pt-5"><form onSubmit={submitAdjustment} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="sm:col-span-2"><p className="text-sm font-semibold">Adjust stock · {String(adjustmentVariant.product_name || "Variant")}</p><p className="text-xs text-slate-500">SKU: {String(adjustmentVariant.sku || "—")} · Positive adds, negative removes.</p></div>
        <Input aria-label="Quantity change" type="number" step="1" value={quantityDelta} onChange={(event) => setQuantityDelta(event.target.value)} required />
        <Input aria-label="Reason" value={adjustmentReason} onChange={(event) => setAdjustmentReason(event.target.value)} minLength={3} maxLength={100} required />
        <Input aria-label="Adjustment note" placeholder="Optional note" value={adjustmentNote} onChange={(event) => setAdjustmentNote(event.target.value)} maxLength={2000} />
        <div className="flex gap-2"><Button type="submit" disabled={adjusting}>{adjusting ? "Saving…" : "Save adjustment"}</Button><Button type="button" variant="secondary" onClick={() => setAdjustmentVariant(null)} disabled={adjusting}>Cancel</Button></div>
      </form></CardContent></Card> : null}
      {syncJobs.length ? (
        <Card className="mb-5">
          <CardContent className="pt-5">
            <div className="mb-3 flex items-center justify-between">
              <p className="text-sm font-semibold text-slate-800">Recent synchronization jobs</p>
              <span className="text-[11px] text-slate-400">{jobsLoading ? "Refreshing…" : "Latest 5"}</span>
            </div>
            <div className="space-y-2">
              {syncJobs.map((job) => (
                <div key={job.id} className="flex flex-col gap-2 rounded-lg bg-slate-50 px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between">
                  <div><p className="text-xs font-semibold text-slate-700">{job.job_type} sync</p><p className="mt-1 font-mono text-[10px] text-slate-400">{job.id.slice(0, 8)} · {job.records_processed} records · attempt {job.attempts}</p>{job.error_message ? <p className="mt-1 text-[11px] text-rose-600">{job.error_message}</p> : null}</div>
                  <Badge variant={job.status === "completed" ? "success" : job.status === "failed" ? "danger" : job.status === "queued" ? "warning" : "default"}>{job.status}</Badge>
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
              <p className="text-sm font-semibold text-slate-800">{selectedStore?.name || "Store records"}</p>
              <p className="mt-1 text-xs text-slate-400">{loading ? "Loading records…" : rows.length + " records on this page"}</p>
            </div>
            <Badge variant="muted">{selectedStore?.currency_code || "—"}</Badge>
          </div>
          {storesLoading || loading ? <div className="py-14 text-center text-sm text-slate-400">Loading {config.title.toLowerCase()}…</div> :
            error ? <EmptyState icon={Icon} title="Unable to load records" description={error} /> :
            !storeId ? <EmptyState icon={Icon} title="No store selected" description="Assign a Salla store to your account to view its records." /> :
            rows.length === 0 ? <EmptyState icon={Icon} title={appliedSearch ? "No matching records" : offset > 0 ? "No more records" : "No synchronized records yet"} description={appliedSearch ? "Try a different search term." : offset > 0 ? "Return to the previous page to view the last available records." : "Run a store synchronization after connecting Salla. Only records returned by Salla will be displayed."} /> :
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead><tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                  {config.columns.map((column) => <th key={column.key} className="pb-3 pr-5">{column.label}</th>)}
                  {resource === "inventory" || resource === "products" ? <th className="pb-3 pr-5">Actions</th> : null}
                </tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((row, index) => <tr key={String(row.id || row.variant_id || index)} className="hover:bg-slate-50/70">
                    {config.columns.map((column) => <td key={column.key} className="py-3.5 pr-5">{renderCell(row, column.key, selectedStore?.currency_code || "SAR")}</td>)}
                    {resource === "inventory" ? <td className="py-3.5 pr-5"><Button size="sm" variant="secondary" disabled={Boolean(row.is_unlimited)} onClick={() => { setAdjustmentVariant(row); setQuantityDelta("1"); }}>Adjust stock</Button></td> : null}
                    {resource === "products" ? <td className="py-3.5 pr-5"><Button size="sm" variant="secondary" onClick={() => void viewProduct(String(row.id))}>View details</Button></td> : null}
                  </tr>)}
                </tbody>
              </table>
            </div>
          }
          {!storesLoading && storeId && (rows.length > 0 || offset > 0) ? (
            <div className="mt-4 flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs text-slate-400">{rows.length ? "Showing " + (offset + 1) + "–" + (offset + rows.length) + " records" : "No more records on this page"}</p>
              <div className="flex gap-2">
                <Button variant="secondary" size="sm" onClick={() => setOffset((value) => Math.max(0, value - 50))} disabled={offset === 0 || loading}>Previous</Button>
                <Button variant="secondary" size="sm" onClick={() => setOffset((value) => value + 50)} disabled={rows.length < 50 || loading}>Next</Button>
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>
      {resource === "products" && (productDetailLoading || productDetailError || selectedProduct) ? <Card className="mt-5"><CardContent className="pt-5">
        <div className="mb-4 flex items-start justify-between gap-3"><div><p className="text-sm font-semibold text-slate-800">Product details</p><p className="mt-1 text-xs text-slate-400">{productDetailLoading ? "Loading selected product…" : selectedProduct?.name || "Could not load product"}</p></div><Button size="sm" variant="ghost" onClick={() => { setSelectedProduct(null); setProductDetailError(""); }} disabled={productDetailLoading}>Close</Button></div>
        {productDetailError ? <p role="alert" className="text-sm text-rose-600">{productDetailError}</p> : null}
        {selectedProduct ? <>
          <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><div><p className="text-xs text-slate-400">Salla product ID</p><p className="mt-1 text-sm font-medium">{selectedProduct.salla_product_id || "—"}</p></div><div><p className="text-xs text-slate-400">Type</p><p className="mt-1 text-sm font-medium">{selectedProduct.product_type || "—"}</p></div><div><p className="text-xs text-slate-400">Status</p><div className="mt-1"><Badge variant={selectedProduct.is_active ? "success" : "muted"}>{selectedProduct.status || (selectedProduct.is_active ? "Active" : "Inactive")}</Badge></div></div><div><p className="text-xs text-slate-400">Variants</p><p className="mt-1 text-sm font-medium">{selectedProduct.variants.length}</p></div></div>
          {selectedProduct.description ? <p className="mb-4 whitespace-pre-wrap text-sm text-slate-600">{selectedProduct.description}</p> : null}
          <div className="overflow-x-auto"><table className="w-full min-w-[650px] text-left text-sm"><thead><tr className="border-b border-border text-[11px] uppercase text-slate-400"><th className="pb-2 pr-3">Variant</th><th className="pb-2 pr-3">SKU</th><th className="pb-2 pr-3">Barcode</th><th className="pb-2 pr-3">Price</th><th className="pb-2 pr-3">On hand</th><th className="pb-2">Available</th></tr></thead><tbody className="divide-y divide-slate-100">{selectedProduct.variants.map((variant) => <tr key={variant.id}><td className="py-3 pr-3">{variant.name || Object.values(variant.options || {}).map(String).join(" · ") || "Default variant"}</td><td className="py-3 pr-3 font-mono text-xs">{variant.sku || "—"}</td><td className="py-3 pr-3 font-mono text-xs">{variant.barcode || "—"}</td><td className="py-3 pr-3">{variant.price ? formatCurrency(variant.price, selectedStore?.currency_code || "SAR") : "—"}</td><td className="py-3 pr-3">{variant.inventory?.is_unlimited ? <Badge variant="success">Unlimited</Badge> : variant.inventory?.quantity ?? "—"}</td><td className="py-3">{variant.inventory?.is_unlimited ? "—" : variant.inventory?.available_quantity ?? "—"}</td></tr>)}</tbody></table></div>
        </> : null}
      </CardContent></Card> : null}
      {resource === "inventory" ? <Card className="mt-5"><CardContent className="pt-5"><div className="mb-3 flex items-center justify-between"><div><p className="text-sm font-semibold text-slate-800">Recent stock movements</p><p className="text-xs text-slate-400">Latest 10 audited adjustments</p></div><Badge variant="muted">{movementsLoading ? "Loading" : movements.length + " movements"}</Badge></div>
        {movements.length ? <div className="overflow-x-auto"><table className="w-full min-w-[600px] text-left text-sm"><thead><tr className="border-b border-border text-[11px] uppercase text-slate-400"><th className="pb-2">Date</th><th className="pb-2">Variant</th><th className="pb-2">Change</th><th className="pb-2">Reason</th><th className="pb-2">Note</th></tr></thead><tbody className="divide-y divide-slate-100">{movements.map((movement) => <tr key={movement.id}><td className="py-3 pr-3 text-slate-500">{formatDate(movement.created_at)}</td><td className="py-3 pr-3 font-mono text-xs">{movement.variant_id.slice(0, 8)}</td><td className={"py-3 pr-3 font-semibold " + (movement.quantity_delta > 0 ? "text-emerald-700" : "text-rose-700")}>{movement.quantity_delta > 0 ? "+" : ""}{movement.quantity_delta}</td><td className="py-3 pr-3">{movement.reason}</td><td className="py-3 text-slate-500">{movement.note || "—"}</td></tr>)}</tbody></table></div> : <p className="py-6 text-center text-sm text-slate-400">{movementsLoading ? "Loading movements…" : "No stock movements recorded yet."}</p>}
      </CardContent></Card> : null}
    </>
  );
}
