"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Gift, Pencil, Plus, Power, RefreshCw, Search, Tag, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { PageHeading } from "@/components/dashboard/page-heading";
import { useAuth } from "@/components/providers/auth-provider";
import { useStores } from "@/hooks/use-stores";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Dialog } from "@/components/ui/dialog";

type RecordItem = {
  id: number;
  code?: string;
  name?: string | Record<string, string>;
  type?: string;
  offer_type?: string;
  status?: string;
  amount?: number | { amount?: number; currency?: string };
  get?: { discount_amount?: number | string; discount_type?: string };
  expiry_date?: string | null;
  statistics?: { num_of_usage?: number };
};

function unwrapRecord(value: unknown): Record<string, any> {
  if (!value || typeof value !== "object") return {};
  let current: any = value;
  for (let depth = 0; depth < 3 && current && typeof current === "object"; depth += 1) {
    if (current.data && !Array.isArray(current.data) && typeof current.data === "object") current = current.data;
    else break;
  }
  return current as Record<string, any>;
}

function unwrap(value: unknown): RecordItem[] {
  if (!value || typeof value !== "object") return [];
  const data = (value as { data?: unknown }).data;
  if (Array.isArray(data)) return data as RecordItem[];
  if (data && typeof data === "object" && Array.isArray((data as { data?: unknown }).data)) {
    return (data as { data: RecordItem[] }).data;
  }
  return [];
}

