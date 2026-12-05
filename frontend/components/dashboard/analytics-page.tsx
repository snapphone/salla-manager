"use client";

import { useCallback, useEffect, useState } from "react";
import { BarChart3, Package, ShoppingBag, Users, Warehouse, RefreshCw } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { StatCard } from "@/components/dashboard/stat-card";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";
import { formatCurrency } from "@/lib/utils";

type AnalyticsResponse = {
  scope: string;
  store_count: number;
  period: { from: string; to: string };
  summary: {
    orders_count: number;
    customers_count: number;
    active_products_count: number;
    available_stock_units: number;
    unlimited_variants_count: number;
  };
  order_totals_by_currency: { currency_code: string; orders_count: number; total_amount: string }[];
  orders_by_status: { status: string; orders_count: number }[];
};

function dateString(date: Date) {
  return date.toISOString().slice(0, 10);
}

export default function AnalyticsPage() {
  const { apiFetch } = useAuth();
  const { stores, isLoading: storesLoading } = useStores();
  const today = dateString(new Date());
  const thirtyDaysAgo = dateString(new Date(Date.now() - 29 * 24 * 60 * 60 * 1000));
  const [selectedStoreIds, setSelectedStoreIds] = useState<string[]>([]);
  const [fromDate, setFromDate] = useState(thirtyDaysAgo);
  const [toDate, setToDate] = useState(today);
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ from_date: fromDate, to_date: toDate });
      selectedStoreIds.forEach((id) => params.append("store_ids", id));
      const response = await apiFetch("/analytics/summary?" + params.toString(), { cache: "no-store" });
      if (!response.ok) {
        let message = "Unable to load analytics (" + response.status + ")";
        try { const payload = (await response.json()) as { detail?: string }; message = payload.detail || message; } catch {}
        throw new Error(message);
      }
      setData((await response.json()) as AnalyticsResponse);
    } catch (cause) {
      setData(null);
      setError(cause instanceof Error ? cause.message : "Unable to load analytics");
    } finally {
      setLoading(false);
    }
  }, [apiFetch, fromDate, selectedStoreIds, toDate]);

  useEffect(() => { void load(); }, [load]);

  return (
    <>
      <PageHeading eyebrow="Insights" title="Analytics" description="Verified operational metrics from synchronized records. Order totals are separated by currency; values are never combined across currencies. The date range filters orders; customers, products, and inventory are current snapshots." action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw className="size-4" /> Refresh</Button>} />
      <Card className="mb-5"><CardContent className="grid gap-3 pt-5 md:grid-cols-[1.2fr_1fr_1fr_auto] md:items-end">
        <div><label htmlFor="analytics-store" className="mb-2 block text-xs font-semibold text-slate-600">Store scope</label>
          <Select id="analytics-store" multiple size={Math.min(5, Math.max(2, stores.length))} className="h-auto min-h-10 w-full py-2" value={selectedStoreIds} onChange={(event) => setSelectedStoreIds(Array.from(event.target.selectedOptions, (option) => option.value).filter(Boolean))} disabled={storesLoading || !stores.length}>
            {stores.map((store) => <option key={store.id} value={store.id}>{store.name}</option>)}
          </Select>
          <p className="mt-1 text-[10px] text-slate-400">Choose one or more stores; leave empty to include all stores available to your account.</p>
        </div>
        <div><label htmlFor="analytics-from" className="mb-2 block text-xs font-semibold text-slate-600">From</label><input id="analytics-from" type="date" value={fromDate} max={toDate} onChange={(event) => setFromDate(event.target.value)} className="h-10 w-full rounded-lg border border-border bg-white px-3 text-sm" /></div>
        <div><label htmlFor="analytics-to" className="mb-2 block text-xs font-semibold text-slate-600">To</label><input id="analytics-to" type="date" value={toDate} min={fromDate} max={today} onChange={(event) => setToDate(event.target.value)} className="h-10 w-full rounded-lg border border-border bg-white px-3 text-sm" /></div>
        <Button onClick={() => void load()} disabled={loading || !fromDate || !toDate}>Apply</Button>
      </CardContent></Card>
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {error ? <div className="py-10 text-center text-sm text-slate-500">Analytics could not be loaded for this account.</div> : loading ? <div className="py-16 text-center text-sm text-slate-400">Calculating from synchronized records…</div> :
        !data || data.store_count === 0 ? <EmptyState icon={BarChart3} title="No accessible store data" description="Connect or assign a store and synchronize its Salla records to populate analytics." /> :
        <>
          <div className="mb-4 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <Badge variant="muted">{data.scope === "store" ? "Single store" : data.scope === "selected_stores" ? "Selected stores" : data.scope === "all_stores" ? "All stores" : "All assigned stores"}</Badge>
            <span>{data.store_count} stores</span>
            <span>·</span>
            <span>{data.period.from} to {data.period.to}</span>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Orders" value={data.summary.orders_count.toLocaleString()} hint="Orders placed during this period" icon={ShoppingBag} />
            <StatCard label="Customers" value={data.summary.customers_count.toLocaleString()} hint="Stored customer records" icon={Users} />
            <StatCard label="Active products" value={data.summary.active_products_count.toLocaleString()} hint="Active synchronized products" icon={Package} />
            <StatCard label="Available stock units" value={data.summary.available_stock_units.toLocaleString()} hint={data.summary.unlimited_variants_count + " unlimited variants excluded"} icon={Warehouse} />
          </div>
          <div className="mt-6 grid gap-5 xl:grid-cols-2">
            <Card><CardHeader><CardTitle>Order totals by currency</CardTitle><p className="text-xs text-slate-500">Gross totals across all order statuses in the selected period</p></CardHeader><CardContent>
              {data.order_totals_by_currency.length === 0 ? <p className="py-8 text-center text-sm text-slate-400">No dated orders in this period.</p> :
                <div className="space-y-3">{data.order_totals_by_currency.map((item) => <div key={item.currency_code} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-3">
                  <div><p className="text-sm font-semibold text-slate-800">{item.currency_code}</p><p className="mt-1 text-xs text-slate-500">{item.orders_count} orders</p></div>
                  <p className="text-lg font-semibold text-slate-900">{formatCurrency(item.total_amount, item.currency_code)}</p>
                </div>)}</div>
              }
            </CardContent></Card>
            <Card><CardHeader><CardTitle>Orders by status</CardTitle><p className="text-xs text-slate-500">Status distribution from Salla order records</p></CardHeader><CardContent>
              {data.orders_by_status.length === 0 ? <p className="py-8 text-center text-sm text-slate-400">No orders in this period.</p> :
                <div className="space-y-3">{data.orders_by_status.map((item) => <div key={item.status} className="flex items-center justify-between border-b border-slate-100 pb-3 last:border-0">
                  <span className="text-sm text-slate-700">{item.status}</span><span className="text-sm font-semibold tabular-nums text-slate-900">{item.orders_count.toLocaleString()}</span>
                </div>)}</div>
              }
            </CardContent></Card>
          </div>
        </>
      }
    </>
  );
}
