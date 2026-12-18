import { useSuspenseQuery } from "@tanstack/react-query";
import { CalendarPlus, CheckCheck, Route } from "lucide-react";
import { api } from "@/api";
import { q, useChange } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { fmt } from "@/lib/format";

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2.5 align-middle";

export default function Pickups() {
  const { data } = useSuspenseQuery(q.bins());
  const { data: booked } = useSuspenseQuery(q.booked());
  const { local } = api;
  const book = useChange(async (id: string) => local?.bookPickup(id));
  const done = useChange(async (id: string) => local?.pickupDone(id));
  const bins = [...data].sort((a, b) => Number(b.projected_24h_fill_pct) - Number(a.projected_24h_fill_pct));
  const route = bins.filter((s) => s.due_for_pickup || booked.includes(s.shop_id));

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Pickups" sub="Which bins will be full within a day, from what each shop collected on the last days." />

      <Card className="mb-3.5">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Route className="size-5 text-primary" /> Next van route
          </CardTitle>
          <CardDescription>{route.length} stops, the fullest bin first</CardDescription>
        </CardHeader>
        {route.length === 0 ? (
          <p className="text-sm text-muted-foreground">No bins are due.</p>
        ) : (
          <ol className="flex flex-wrap items-center gap-2 text-sm">
            <li className="rounded-full bg-muted px-3 py-1">Depot</li>
            {route.map((s, i) => (
              <li key={s.shop_id} className="flex items-center gap-2">
                <span className="text-muted-foreground">→</span>
                <span className="rounded-full bg-primary-soft px-3 py-1 font-semibold text-primary-dark">
                  {i + 1}. {s.shop_name} ({Math.round(Number(s.fill_pct))}%)
                </span>
              </li>
            ))}
          </ol>
        )}
      </Card>

      <Card>
        <CardTitle className="mb-2">Bins</CardTitle>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Shop</th>
                <th className={`${th} w-[30%]`}>Fill</th>
                <th className={`${th} text-right`}>In the bin</th>
                <th className={`${th} text-right`}>Per day</th>
                <th className={`${th} text-right`}>In 24 hours</th>
                <th className={th}>Status</th>
                {local && <th className={`${th} text-right`}>Action</th>}
              </tr>
            </thead>
            <tbody>
              {bins.map((s) => {
                const fill = Number(s.fill_pct);
                const isBooked = booked.includes(s.shop_id);
                return (
                  <tr key={s.shop_id}>
                    <td className={td}>
                      <b>{s.shop_name}</b>
                      <small className="block text-muted-foreground">{s.thana}</small>
                    </td>
                    <td className={td}>
                      <div className="flex items-center gap-2">
                        <Progress value={fill} color={fill > 85 ? "#d64545" : fill >= 60 ? "#f2a516" : "#0f7b5f"} className="flex-1" />
                        <span className="w-10 text-right tabular-nums">{Math.round(fill)}%</span>
                      </div>
                    </td>
                    <td className={`${td} text-right tabular-nums`}>{fmt(Number(s.bin_current_kg), 1)} kg</td>
                    <td className={`${td} text-right tabular-nums`}>{fmt(Number(s.ewma_daily_kg), 1)} kg</td>
                    <td className={`${td} text-right tabular-nums`}>{Math.round(Number(s.projected_24h_fill_pct))}%</td>
                    <td className={td}>{isBooked ? <Badge variant="success">Booked</Badge> : s.due_for_pickup ? <Badge variant="danger">Due</Badge> : <Badge>OK</Badge>}</td>
                    {local && (
                      <td className={`${td} text-right`}>
                        {isBooked ? (
                          <Button size="sm" onClick={() => done.mutate(s.shop_id)}>
                            <CheckCheck /> Mark picked up
                          </Button>
                        ) : (
                          <Button size="sm" variant="outline" disabled={fill === 0} onClick={() => book.mutate(s.shop_id)}>
                            <CalendarPlus /> Book van
                          </Button>
                        )}
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </Page>
  );
}
