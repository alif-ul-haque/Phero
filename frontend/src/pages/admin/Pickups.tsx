import { CalendarPlus, CheckCheck, Route } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useStore } from "@/state/store";

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2.5 align-middle";
const BIN_KG = 12; // a full 50 L bin of mixed film and sachets weighs about 12 kg

export default function Pickups() {
  const store = useStore();
  const shops = store.shops.filter((s) => s.status === "approved").sort((a, b) => b.binFill - a.binFill);
  const route = shops.filter((s) => s.pickupBooked || s.binFill > 85);

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Pickups" sub="Bins above 85% are due. Book them onto the van route, then mark each pickup done when the van leaves the shop." />

      <Card className="mb-3.5">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Route className="size-5 text-primary" /> Today's van route R-07
          </CardTitle>
          <CardDescription>{route.length} stops · then Recycler A (film) and Partner B (multilayer)</CardDescription>
        </CardHeader>
        {route.length === 0 ? (
          <p className="text-sm text-muted-foreground">No bins are due.</p>
        ) : (
          <ol className="flex flex-wrap items-center gap-2 text-sm">
            <li className="rounded-full bg-muted px-3 py-1">Depot</li>
            {route.map((s, i) => (
              <li key={s.id} className="flex items-center gap-2">
                <span className="text-muted-foreground">→</span>
                <span className="rounded-full bg-primary-soft px-3 py-1 font-semibold text-primary-dark">
                  {i + 1}. {s.name} ({s.binFill}%)
                </span>
              </li>
            ))}
            <li className="flex items-center gap-2">
              <span className="text-muted-foreground">→</span>
              <span className="rounded-full bg-muted px-3 py-1">Recycler A · Partner B</span>
            </li>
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
                <th className={`${th} w-[34%]`}>Fill</th>
                <th className={`${th} text-right`}>≈ kg in bin</th>
                <th className={th}>Status</th>
                <th className={`${th} text-right`}>Action</th>
              </tr>
            </thead>
            <tbody>
              {shops.map((s) => {
                const due = s.binFill > 85;
                return (
                  <tr key={s.id}>
                    <td className={td}>
                      <b>{s.name}</b>
                      <small className="block text-muted-foreground">{s.thana}</small>
                    </td>
                    <td className={td}>
                      <div className="flex items-center gap-2">
                        <Progress value={s.binFill} color={due ? "#d64545" : s.binFill >= 60 ? "#f2a516" : "#0f7b5f"} className="flex-1" />
                        <span className="w-10 text-right tabular-nums">{s.binFill}%</span>
                      </div>
                    </td>
                    <td className={`${td} text-right tabular-nums`}>{((s.binFill / 100) * BIN_KG).toFixed(1)}</td>
                    <td className={td}>
                      {s.pickupBooked ? <Badge variant="success">Booked</Badge> : due ? <Badge variant="danger">Due</Badge> : <Badge>OK</Badge>}
                    </td>
                    <td className={`${td} text-right`}>
                      {s.pickupBooked ? (
                        <Button size="sm" onClick={() => store.markPickupDone(s.id)}>
                          <CheckCheck /> Mark picked up
                        </Button>
                      ) : (
                        <Button size="sm" variant="outline" disabled={s.binFill === 0} onClick={() => store.bookPickup(s.id)}>
                          <CalendarPlus /> Book van
                        </Button>
                      )}
                    </td>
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
