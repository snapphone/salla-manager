"use client";

import { useCallback, useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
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
  const locale = useLocale();
  const dateLocale = locale === "ar" ? "ar-SA" : "en-US";
  const t = useTranslations("UI.AnalyticsPage");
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
        let message = t("unableLoad") + " (" + response.status + ")";
        try { const payload = (await response.json()) as { detail?: string }; message = payload.detail || message; } catch {}
        throw new Error(message);
      }
      setData((await response.json()) as AnalyticsResponse);
    } catch (cause) {
      setData(null);
      setError(cause instanceof Error ? cause.message : t("unableLoad"));
    } finally {
      setLoading(false);
    }
  }, [apiFetch, fromDate, selectedStoreIds, toDate, t]);

  useEffect(() => { void load(); }, [load]);

  return (
    <>
      <PageHeading eyebrow={t("eyebrow")} title={t("title")} description={t("description")} action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw className="size-4" /> {t("refresh")}</Button>} />
      <Card className="mb-5"><CardContent className="grid gap-3 pt-5 md:grid-cols-[1.2fr_1fr_1fr_auto] md:items-end">
        <div><label htmlFor="analytics-store" className="mb-2 block text-xs font-semibold text-slate-600">{t("storeScope")}</label>
          <Select id="analytics-store" multiple size={Math.min(5, Math.max(2, stores.length))} className="h-auto min-h-10 w-full py-2" value={selectedStoreIds} onChange={(event) => setSelectedStoreIds(Array.from(event.target.selectedOptions, (option) => option.value).filter(Boolean))} disabled={storesLoading || !stores.length}>
            {stores.map((store) => <option key={store.id} value={store.id}>{store.name}</option>)}
          </Select>
          <p className="mt-1 text-[10px] text-slate-400">{t("storeScopeHelp")}</p>
        </div>
        <div><label htmlFor="analytics-from" className="mb-2 block text-xs font-semibold text-slate-600">{t("from")}</label><input id="analytics-from" type="date" value={fromDate} max={toDate} onChange={(event) => setFromDate(event.target.value)} className="h-10 w-full rounded-lg border border-border bg-white px-3 text-sm" /></div>
        <div><label htmlFor="analytics-to" className="mb-2 block text-xs font-semibold text-slate-600">{t("to")}</label><input id="analytics-to" type="date" value={toDate} min={fromDate} max={today} onChange={(event) => setToDate(event.target.value)} className="h-10 w-full rounded-lg border border-border bg-white px-3 text-sm" /></div>
        <Button onClick={() => void load()} disabled={loading || !fromDate || !toDate}>{t("apply")}</Button>
      </CardContent></Card>
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {error ? <div className="py-10 text-center text-sm text-slate-500">{t("analyticsUnavailable")}</div> : loading ? <div className="py-16 text-center text-sm text-slate-400">{t("calculating")}</div> :
        !data || data.store_count === 0 ? <EmptyState icon={BarChart3} title={t("noStoreData")} description={t("noStoreDataDescription")} /> :
        <>
          <div className="mb-4 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <Badge variant="muted">{data.scope === "store" ? t("singleStore") : data.scope === "selected_stores" ? t("selectedStores") : data.scope === "all_stores" ? t("allStores") : t("allAssignedStores")}</Badge>
            <span>{data.store_count} {t("stores")}</span>
            <span>·</span>
            <span>{data.period.from} to {data.period.to}</span>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label={t("orders")} value={data.summary.orders_count.toLocaleString()} hint={t("ordersHint")} icon={ShoppingBag} />
            <StatCard label={t("customers")} value={data.summary.customers_count.toLocaleString()} hint={t("customersHint")} icon={Users} />
            <StatCard label={t("activeProducts")} value={data.summary.active_products_count.toLocaleString()} hint={t("activeProductsHint")} icon={Package} />
            <StatCard label={t("availableStock")} value={data.summary.available_stock_units.toLocaleString()} hint={data.summary.unlimited_variants_count + " " + t("unlimitedExcluded")} icon={Warehouse} />
          </div>
          <div className="mt-6 grid gap-5 xl:grid-cols-2">
            <Card><CardHeader><CardTitle>{t("totalsCurrency")}</CardTitle><p className="text-xs text-slate-500">{t("grossTotals")}</p></CardHeader><CardContent>
              {data.order_totals_by_currency.length === 0 ? <p className="py-8 text-center text-sm text-slate-400">{t("noDatedOrders")}</p> :
                <div className="space-y-3">{data.order_totals_by_currency.map((item) => <div key={item.currency_code} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-3">
                  <div><p className="text-sm font-semibold text-slate-800">{item.currency_code}</p><p className="mt-1 text-xs text-slate-500">{item.orders_count} {t("orderCount")}</p></div>
                  <p className="text-lg font-semibold text-slate-900">{formatCurrency(item.total_amount, item.currency_code, dateLocale)}</p>
                </div>)}</div>
              }
            </CardContent></Card>
            <Card><CardHeader><CardTitle>{t("ordersByStatus")}</CardTitle><p className="text-xs text-slate-500">{t("statusDistribution")}</p></CardHeader><CardContent>
              {data.orders_by_status.length === 0 ? <p className="py-8 text-center text-sm text-slate-400">{t("noOrders")}</p> :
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
