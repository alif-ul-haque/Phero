import { Navigate, Outlet } from "react-router";
import { useTranslation } from "react-i18next";
import { useSuspenseQuery } from "@tanstack/react-query";
import { ApiError, useApi } from "@/api";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/state/auth";
import { normPhone } from "@/lib/hash";
import type { Collector, DropoffStatus } from "@/state/types";

/* Shop data through the PheroApi port (FE-03). The hooks suspend while loading (RouteOutlet shows
   the spinner) and throw to DataErrorBoundary on failure, so screens get plain values. */

/** Every drop-off this user may see: all of them in local mode, this shop's in api mode. Newest first. */
export function useAllDropoffs() {
  const api = useApi();
  return useSuspenseQuery({ queryKey: ["dropoffs"], queryFn: () => api.dropoffs.list() }).data;
}

/** Every collector this user may see. */
export function useAllCollectors() {
  const api = useApi();
  return useSuspenseQuery({ queryKey: ["collectors"], queryFn: () => api.collectors.list() }).data;
}

export const findCollector = (list: Collector[], phone: string) =>
  normPhone(phone).length === 11 ? list.find((c) => normPhone(c.phone) === normPhone(phone)) : undefined;

/** The signed-in shop and its drop-offs. */
export function useMyShop() {
  const { session } = useAuth();
  const api = useApi();
  const shop = useSuspenseQuery({ queryKey: ["shop", session!.id], queryFn: async () => (await api.shops.get(session!.id)) ?? null }).data;
  const all = useAllDropoffs();
  if (!shop) throw new ApiError("NOT_FOUND", "This shop was not found.", 404);
  return { shop, dropoffs: all.filter((d) => d.shopId === shop.id) };
}

/** Collectors registered at this shop, plus anyone who has dropped off here. */
export function useShopCollectors() {
  const { shop, dropoffs } = useMyShop();
  const collectors = useAllCollectors();
  const phones = new Set([...collectors.filter((c) => c.shopId === shop.id), ...dropoffs].map((x) => normPhone("phone" in x ? x.phone : x.collectorPhone)));
  return collectors.filter((c) => phones.has(normPhone(c.phone)));
}

/** Only an approved shop can take drop-offs; a pending one sees its status on the home page. */
export function RequireApprovedShop() {
  const { shop } = useMyShop();
  return shop.status === "approved" ? <Outlet /> : <Navigate to="/shop" replace />;
}

const VARIANT: Record<DropoffStatus, "success" | "warning" | "danger"> = {
  paid: "success",
  held: "warning",
  rejected: "danger",
  processing: "warning",
  retake: "warning",
  payout_failed: "danger",
};

export function StatusBadge({ status }: { status: DropoffStatus }) {
  const { t } = useTranslation();
  return <Badge variant={VARIANT[status]}>{t(`status.${status}`)}</Badge>;
}

/** "01712-344521" → "01712-••4521" */
export const maskPhone = (p: string) => {
  const d = p.replace(/\D/g, "");
  return d.length === 11 ? `${d.slice(0, 5)}-••${d.slice(7)}` : p;
};
