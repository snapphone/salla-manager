"use client";

import { useCallback, useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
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
  const locale = useLocale();
  const dateLocale = locale === "ar" ? "ar-SA" : "en-US";
  const t = useTranslations("UI.ProductDetail");
  const common = useTranslations("UI.Common");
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
      setError(t("storeRequired"));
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
        let message = t("unableLoad") + " (" + response.status + ")";
        try {
          const payload = (await response.json()) as { detail?: string };
          message = payload.detail || message;
        } catch {}
        throw new Error(message);
      }
      setProduct((await response.json()) as ProductDetail);
    } catch (cause) {
      setProduct(null);
      setError(cause instanceof Error ? cause.message : t("unableLoad"));
    } finally {
      setLoading(false);
    }
  }, [apiFetch, params.productId, storeId, t]);

  useEffect(() => { void load(); }, [load]);

  const backHref = storeId ? "/products?store_id=" + encodeURIComponent(storeId) : "/products";

  return (
    <>
      <PageHeading
        eyebrow={t("eyebrow")}
        title={product?.name || t("title")}
        description={t("description")}
        action={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => void load()} disabled={loading}>
              <RefreshCw className={"size-4 " + (loading ? "animate-spin" : "")} /> {t("refresh")}
            </Button>
            <Link href={backHref} className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-border bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50">
              <ArrowLeft className="size-4" /> {t("back")}
            </Link>
          </div>
        }
      />

      {error ? <div role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div> : null}
      {loading ? <div className="py-16 text-center text-sm text-slate-400">{t("loading")}</div> : !product ? (
        <Card><CardContent className="py-12 text-center">
          <Package className="mx-auto mb-3 size-8 text-slate-300" />
          <p className="text-sm font-semibold text-slate-800">{t("unavailable")}</p>
          <p className="mt-1 text-xs text-slate-500">{t("unavailableDescription")}</p>
          <Link href={backHref} className="mt-4 inline-block text-sm font-semibold text-blue-700 hover:underline">{t("return")}</Link>
        </CardContent></Card>
      ) : (
        <div className="space-y-5">
          <div className="grid gap-5 xl:grid-cols-[1.2fr_0.8fr]">
            <Card>
              <CardHeader><CardTitle>{t("information")}</CardTitle><p className="text-xs text-slate-500">{t("synchronizedFrom", { store: selectedStore?.name || t("selectedStore") })}</p></CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div><p className="text-xs text-slate-400">{t("productName")}</p><p className="mt-1 text-sm font-semibold text-slate-800">{product.name}</p></div>
                <div><p className="text-xs text-slate-400">{t("sallaProductId")}</p><p className="mt-1 break-all font-mono text-sm text-slate-700">{product.salla_product_id || "—"}</p></div>
                <div><p className="text-xs text-slate-400">{t("productType")}</p><p className="mt-1 text-sm text-slate-700">{product.product_type || "—"}</p></div>
                <div><p className="text-xs text-slate-400">{t("status")}</p><div className="mt-1"><Badge variant={product.is_active ? "success" : "muted"}>{product.status === "active" ? common("active") : product.status === "inactive" ? common("inactive") : product.status === "hidden" ? common("hidden") : product.status || (product.is_active ? common("active") : common("inactive"))}</Badge></div></div>
                <div><p className="text-xs text-slate-400">{t("variants")}</p><p className="mt-1 text-sm font-semibold text-slate-800">{product.variants.length}</p></div>
                <div><p className="text-xs text-slate-400">{t("lastUpdated")}</p><p className="mt-1 text-sm text-slate-700">{formatDate(product.updated_at, dateLocale)}</p></div>
                {product.description ? <div className="sm:col-span-2"><p className="text-xs text-slate-400">{t("descriptionLabel")}</p><p className="mt-1 whitespace-pre-wrap text-sm leading-6 text-slate-700">{product.description}</p></div> : null}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>{t("storeContext")}</CardTitle></CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex justify-between gap-3"><span className="text-slate-500">{common("store")}</span><span className="text-right font-medium text-slate-800">{selectedStore?.name || t("selectedStore")}</span></div>
                <div className="flex justify-between gap-3"><span className="text-slate-500">{common("currency")}</span><span className="font-medium text-slate-800">{selectedStore?.currency_code || "—"}</span></div>
                <div className="flex justify-between gap-3"><span className="text-slate-500">{t("internalId")}</span><span className="break-all text-right font-mono text-[11px] text-slate-600">{product.id}</span></div>
                <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-500">{t("readOnlyNotice")}</p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader><CardTitle>{t("variants")}</CardTitle><p className="text-xs text-slate-500">{t("variantsDescription")}</p></CardHeader>
            <CardContent>
              {product.variants.length ? <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm">
                <thead><tr className="border-b border-border text-[11px] uppercase tracking-wide text-slate-400"><th className="pb-3 pr-4">{t("variant")}</th><th className="pb-3 pr-4">{t("sku")}</th><th className="pb-3 pr-4">{t("barcode")}</th><th className="pb-3 pr-4">{t("price")}</th><th className="pb-3 pr-4">{t("onHand")}</th><th className="pb-3 pr-4">{t("reserved")}</th><th className="pb-3">{t("available")}</th></tr></thead>
                <tbody className="divide-y divide-slate-100">{product.variants.map((variant) => <tr key={variant.id}>
                  <td className="py-3 pr-4 font-medium text-slate-800">{variant.name || Object.values(variant.options || {}).map(String).join(" · ") || t("defaultVariant")}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-600">{variant.sku || "—"}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-600">{variant.barcode || "—"}</td>
                  <td className="py-3 pr-4">{variant.price ? formatCurrency(variant.price, selectedStore?.currency_code || "SAR", dateLocale) : "—"}</td>
                  <td className="py-3 pr-4">{variant.inventory?.is_unlimited ? <Badge variant="success">{t("unlimited")}</Badge> : variant.inventory?.quantity ?? "—"}</td>
                  <td className="py-3 pr-4">{variant.inventory?.reserved_quantity ?? "—"}</td>
                  <td className="py-3">{variant.inventory?.is_unlimited ? "—" : variant.inventory?.available_quantity ?? "—"}</td>
                </tr>)}</tbody>
              </table></div> : <p className="py-10 text-center text-sm text-slate-400">{t("noVariants")}</p>}
            </CardContent>
          </Card>
        </div>
      )}
    </>
  );
}
