import { Building2, ChartColumn, ClipboardCheck, FileText, House, LayoutDashboard, Link2, PackagePlus, ScrollText, Store, Truck, Users, Wallet } from "lucide-react";
import { useAuth } from "@/state/auth";
import { useStore } from "@/state/store";
import { ConsoleShell, ShopShell, type NavItem } from "./RoleShells";

const SHOP_NAV: NavItem[] = [
  { to: "/shop", label: "snav.home", Icon: House, end: true },
  { to: "/shop/new", label: "snav.new", Icon: PackagePlus },
  { to: "/shop/collectors", label: "snav.collectors", Icon: Users },
  { to: "/shop/earnings", label: "snav.earnings", Icon: Wallet },
];

const BRAND_NAV: NavItem[] = [
  { to: "/brand", label: "Dashboard", Icon: ChartColumn, end: true },
  { to: "/brand/report", label: "EPR report", Icon: FileText },
  { to: "/brand/share", label: "Audit links", Icon: Link2 },
];

const ADMIN_NAV: NavItem[] = [
  { to: "/admin", label: "Overview", Icon: LayoutDashboard, end: true },
  { to: "/admin/shops", label: "Shops", Icon: Store },
  { to: "/admin/review", label: "Review queue", Icon: ClipboardCheck },
  { to: "/admin/pickups", label: "Pickups", Icon: Truck },
  { to: "/admin/brands", label: "Brand accounts", Icon: Building2 },
  { to: "/admin/ledger", label: "Ledger", Icon: ScrollText },
];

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
