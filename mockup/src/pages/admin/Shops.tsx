import { Check, MapPin, Phone, X } from "lucide-react";
import { useSuspenseQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { q, useChange, useErrorText } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { fmt } from "@/lib/format";
import { dateTimeOf } from "@/lib/time";

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2 align-top";

export default function Shops() {
  const errorText = useErrorText();
  const { data: shops } = useSuspenseQuery(q.shops());
  const decide = useChange(({ id, approve }: { id: string; approve: boolean }) => api.decideShop(id, approve));
  const pending = shops.filter((s) => s.status === "pending");
  const others = shops.filter((s) => s.status !== "pending");

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Shops" sub="Approve new shops after a phone call and a short visit. Only approved shops can take drop-offs." />

      <Card className="mb-3.5">
        <CardHeader>
          <CardTitle>Waiting for approval</CardTitle>
          <Badge variant={pending.length ? "warning" : "default"}>{pending.length}</Badge>
        </CardHeader>
        {decide.error && <p className="mb-2 text-sm font-semibold text-danger" role="alert">{errorText(decide.error)}</p>}
        {pending.length === 0 && <p className="text-sm text-muted-foreground">No applications waiting.</p>}
        <div className="grid gap-3 md:grid-cols-2">
          {pending.map((s) => (
            <div key={s.id} className="rounded-xl border p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <b className="text-lg">{s.name}</b>
                  <p className="text-sm text-muted-foreground">
                    {s.owner_name} · applied {dateTimeOf(s.applied_at)}
                  </p>
                </div>
                <span className="font-mono text-xs text-muted-foreground">{s.code}</span>
              </div>
              <p className="mt-2 flex items-center gap-1.5 text-sm">
                <Phone className="size-3.5 text-muted-foreground" /> {s.phone}
              </p>
              <p className="mt-1 flex items-center gap-1.5 text-sm">
                <MapPin className="size-3.5 text-muted-foreground" /> {s.address}, {s.thana} · {s.lat.toFixed(4)}, {s.lng.toFixed(4)}
              </p>
              <div className="mt-3 flex gap-2">
                <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate({ id: s.id, approve: true })}>
                  <Check /> Approve
                </Button>
                <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => decide.mutate({ id: s.id, approve: false })}>
                  <X /> Reject
                </Button>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <CardTitle className="mb-2">All shops</CardTitle>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Shop</th>
                <th className={th}>Owner · phone</th>
                <th className={th}>Thana</th>
                <th className={`${th} text-right`}>Bin</th>
                <th className={`${th} text-right`}>In the bin</th>
                <th className={th}>Status</th>
              </tr>
            </thead>
            <tbody>
              {others.map((s) => (
                <tr key={s.id}>
                  <td className={td}>
                    <b>{s.name}</b>
                    <small className="block font-mono text-muted-foreground">{s.code}</small>
                  </td>
                  <td className={td}>
                    {s.owner_name}
                    <small className="block text-muted-foreground">{s.phone}</small>
                  </td>
                  <td className={td}>{s.thana}</td>
                  <td className={`${td} text-right`}>{Math.round(Number(s.bin_fill_pct))}%</td>
                  <td className={`${td} text-right tabular-nums`}>{fmt(Number(s.bin_current_kg), 1)} kg</td>
                  <td className={td}>
                    <Badge variant={s.status === "approved" ? "success" : "danger"}>{s.status}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </Page>
  );
}
