import { ChartColumn, FileText, IdCard, PackagePlus, ScrollText } from "lucide-react";
import { useAuth } from "@/state/auth";
import { useStore } from "@/state/store";
import { ConsoleShell, ShopShell, type NavItem } from "./RoleShells";

const SHOP_NAV: NavItem[] = [
  { to: "/shop", label: "shop.title", Icon: PackagePlus, end: true },
  { to: "/shop/passport", label: "pp.eyebrow", Icon: IdCard },
];

const BRAND_NAV: NavItem[] = [
  { to: "/brand", label: "Dashboard", Icon: ChartColumn, end: true },
  { to: "/brand/report", label: "EPR report", Icon: FileText },
];

const ADMIN_NAV: NavItem[] = [{ to: "/admin", label: "Ledger", Icon: ScrollText, end: true }];

export function ShopArea() {
  const { session } = useAuth();
  const { shopById } = useStore();
  return <ShopShell nav={SHOP_NAV} title={shopById(session!.id)?.name ?? ""} />;
}

export function BrandArea() {
  const { session } = useAuth();
  return <ConsoleShell nav={BRAND_NAV} who={session!.name} badge="Brand / PRO" />;
}

export function AdminArea() {
  const { session } = useAuth();
  return <ConsoleShell nav={ADMIN_NAV} who={session!.name} badge="Admin" />;
}
