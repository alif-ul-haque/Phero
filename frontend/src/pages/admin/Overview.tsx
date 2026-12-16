import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { useSuspenseQueries } from "@tanstack/react-query";
import { ArrowRight, Building2, ClipboardCheck, Store, Truck } from "lucide-react";
import { useApi } from "@/api";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { STATUS_VARIANT } from "@/components/Ledger";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { reasonKey } from "@/lib/agent";
import { dateTimeOf, isToday } from "@/lib/dropoff";
import { fmt } from "@/lib/format";

export const needsPickup = (s: { status: string; binFill: number; pickupBooked: boolean }) =>
  s.status === "approved" && (s.binFill > 85 || s.pickupBooked);

export default function Overview() {
  const { t } = useTranslation();
  const api = useApi();
  const local = api.mode === "local";
  const [{ data: shops }, { data: held }, { data: dropoffs }, { data: brands }] = useSuspenseQueries({
    queries: [
      { queryKey: ["shops"], queryFn: () => api.shops.list() },
      { queryKey: ["reviews"], queryFn: () => api.reviews.queue() },
      { queryKey: ["dropoffs"], queryFn: () => api.dropoffs.list() },
      { queryKey: ["brands"], queryFn: () => api.brands.list() },
    ],
  });
  const pending = shops.filter((s) => s.status === "pending");
  const bins = shops.filter(needsPickup);
  const today = dropoffs.filter((d) => isToday(d.at));
  const todayKg = today.filter((d) => d.status === "paid").reduce((s, d) => s + d.kg, 0);

  const tiles = [
    { to: "/admin/shops", label: "Shops waiting for approval", value: pending.length, Icon: Store, urgent: pending.length > 0 },
    { to: "/admin/review", label: "Held drop-offs to review", value: held.length, Icon: ClipboardCheck, urgent: held.length > 0 },
    { to: "/admin/pickups", label: "Bins due for pickup", value: bins.length, Icon: Truck, urgent: bins.length > 0 },
    // the API cannot list brand accounts yet, so api mode shows no count
    { to: "/admin/brands", label: "Brand / PRO accounts", value: local ? brands.length : "—", Icon: Building2, urgent: false },
  ];

  return (
    <Page>
      <PageHeader
        eyebrow="Admin"
        title="Operations"
        sub={`Today: ${today.length} drop-offs · ${fmt(todayKg, 2)} kg paid · ${shops.filter((s) => s.status === "approved").length} active shops`}
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {tiles.map(({ to, label, value, Icon, urgent }) => (
          <Link key={to} to={to}>
            <Card className="h-full px-4 py-3.5 transition hover:border-primary">
              <div className="flex items-center justify-between">
                <Icon className="size-5 text-primary" />
                {urgent && <span className="size-2.5 rounded-full bg-warning" />}
              </div>
              <b className="mt-2 block text-[1.9rem] leading-tight tracking-tight">{value}</b>
              <span className="text-sm text-muted-foreground">{label}</span>
            </Card>
          </Link>
        ))}
      </div>

      <div className="mt-3.5 grid gap-3.5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Needs a decision</CardTitle>
          </CardHeader>
          {pending.length + held.length === 0 && <p className="text-sm text-muted-foreground">Nothing waiting.</p>}
          <ul className="divide-y">
            {pending.map((s) => (
              <li key={s.id}>
                <Link to="/admin/shops" className="flex items-center gap-3 py-2.5 hover:text-primary">
                  <Store className="size-4 text-muted-foreground" />
                  <span className="flex-1">
                    New shop: <b>{s.name}</b> · {s.thana}
                  </span>
                  <ArrowRight className="size-4" />
                </Link>
              </li>
            ))}
            {held.map((d) => (
              <li key={d.id}>
                <Link to={`/admin/review?id=${d.id}`} className="flex items-center gap-3 py-2.5 hover:text-primary">
                  <ClipboardCheck className="size-4 text-muted-foreground" />
                  <span className="flex-1">
                    Held: <b>{d.code ?? d.id}</b> · {d.shopName} ·{" "}
                    {d.evidence ? (d.reasons?.[0] ? t(reasonKey(d.reasons[0])) : `${fmt(d.kg, 2)} kg typed`) : `${fmt(d.kg, 2)} kg typed, ${fmt(d.ocr, 2)} kg on the scale`}
                  </span>
                  <ArrowRight className="size-4" />
                </Link>
              </li>
            ))}
          </ul>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Latest ledger entries</CardTitle>
            <Link to="/admin/ledger" className="text-sm font-semibold text-primary">
              Open ledger
            </Link>
          </CardHeader>
          <ul className="divide-y text-sm">
            {dropoffs.slice(0, 6).map((d) => (
              <li key={d.id} className="flex items-center gap-3 py-2">
                {d.seq > 0 && <span className="w-16 font-mono text-xs text-muted-foreground">#{d.seq}</span>}
                <span className="flex-1">
                  <b>{d.code ?? d.id}</b> · {d.shopName} · {fmt(d.kg, 2)} kg
                  <small className="block text-muted-foreground">{dateTimeOf(d.at)}</small>
                </span>
                <Badge variant={STATUS_VARIANT[d.status]}>{d.status}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {local && (
      <p className="mt-6 text-right text-xs text-muted-foreground">
        <button
          type="button"
          className="hover:text-danger hover:underline"
          onClick={() => window.confirm("Reset all shops, collectors, drop-offs and accounts on this device to the pilot data?") && void api.resetDemoData()}
        >
          Reset pilot data on this device
        </button>
      </p>
      )}
    </Page>
  );
}
