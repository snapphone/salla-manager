"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Boxes, CircleCheck, Package, ShoppingBag, Store, Users, Warehouse, WifiOff } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { StatCard } from "@/components/dashboard/stat-card";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";

type AnalyticsSummary = {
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
};

export default function DashboardPage() {
  const { apiFetch } = useAuth();
  const { stores, isLoading, error, refresh } = useStores();
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(true);
  const [analyticsForbidden, setAnalyticsForbidden] = useState(false);
  const [analyticsError, setAnalyticsError] = useState("");

  const loadAnalytics = useCallback(async () => {
    setAnalyticsLoading(true);
    setAnalyticsForbidden(false);
    setAnalyticsError("");
    try {
      const response = await apiFetch("/analytics/summary", { cache: "no-store" });
      if (response.status === 403) {
        setAnalytics(null);
        setAnalyticsForbidden(true);
        return;
      }
      if (!response.ok) {
        throw new Error("Unable to load operational metrics (" + response.status + ")");
      }
      setAnalytics((await response.json()) as AnalyticsSummary);
      setAnalyticsForbidden(false);
    } catch (cause) {
      setAnalytics(null);
      setAnalyticsError(cause instanceof Error ? cause.message : "Unable to load operational metrics");
    } finally {
      setAnalyticsLoading(false);
    }
  }, [apiFetch]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const connected = stores.filter((store) => store.connected).length;
  const needsConnection = stores.filter((store) => store.connected === false).length;

  const refreshDashboard = () => {
    void refresh();
    void loadAnalytics();
  };

  return (
    <>
      <PageHeading
        eyebrow="Overview"
        title="Good day. Here's your workspace."
        description="A consolidated view of the stores assigned to your staff account."
        action={<Button variant="secondary" onClick={refreshDashboard} disabled={isLoading || analyticsLoading}>Refresh data</Button>}
      />
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard label="Assigned stores" value={isLoading ? "…" : error ? "—" : stores.length} hint="Active stores visible to your account" icon={Store} />
        <StatCard label="Connected stores" value={isLoading ? "…" : error ? "—" : connected} hint="Salla OAuth connection is active" icon={CircleCheck} />
        <StatCard label="Needs attention" value={isLoading ? "…" : error ? "—" : needsConnection} hint="Stores that are not currently connected" icon={WifiOff} />
      </div>

      <section className="mt-7" aria-labelledby="operational-metrics-heading">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 id="operational-metrics-heading" className="text-sm font-semibold text-slate-900">Operational metrics</h2>
            <p className="mt-1 text-xs text-slate-500">Persisted Salla records across stores you are authorized to access.</p>
          </div>
          <Link href="/analytics" className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:text-blue-800">
            Detailed analytics <ArrowUpRight className="size-3.5" />
          </Link>
        </div>
        {analyticsLoading ? (
          <div className="rounded-xl border border-border bg-white px-4 py-8 text-center text-sm text-slate-400">Loading operational metrics…</div>
        ) : analytics ? (
          <>
            <div className="mb-3 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
              <Badge variant="muted">{analytics.scope === "all_stores" ? "All stores" : analytics.scope === "assigned_stores" ? "Assigned stores" : "Authorized store scope"}</Badge>
              <span>{analytics.store_count} stores included</span>
              <span>·</span>
              <span>Orders: {analytics.period.from} to {analytics.period.to}</span>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Orders" value={analytics.summary.orders_count.toLocaleString()} hint="Orders placed in the reporting period" icon={ShoppingBag} />
              <StatCard label="Customers" value={analytics.summary.customers_count.toLocaleString()} hint="Stored customer records" icon={Users} />
              <StatCard label="Active products" value={analytics.summary.active_products_count.toLocaleString()} hint="Currently active synchronized products" icon={Package} />
              <StatCard label="Available stock units" value={analytics.summary.available_stock_units.toLocaleString()} hint={analytics.summary.unlimited_variants_count.toLocaleString() + " unlimited variants excluded"} icon={Warehouse} />
            </div>
            <p className="mt-2 text-[11px] text-slate-400">Orders use the reporting period shown above. Customers, active products, and inventory are current database snapshots.</p>
          </>
        ) : analyticsForbidden ? (
          <div className="rounded-xl border border-border bg-white px-4 py-5 text-sm text-slate-600">
            Your staff role does not include analytics access. Your assigned store portfolio remains available above.
          </div>
        ) : (
          <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-5 text-sm text-amber-800">
            {analyticsError || "Operational metrics are temporarily unavailable."} You can retry or open Analytics for more details.
          </div>
        )}
      </section>

      <div className="mt-7 grid gap-5 xl:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Store portfolio</CardTitle>
              <p className="mt-1 text-xs text-slate-500">Connection status across your assigned stores</p>
            </div>
            <Link href="/stores" className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:text-blue-800">
              All stores <ArrowUpRight className="size-3.5" />
            </Link>
          </CardHeader>
          <CardContent>
            {isLoading ? <div className="py-10 text-center text-sm text-slate-400">Loading store data…</div> :
              error ? <EmptyState icon={Store} title="Store data unavailable" description="The store list could not be loaded. Check your access and API connection." /> :
              stores.length === 0 ? <EmptyState icon={Store} title="No stores assigned" description="Stores assigned to your staff account will appear here. Contact a platform administrator if you need access." /> :
              <div className="overflow-x-auto">
                <table className="w-full min-w-[540px] text-left text-sm">
                  <thead><tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                    <th className="pb-3 pr-4">Store</th><th className="pb-3 pr-4">Store ID</th><th className="pb-3 pr-4">Currency</th><th className="pb-3">Connection</th>
                  </tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {stores.slice(0, 8).map((store) => (
                      <tr key={store.id}>
                        <td className="py-3 pr-4"><p className="font-medium text-slate-800">{store.name}</p><p className="mt-0.5 text-xs text-slate-400">{store.domain || "No domain recorded"}</p></td>
                        <td className="py-3 pr-4 font-mono text-xs text-slate-500">{store.salla_store_id || "—"}</td>
                        <td className="py-3 pr-4 text-xs text-slate-600">{store.currency_code}</td>
                        <td className="py-3"><Badge variant={store.connected === true ? "success" : store.connected === false ? "warning" : "muted"}>{store.connected === true ? "Connected" : store.connection_status === "reauthorization_required" ? "Reauthorization required" : store.connection_status === "not_connected" ? "Not connected" : store.connection_status?.replaceAll("_", " ") || "Unknown"}</Badge></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            }
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Operational data</CardTitle><p className="mt-1 text-xs text-slate-500">Live records synchronized from Salla</p></CardHeader>
          <CardContent>
            <div className="flex items-start gap-3 rounded-xl bg-slate-50 p-4">
              <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-white text-slate-600 shadow-sm"><Boxes className="size-4" /></div>
              <div><p className="text-sm font-semibold text-slate-800">Metrics from persisted records</p><p className="mt-1 text-xs leading-5 text-slate-500">Overview figures are read from the reporting API and reflect synchronized database records. Currency-specific revenue totals and order status breakdowns are available in Analytics.</p></div>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Link href="/products" className="inline-flex h-9 items-center rounded-lg border border-border bg-white px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50">View products</Link>
              <Link href="/orders" className="inline-flex h-9 items-center rounded-lg px-3 text-xs font-semibold text-blue-700 hover:bg-blue-50">View orders</Link>
              <Link href="/analytics" className="inline-flex h-9 items-center rounded-lg px-3 text-xs font-semibold text-blue-700 hover:bg-blue-50">View analytics</Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
