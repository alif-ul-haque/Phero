import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSuspenseQuery } from "@tanstack/react-query";
import { Check, MapPin, Phone, X } from "lucide-react";
import { useApi } from "@/api";
import { errorText } from "@/api/messages";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { dateTimeOf } from "@/lib/dropoff";
import { fmt } from "@/lib/format";

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2 align-top";

export default function Shops() {
  const { t } = useTranslation();
  const api = useApi();
  const local = api.mode === "local";
  const shops = useSuspenseQuery({ queryKey: ["shops"], queryFn: () => api.shops.list() }).data;
  // Paid kg per shop from the Round-1 ledger; the API's drop-off list is paged, so api mode leaves it out
  const dropoffs = useSuspenseQuery({ queryKey: ["dropoffs", "all-shops"], queryFn: () => (local ? api.dropoffs.list() : Promise.resolve([])) }).data;
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const pending = shops.filter((s) => s.status === "pending");
  const others = shops.filter((s) => s.status !== "pending");
  const kgOf = (id: string) => dropoffs.filter((d) => d.shopId === id && d.status === "paid").reduce((s, d) => s + d.kg, 0);

  async function decide(id: string, decision: "approve" | "reject") {
    setBusy(id);
    setError("");
    try {
      await api.shops.decide(id, decision);
    } catch (e) {
      setError(errorText(t, e));
    } finally {
      setBusy("");
    }
  }

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Shops" sub="Approve new shops after a phone call and a short visit. Only approved shops can take drop-offs." />

      <Card className="mb-3.5">
        <CardHeader>
          <CardTitle>Waiting for approval</CardTitle>
          <Badge variant={pending.length ? "warning" : "default"}>{pending.length}</Badge>
        </CardHeader>
        {pending.length === 0 && <p className="text-sm text-muted-foreground">No applications waiting.</p>}
        {error && (
          <p role="alert" className="mb-2 text-sm font-semibold text-danger">
            {error}
          </p>
        )}
        <div className="grid gap-3 md:grid-cols-2">
          {pending.map((s) => (
            <div key={s.id} className="rounded-xl border p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <b className="text-lg">{s.name}</b>
                  <p className="text-sm text-muted-foreground">
                    {s.owner} · applied {dateTimeOf(s.appliedAt)}
                  </p>
                </div>
                <span className="font-mono text-xs text-muted-foreground">{s.code ?? s.id}</span>
              </div>
              <p className="mt-2 flex items-center gap-1.5 text-sm">
                <Phone className="size-3.5 text-muted-foreground" /> {s.phone}
              </p>
              <p className="mt-1 flex items-center gap-1.5 text-sm">
                <MapPin className="size-3.5 text-muted-foreground" /> {s.address}, {s.thana} · {s.lat.toFixed(4)}, {s.lng.toFixed(4)}
              </p>
              <div className="mt-3 flex gap-2">
                <Button size="sm" disabled={busy === s.id} onClick={() => decide(s.id, "approve")}>
                  <Check /> Approve
                </Button>
                <Button size="sm" variant="outline" disabled={busy === s.id} onClick={() => decide(s.id, "reject")}>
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
                {local && <th className={`${th} text-right`}>Paid kg (ledger)</th>}
                <th className={th}>Status</th>
              </tr>
            </thead>
            <tbody>
              {others.map((s) => (
                <tr key={s.id}>
                  <td className={td}>
                    <b>{s.name}</b>
                    <small className="block font-mono text-muted-foreground">{s.code ?? s.id}</small>
                  </td>
                  <td className={td}>
                    {s.owner}
                    <small className="block text-muted-foreground">{s.phone}</small>
                  </td>
                  <td className={td}>{s.thana}</td>
                  <td className={`${td} text-right`}>{s.binFill}%</td>
                  {local && <td className={`${td} text-right tabular-nums`}>{fmt(kgOf(s.id), 2)}</td>}
                  <td className={td}>
                    <Badge variant={s.status === "approved" ? "success" : s.status === "suspended" ? "warning" : "danger"}>{s.status}</Badge>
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
