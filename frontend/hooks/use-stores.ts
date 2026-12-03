"use client";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/providers/auth-provider";

export type StoreSummary = {
  id: string;
  name: string;
  salla_store_id: string | null;
  domain: string | null;
  currency_code: string;
  is_active: boolean;
  connected?: boolean;
  connection_status?: string;
};

export function useStores() {
  const { apiFetch } = useAuth();
  const [stores, setStores] = useState<StoreSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setIsLoading(true);
    setError("");
    try {
      const response = await apiFetch("/stores", { cache: "no-store" });
      if (!response.ok) throw new Error("Unable to load stores (" + response.status + ")");
      const storeList = (await response.json()) as StoreSummary[];
      const enriched = await Promise.all(storeList.map(async (store) => {
        try {
          const result = await apiFetch("/stores/" + store.id + "/connection", { cache: "no-store" });
          if (!result.ok) return store;
          const connection = (await result.json()) as { connected?: boolean; status?: string };
          return { ...store, connected: Boolean(connection.connected), connection_status: connection.status || "unknown" };
        } catch {
          return store;
        }
      }));
      setStores(enriched);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load stores");
      setStores([]);
    } finally {
      setIsLoading(false);
    }
  }, [apiFetch]);

  useEffect(() => { void refresh(); }, [refresh]);
  return { stores, isLoading, error, refresh };
}
