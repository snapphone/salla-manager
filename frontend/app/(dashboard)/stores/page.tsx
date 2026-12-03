"use client";
import Link from "next/link";
import { RefreshCw, Store as StoreIcon } from "lucide-react";
import { PageHeading } from "@/components/dashboard/page-heading";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useStores } from "@/hooks/use-stores";

export default function StoresPage() {
  const { stores, isLoading, error, refresh } = useStores();
  return (
    <>
      <PageHeading eyebrow="Workspace" title="Stores" description="Manage the independent Salla stores connected to your central workspace."
        action={<Button variant="secondary" onClick={() => void refresh()} disabled={isLoading}><RefreshCw className="size-4" /> Refresh</Button>} />
      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      <Card><CardContent className="pt-5">
        {isLoading ? <div className="py-14 text-center text-sm text-slate-400">Loading stores…</div> :
          stores.length === 0 ? <EmptyState icon={StoreIcon} title="No stores found" description="When a Salla store is authorized or assigned to your account, it will appear here." /> :
          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] text-left text-sm">
              <thead><tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                <th className="pb-3 pr-4">Store name</th><th className="pb-3 pr-4">Salla merchant ID</th><th className="pb-3 pr-4">Domain</th><th className="pb-3 pr-4">Currency</th><th className="pb-3 pr-4">Connection</th><th className="pb-3"> </th>
              </tr></thead>
              <tbody className="divide-y divide-slate-100">
                {stores.map((store) => <tr key={store.id}>
                  <td className="py-4 pr-4 font-semibold text-slate-800">{store.name}</td>
                  <td className="py-4 pr-4 font-mono text-xs text-slate-500">{store.salla_store_id || "—"}</td>
                  <td className="py-4 pr-4 text-slate-600">{store.domain || "—"}</td>
                  <td className="py-4 pr-4 text-slate-600">{store.currency_code}</td>
                  <td className="py-4 pr-4"><Badge variant={store.connected ? "success" : "warning"}>{store.connected ? "Connected" : store.connection_status || "Not connected"}</Badge></td>
                  <td className="py-4 text-right"><Link href={"/products?store_id=" + store.id} className="text-xs font-semibold text-blue-700 hover:underline">Open store</Link></td>
                </tr>)}
              </tbody>
            </table>
          </div>
        }
      </CardContent></Card>
    </>
  );
}
