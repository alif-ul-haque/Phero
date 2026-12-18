import { Link } from "react-router";
import { useQueryClient, useSuspenseQueries } from "@tanstack/react-query";
import { ArrowRight, ClipboardCheck, Scale, Store, Truck } from "lucide-react";
import { api } from "@/api";
import { q } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { StatusTag } from "@/components/Ledger";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { fmt } from "@/lib/format";
import { dateTimeOf } from "@/lib/time";

export default function Overview() {
  const client = useQueryClient();
  const [{ data: now }, { data: shops }, { data: held }, { data: bins }, { data: latest }] = useSuspenseQueries({
    queries: [q.overview(), q.shops(), q.reviews(), q.bins(), q.dropoffs(undefined, 6)],
  });
  const pending = shops.filter((s) => s.status === "pending");
  const due = bins.filter((b) => b.due_for_pickup).length;

  const tiles = [
    { to: "/admin/shops", label: "Shops waiting for approval", value: now.pending_shops, Icon: Store, urgent: now.pending_shops > 0 },
    { to: "/admin/review", label: "Held drop-offs to review", value: now.held_reviews, Icon: ClipboardCheck, urgent: now.held_reviews > 0 },
    { to: "/admin/pickups", label: "Bins due for pickup", value: due, Icon: Truck, urgent: due > 0 },
    { to: "/admin/ledger", label: "kg verified today", value: fmt(Number(now.verified_kg_today), 2), Icon: Scale, urgent: false },
  ];

  return (
    <Page>
      <PageHeader
        eyebrow="Admin"
        title="Operations"
        sub={`${shops.filter((s) => s.status === "approved").length} active shops · ledger at entry ${fmt(now.latest_ledger?.seq ?? 0)} · ${now.payout_failures} failed payouts`}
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
            {held.map((d) => {
              const scale = d.checks.find((c) => c.code === "SCALE_MISMATCH" && c.result === "hold");
              return (
                <li key={d.id}>
                  <Link to={`/admin/review?id=${d.id}`} className="flex items-center gap-3 py-2.5 hover:text-primary">
                    <ClipboardCheck className="size-4 text-muted-foreground" />
                    <span className="flex-1">
                      Held: <b>{d.code}</b> · {d.shop.name} · {fmt(Number(d.typed_kg), 2)} kg typed
                      {scale && `, ${fmt(Number(scale.value), 2)} kg on the scale`}
                    </span>
                    <ArrowRight className="size-4" />
                  </Link>
                </li>
              );
            })}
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
          </ul>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Latest drop-offs</CardTitle>
            <Link to="/admin/ledger" className="text-sm font-semibold text-primary">
              Open ledger
            </Link>
          </CardHeader>
          <ul className="divide-y text-sm">
            {latest.map((d) => (
              <li key={d.id} className="flex items-center gap-3 py-2">
                <span className="flex-1">
                  <b>{d.code}</b> · {d.shop.name} · {fmt(Number(d.typed_kg), 2)} kg
                  <small className="block text-muted-foreground">{dateTimeOf(d.received_at)}</small>
                </span>
                <StatusTag status={d.status} />
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {api.local && (
        <p className="mt-6 text-right text-xs text-muted-foreground">
          <button
            type="button"
            className="hover:text-danger hover:underline"
            onClick={() => {
              if (!window.confirm("Reset all shops, collectors, drop-offs and accounts on this device to the pilot data?")) return;
              api.local!.reset();
              client.invalidateQueries();
            }}
          >
            Reset pilot data on this device
          </button>
        </p>
      )}
    </Page>
  );
}
