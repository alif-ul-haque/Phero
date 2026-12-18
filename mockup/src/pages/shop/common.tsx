import { Navigate, Outlet } from "react-router";
import { useTranslation } from "react-i18next";
import type { DropoffStatus, DropoffSummary } from "@/api";
import { useMyShop } from "@/api/hooks";
import { Badge } from "@/components/ui/badge";
import { STATUS_VARIANT } from "@/lib/status";

/** Only an approved shop can take drop-offs; a pending one sees its status on the home page. */
export function RequireApprovedShop() {
  return useMyShop().status === "approved" ? <Outlet /> : <Navigate to="/shop" replace />;
}

export function StatusBadge({ status }: { status: DropoffStatus }) {
  const { t } = useTranslation();
  return <Badge variant={STATUS_VARIANT[status]}>{t(`status.${status}`)}</Badge>;
}

export const isPaid = (d: DropoffSummary) => d.status === "paid";
export const sumKg = (list: DropoffSummary[]) => list.reduce((s, d) => s + Number(d.typed_kg), 0);
export const sumCommission = (list: DropoffSummary[]) => list.reduce((s, d) => s + Number(d.commission_bdt ?? 0), 0);
