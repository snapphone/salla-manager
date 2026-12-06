"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Package, RefreshCw } from "lucide-react";
import { useParams, useSearchParams } from "next/navigation";
import { PageHeading } from "@/components/dashboard/page-heading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";
import { formatCurrency, formatDate } from "@/lib/utils";

type ProductDetail = {
  id: string;
  salla_product_id: string;
  name: string;
  description: string | null;
  product_type: string | null;
  status: string | null;
  is_active: boolean;
  created_at?: string | null;
  updated_at?: string | null;
  variants: Array<{
    id: string;
    salla_variant_id: string | null;
    sku: string | null;
    barcode: string | null;
    name: string | null;
    price: string | null;
    options: Record<string, unknown>;
    inventory: {
      quantity: number;
      reserved_quantity: number;
      available_quantity: number | null;
      is_unlimited: boolean;
      updated_at: string | null;
    } | null;
  }>;
};

export default function ProductDetailsPage() {
  const params = useParams<{ productId: string }>();
  const searchParams = useSearchParams();
  const storeId = searchParams.get("store_id") || "";
  const { apiFetch } = useAuth();
  const { stores } = useStores();
  const selectedStore = stores.find((store) => store.id === storeId);
  const [product, setProduct] = useState<ProductDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!storeId || !params.productId) {
      setProduct(null);
      setError("A store context is required. Return to Products and select a store.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch(
        "/stores/" + encodeURIComponent(storeId) + "/products/" + encodeURIComponent(params.productId),
        { cache: "no-store" },
      );
      if (!response.ok) {
        let message = "Unable to load product details (" + response.status + ")";
        try {
          const payload = (await response.json()) as { detail?: string };
          message = payload.detail || message;
        } catch {}
        throw new Error(message);
      }
      setProduct((await response.json()) as ProductDetail);
    } catch (cause) {
      setProduct(null);
      setError(cause instanceof Error ? cause.message : "Unable to load product details");
    } finally {
      setLoading(false);
    }
  }, [apiFetch, params.productId, storeId]);

  useEffect(() => { void load(); }, [load]);

  const backHref = storeId ? "/products?store_id=" + encodeURIComponent(storeId) : "/products";

  return (
    <>
      <PageHeading
        eyebrow="Product management"
        title={product?.name || "Product details"}
        description="Product information, Salla identifiers, variants and synchronized stock."
        action={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => void load()} disabled={loading}>
              <RefreshCw className={"size-4 " + (loading ? "animate-spin" : "")} /> Refresh
            </Button>
            <Link href={backHref} className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-border bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50">
              <ArrowLeft className="size-4" /> Back to products
            </Link>
          </div>
        }
      />

      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {loading ? <div className="py-16 text-center text-sm text-slate-400">Loading product details…</div> : !product ? (
        <Card><CardContent className="py-12 text-center">
          <Package className="mx-auto mb-3 size-8 text-slate-300" />
          <p className="text-sm font-semibold text-slate-800">Product unavailable</p>
          <p className="mt-1 text-xs text-slate-500">The product may not exist or your account may not have access to its store.</p>
          <Link href={backHref} className="mt-4 inline-block text-sm font-semibold text-blue-700 hover:underline">Return to products</Link>
        </CardContent></Card>
      ) : (
        <div className="space-y-5">
          <div className="grid gap-5 xl:grid-cols-[1.2fr_0.8fr]">
            <Card>
              <CardHeader><CardTitle>Product information</CardTitle><p className="text-xs text-slate-500">Synchronized product data from {selectedStore?.name || "the selected store"}.</p></CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div><p className="text-xs text-slate-400">Product name</p><p className="mt-1 text-sm font-semibold text-slate-800">{product.name}</p></div>
                <div><p className="text-xs text-slate-400">Salla product ID</p><p className="mt-1 break-all font-mono text-sm text-slate-700">{product.salla_product_id || "—"}</p></div>
                <div><p className="text-xs text-slate-400">Product type</p><p className="mt-1 text-sm text-slate-700">{product.product_type || "—"}</p></div>
                <div><p className="text-xs text-slate-400">Status</p><div className="mt-1"><Badge variant={product.is_active ? "success" : "muted"}>{product.status || (product.is_active ? "Active" : "Inactive")}</Badge></div></div>
                <div><p className="text-xs text-slate-400">Variants</p><p className="mt-1 text-sm font-semibold text-slate-800">{product.variants.length}</p></div>
                <div><p className="text-xs text-slate-400">Last updated</p><p className="mt-1 text-sm text-slate-700">{formatDate(product.updated_at)}</p></div>
                {product.description ? <div className="sm:col-span-2"><p className="text-xs text-slate-400">Description</p><p className="mt-1 whitespace-pre-wrap text-sm leading-6 text-slate-700">{product.description}</p></div> : null}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Store context</CardTitle></CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex justify-between gap-3"><span className="text-slate-500">Store</span><span className="text-right font-medium text-slate-800">{selectedStore?.name || "Selected store"}</span></div>
                <div className="flex justify-between gap-3"><span className="text-slate-500">Currency</span><span className="font-medium text-slate-800">{selectedStore?.currency_code || "—"}</span></div>
                <div className="flex justify-between gap-3"><span className="text-slate-500">Internal product ID</span><span className="break-all text-right font-mono text-[11px] text-slate-600">{product.id}</span></div>
                <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-500">This page displays synchronized product data. Editing is not enabled until the corresponding Salla write operations are verified and implemented.</p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader><CardTitle>Product variants</CardTitle><p className="text-xs text-slate-500">SKU, barcode, price and stock information for each synchronized variant.</p></CardHeader>
            <CardContent>
              {product.variants.length ? <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm">
                <thead><tr className="border-b border-border text-[11px] uppercase tracking-wide text-slate-400"><th className="pb-3 pr-4">Variant</th><th className="pb-3 pr-4">SKU</th><th className="pb-3 pr-4">Barcode</th><th className="pb-3 pr-4">Price</th><th className="pb-3 pr-4">On hand</th><th className="pb-3 pr-4">Reserved</th><th className="pb-3">Available</th></tr></thead>
                <tbody className="divide-y divide-slate-100">{product.variants.map((variant) => <tr key={variant.id}>
                  <td className="py-3 pr-4 font-medium text-slate-800">{variant.name || Object.values(variant.options || {}).map(String).join(" · ") || "Default variant"}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-600">{variant.sku || "—"}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-600">{variant.barcode || "—"}</td>
                  <td className="py-3 pr-4">{variant.price ? formatCurrency(variant.price, selectedStore?.currency_code || "SAR") : "—"}</td>
                  <td className="py-3 pr-4">{variant.inventory?.is_unlimited ? <Badge variant="success">Unlimited</Badge> : variant.inventory?.quantity ?? "—"}</td>
                  <td className="py-3 pr-4">{variant.inventory?.reserved_quantity ?? "—"}</td>
                  <td className="py-3">{variant.inventory?.is_unlimited ? "—" : variant.inventory?.available_quantity ?? "—"}</td>
                </tr>)}</tbody>
              </table></div> : <p className="py-10 text-center text-sm text-slate-400">No variants are available for this product.</p>}
            </CardContent>
          </Card>
        </div>
      )}
    </>
  );
}
