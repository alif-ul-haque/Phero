import { Navigate, Outlet } from "react-router";
import { useTranslation } from "react-i18next";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/state/auth";
import { normPhone } from "@/lib/hash";
import { useStore } from "@/state/store";
import type { DropoffStatus } from "@/state/types";

/** The signed-in shop and its drop-offs. */
export function useMyShop() {
  const { session } = useAuth();
  const store = useStore();
  const shop = store.shopById(session!.id)!;
  const dropoffs = store.dropoffs.filter((d) => d.shopId === shop.id);
  return { shop, dropoffs, store };
}

/** Collectors registered at this shop, plus anyone who has dropped off here. */
export function useShopCollectors() {
  const { shop, dropoffs, store } = useMyShop();
  const phones = new Set([...store.collectors.filter((c) => c.shopId === shop.id), ...dropoffs].map((x) => normPhone("phone" in x ? x.phone : x.collectorPhone)));
  return store.collectors.filter((c) => phones.has(normPhone(c.phone)));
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