export function OffersPage() {
  const t = useTranslations("UI.OffersPage");
  const common = useTranslations("UI.Common");
  const { apiFetch } = useAuth();
  const { stores, isLoading: storesLoading } = useStores();

  const [storeId, setStoreId] = useState("");
  const [tab, setTab] = useState<"coupons" | "offers">("coupons");
  const [rows, setRows] = useState<RecordItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editPayload, setEditPayload] = useState<Record<string, any> | null>(null);
  const [code, setCode] = useState("");
  const [kind, setKind] = useState("percentage");
  const [amount, setAmount] = useState("10");
  const [expiry, setExpiry] = useState("");
  const [productId, setProductId] = useState("");

  useEffect(() => {
    if (!storeId && stores.length) setStoreId(stores[0].id);
  }, [storeId, stores]);

  const resource = tab === "coupons" ? "coupons" : "special-offers";

  const load = useCallback(async () => {
    if (!storeId) {
      setRows([]);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const query = tab === "coupons" && search.trim()
        ? "?keyword=" + encodeURIComponent(search.trim())
        : "";
      const response = await apiFetch(
        "/stores/" + storeId + "/marketing/" + resource + query,
        { cache: "no-store" },
      );
      if (!response.ok) {
        const payload = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(payload.detail || t("loadFailed") + " (" + response.status + ")");
      }
      setRows(unwrap(await response.json()));
    } catch (cause) {
      setRows([]);
      setError(cause instanceof Error ? cause.message : t("loadFailed"));
    } finally {
      setLoading(false);
    }
  }, [apiFetch, resource, search, storeId, t, tab]);

  useEffect(() => {
    void load();
  }, [load]);

  const stats = useMemo(() => ({
    total: rows.length,
    active: rows.filter((row) => row.status === "active").length,
    uses: rows.reduce((total, row) => total + (row.statistics?.num_of_usage || 0), 0),
  }), [rows]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!storeId) return;

    const discountAmount = Number(amount);
    const sallaProductId = Number(productId);
    if (!Number.isFinite(discountAmount) || discountAmount <= 0) {
      setError(t("invalidDiscount"));
      return;
    }
    if (tab === "offers" && (!Number.isSafeInteger(sallaProductId) || sallaProductId <= 0)) {
      setError(t("invalidProductId"));
      return;
    }
    if (kind === "percentage" && discountAmount > 100) {
      setError(t("invalidDiscount"));
      return;
    }

    setSaving(true);
    setError("");
    const body = editingId && editPayload
      ? tab === "coupons"
        ? { ...editPayload, code: code.trim(), type: kind, amount: discountAmount, expiry_date: expiry }
        : {
            ...editPayload,
            name: code.trim(),
            message: code.trim(),
            expiry_date: expiry,
            buy: {
              ...(editPayload.buy || {}),
              products: [sallaProductId],
            },
            get: {
              ...(editPayload.get || {}),
              discount_type: kind,
              discount_amount: discountAmount,
              products: [sallaProductId],
            },
          }
      : tab === "coupons"
        ? {
            code: code.trim(),
            type: kind,
            amount: discountAmount,
            free_shipping: false,
            expiry_date: expiry,
            exclude_sale_products: false,
            is_apply_with_offer: true,
          }
        : {
            name: code.trim(),
            message: code.trim(),
            applied_channel: "browser_and_application",
            offer_type: "buy_x_get_y",
            applied_to: "product",
            start_date: new Date().toISOString().slice(0, 10),
            expiry_date: expiry,
            min_purchase_amount: 0,
            buy: { type: "product", quantity: 1, products: [sallaProductId] },
            get: {
              type: "product",
              discount_type: kind,
              discount_amount: discountAmount,
              quantity: 1,
              products: [sallaProductId],
            },
          };

    try {
      const endpoint = "/stores/" + storeId + "/marketing/" + resource;
      const response = await apiFetch(editingId ? endpoint + "/" + editingId : endpoint, {
        method: editingId ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(payload.detail || t("saveFailed") + " (" + response.status + ")");
      }
      setNotice(editingId ? t("updated") : t("created"));
      setFormOpen(false);
      setEditingId(null);
      setEditPayload(null);
      setCode("");
      setExpiry("");
      setProductId("");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("saveFailed"));
    } finally {
      setSaving(false);
    }
  }

  async function editPromotion(row: RecordItem) {
    if (!storeId) return;
    setError("");
    setNotice("");
    try {
      const response = await apiFetch(
        "/stores/" + storeId + "/marketing/" + resource + "/" + row.id,
        { cache: "no-store" },
      );
      if (!response.ok) {
        const payload = await response.json().catch(() => ({})) as { detail?: string };
        throw new Error(payload.detail || t("loadFailed") + " (" + response.status + ")");
      }
      const detail = unwrapRecord(await response.json());
      const buyProduct = Array.isArray(detail.buy?.products) ? detail.buy.products[0] : undefined;
      const getProduct = Array.isArray(detail.get?.products) ? detail.get.products[0] : undefined;
      const product = buyProduct || getProduct;
      setEditPayload(detail);
      setEditingId(row.id);
      setCode(String(tab === "coupons" ? detail.code || "" : detail.name || ""));
      setKind(String(tab === "coupons" ? detail.type || "percentage" : detail.get?.discount_type || "percentage"));
      const rawAmount = tab === "coupons"
        ? typeof detail.amount === "object" ? detail.amount?.amount : detail.amount
        : detail.get?.discount_amount;
      setAmount(String(rawAmount ?? "10"));
      setExpiry(String(detail.expiry_date || "").slice(0, 10));
      setProductId(String(typeof product === "object" ? product?.id || "" : product || ""));
      setFormOpen(true);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("loadFailed"));
    }
  }

  async function toggleStatus(row: RecordItem) {
    const nextStatus = row.status === "active" ? "inactive" : "active";
    const path = tab === "coupons"
      ? "/stores/" + storeId + "/marketing/coupons/" + row.id
      : "/stores/" + storeId + "/marketing/special-offers/" + row.id + "/status";
    const response = await apiFetch(path, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: nextStatus }),
    });
    if (!response.ok) {
      setError(t("actionFailed"));
      return;
    }
    setNotice(t("statusUpdated"));
    await load();
  }

  async function remove(row: RecordItem) {
    if (!window.confirm(t("confirmDelete"))) return;
    const response = await apiFetch(
      "/stores/" + storeId + "/marketing/" + resource + "/" + row.id,
      { method: "DELETE" },
    );
    if (!response.ok) {
      setError(t("actionFailed"));
      return;
    }
    setNotice(t("deleted"));
    await load();
  }

  return (
    <div className="space-y-6">
      <PageHeading
        eyebrow={t("eyebrow")}
        title={t("title")}
        description={t("description")}
        action={
          <Button variant="secondary" onClick={() => void load()} disabled={loading}>
            <RefreshCw className="size-4" />
            {common("refresh")}
          </Button>
        }
      />

      <div className="grid gap-3 sm:grid-cols-3">
        {[[t("total"), stats.total], [t("active"), stats.active], [t("uses"), stats.uses]].map(([label, value]) => (
          <div key={String(label)} className="rounded-xl border border-border bg-white p-4">
            <p className="text-xs text-slate-500">{label}</p>
            <p className="mt-2 text-2xl font-semibold">{value}</p>
          </div>
        ))}
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="w-full sm:max-w-xs">
          <label htmlFor="offer-store" className="mb-2 block text-xs font-semibold text-slate-600">
            {common("store")}
          </label>
          <Select
            id="offer-store"
            className="w-full"
            value={storeId}
            onChange={(event) => {
              setStoreId(event.target.value);
              setFormOpen(false);
              setEditingId(null);
              setEditPayload(null);
            }}
            disabled={storesLoading || !stores.length}
          >
            {stores.map((store) => (
              <option key={store.id} value={store.id}>{store.name}</option>
            ))}
          </Select>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant={tab === "coupons" ? "default" : "secondary"} onClick={() => {
            setTab("coupons"); setFormOpen(false); setEditingId(null); setEditPayload(null);
          }}>
            <Tag className="size-4" />
            {t("coupons")}
          </Button>
          <Button variant={tab === "offers" ? "default" : "secondary"} onClick={() => {
            setTab("offers"); setFormOpen(false); setEditingId(null); setEditPayload(null);
          }}>
            <Gift className="size-4" />
            {t("specialOffers")}
          </Button>
          <Button onClick={() => {
            if (formOpen && editingId === null) { setFormOpen(false); return; }
            setEditingId(null);
            setEditPayload(null);
            setCode("");
            setAmount("10");
            setKind("percentage");
            setExpiry("");
            setProductId("");
            setFormOpen(true);
          }} disabled={!storeId}>
            <Plus className="size-4" />
            {t("create")}
          </Button>
        </div>
      </div>

      {tab === "coupons" && (
        <div className="relative">
          <Search className="absolute start-3 top-3 size-4 text-slate-400" />
          <Input
            className="ps-9"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("searchCoupons")}
          />
        </div>
      )}

      <Dialog open={formOpen} onClose={() => { if (!saving) { setFormOpen(false); setEditingId(null); setEditPayload(null); } }} title={editingId ? t("edit") : t("create")}>
        <form onSubmit={create} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {error ? <p role="alert" className="text-sm text-rose-700 sm:col-span-2 lg:col-span-4">{error}</p> : null}
          <p className="text-sm font-semibold sm:col-span-2 lg:col-span-4">{editingId ? t("edit") : t("create")}</p>
          <div>
            <label className="mb-1.5 block text-xs font-medium">
              {tab === "coupons" ? t("couponCode") : t("offerName")}
            </label>
            <Input value={code} onChange={(event) => setCode(event.target.value)} required maxLength={80} />
          </div>
          {tab === "offers" && (
            <div>
              <label className="mb-1.5 block text-xs font-medium">{t("productId")}</label>
              <Input
                type="number"
                min="1"
                step="1"
                value={productId}
                onChange={(event) => setProductId(event.target.value)}
                required
              />
            </div>
          )}
          <div>
            <label className="mb-1.5 block text-xs font-medium">{t("discountType")}</label>
            <Select className="w-full" value={kind} onChange={(event) => setKind(event.target.value)}>
              <option value="percentage">{t("percentage")}</option>
              <option value="fixed">{t("fixed")}</option>
            </Select>
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium">{t("discountAmount")}</label>
            <Input
              type="number"
              min="0.01"
              max={kind === "percentage" ? "100" : undefined}
              step="0.01"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              required
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium">{t("expiryDate")}</label>
            <Input type="date" value={expiry} onChange={(event) => setExpiry(event.target.value)} required />
          </div>
          <div className="flex gap-2 sm:col-span-2 lg:col-span-4">
            <Button type="submit" disabled={saving}>
              {saving ? t("saving") : editingId ? t("update") : t("save")}
            </Button>
            <Button type="button" variant="secondary" onClick={() => {
              setFormOpen(false);
              setEditingId(null);
              setEditPayload(null);
            }}>
              {common("cancel")}
            </Button>
          </div>
        </form>
      </Dialog>

      {notice && <p role="status" className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{notice}</p>}
      {error && <p role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}

      <div className="overflow-hidden rounded-xl border border-border bg-white">
        {loading ? (
          <p className="p-8 text-center text-sm text-slate-500">{common("loading")}</p>
        ) : !rows.length ? (
          <div className="p-10 text-center">
            <p className="font-medium text-slate-700">{t("emptyTitle")}</p>
            <p className="mt-1 text-sm text-slate-500">{t("emptyDescription")}</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-start text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500">
                <tr>
                  {[t("name"), t("discount"), common("status"), t("expiryDate"), t("uses"), common("actions")].map((heading) => (
                    <th key={heading} className="px-4 py-3">{heading}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((row) => {
                  const rowName = row.code || (
                    typeof row.name === "string" ? row.name : row.name?.ar || row.name?.en
                  ) || "—";
                  const discountValue = tab === "offers"
                    ? row.get?.discount_amount ?? "—"
                    : typeof row.amount === "object" ? row.amount.amount : row.amount ?? "—";
                  const discountType = tab === "offers" ? row.get?.discount_type : row.type;
                  return (
                    <tr key={row.id}>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-slate-800">{rowName}</p>
                        <p className="text-[11px] text-slate-400">#{row.id}</p>
                      </td>
                      <td className="px-4 py-3 text-slate-600">
                        {discountValue} {discountType === "percentage" ? "%" : ""}
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant={row.status === "active" ? "success" : "muted"}>
                          {row.status === "active" ? common("active") : row.status === "inactive" ? common("inactive") : row.status || "—"}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{row.expiry_date || "—"}</td>
                      <td className="px-4 py-3 text-slate-600">{row.statistics?.num_of_usage ?? "—"}</td>
                      <td className="px-4 py-3">
                        <div className="flex gap-1">
                          <Button size="sm" variant="ghost" onClick={() => void editPromotion(row)} aria-label={t("edit")}>
                            <Pencil className="size-4" />
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => void toggleStatus(row)} aria-label={t("toggleStatus")}>
                            <Power className="size-4" />
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => void remove(row)} aria-label={t("delete")}>
                            <Trash2 className="size-4" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <p className="text-xs leading-5 text-slate-500">{t("scopeNote")}</p>
    </div>
  );
}
