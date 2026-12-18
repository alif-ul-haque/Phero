import { useState } from "react";
import { useSuspenseQuery } from "@tanstack/react-query";
import { CheckCheck, PackageCheck, Route } from "lucide-react";
import { CircleMarker, Polyline, Tooltip } from "react-leaflet";
import { api, type PickupRoute, type PickupStop } from "@/api";
import { q, useChange, useErrorText } from "@/api/hooks";
import { CityMap } from "@/components/CityMap";
import { Page } from "@/components/layout/Page";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { fmt } from "@/lib/format";
import { PACKS } from "@/lib/plastic";
import { dateTimeOf } from "@/lib/time";

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2.5 align-middle";
const kilos = (kg: string | null | undefined) => `${fmt(Number(kg), 1)} kg`;

function RouteMap({ stops }: { stops: PickupStop[] }) {
  return (
    <CityMap points={stops}>
      <Polyline positions={stops.map((s) => [s.lat, s.lng] as [number, number])} pathOptions={{ color: "#0f7b5f", weight: 3, dashArray: "6 6" }} />
      {stops.map((s) => (
        <CircleMarker key={s.id} center={[s.lat, s.lng]} radius={9} pathOptions={{ color: "#fff", weight: 2, fillColor: s.picked_at ? "#64748b" : "#0f7b5f", fillOpacity: 1 }}>
          <Tooltip permanent direction="right" offset={[8, 0]}>
            {s.stop_order}. {s.shop_name}
          </Tooltip>
        </CircleMarker>
      ))}
    </CityMap>
  );
}

/** What has to happen next at one stop: weigh and collect the bag, then bring it somewhere. */
function StopAction({ stop, route }: { stop: PickupStop; route: PickupRoute }) {
  const errorText = useErrorText();
  const options = route.stream_destinations;
  const [kg, setKg] = useState(Number(stop.planned_kg).toFixed(1));
  const [pack, setPack] = useState((options.find((o) => o.pack_type === "multilayer") ?? options[0])?.pack_type);
  const collect = useChange(() => api.collectStop(stop.id, Number(kg).toFixed(3)));
  const deliver = useChange(() => api.deliverStop(stop.id, options.find((o) => o.pack_type === pack)!));
  const error = collect.error ?? deliver.error;

  if (stop.delivered_at) {
    const to = options.find((o) => o.destination_id === stop.destination_id);
    return (
      <span className="text-sm">
        <Badge variant="success">Delivered</Badge> {kilos(stop.collected_kg)} to {to?.destination_name ?? "the partner"}
      </span>
    );
  }
  return (
    <form
      className="flex flex-wrap items-center justify-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        (stop.picked_at ? deliver : collect).mutate(undefined);
      }}
    >
      {stop.picked_at ? (
        <>
          <span className="text-sm">{kilos(stop.collected_kg)} of</span>
          <select aria-label="Mostly" value={pack} onChange={(e) => setPack(e.target.value as typeof pack)} className="h-10 rounded-lg border bg-card px-2 text-sm">
            {options.map((o) => (
              <option key={o.pack_type} value={o.pack_type}>
                {PACKS[o.pack_type]} → {o.destination_name}
              </option>
            ))}
          </select>
          <Button size="sm" disabled={deliver.isPending || !pack} type="submit" data-testid="deliver">
            <PackageCheck /> Delivered
          </Button>
        </>
      ) : (
        <>
          <Input aria-label="Weight collected in kg" type="number" min="0.001" max="1000" step="0.001" required value={kg} onChange={(e) => setKg(e.target.value)} className="h-10 w-24 text-right text-sm" />
          <span className="text-sm">kg</span>
          <Button size="sm" disabled={collect.isPending} type="submit" data-testid="collect">
            <CheckCheck /> Picked up
          </Button>
        </>
      )}
      {error && <p className="w-full text-right text-sm text-danger">{errorText(error)}</p>}
    </form>
  );
}

function CurrentRoute({ route }: { route: PickupRoute }) {
  const total = route.pickups.reduce((sum, s) => sum + Number(s.collected_kg ?? s.planned_kg), 0);
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr] [&>*]:min-w-0">
      <div>
        <RouteMap stops={route.pickups} />
        <p className="mt-2 text-[13px] text-muted-foreground">
          {route.vehicle_name} · {route.pickups.length} stops · {fmt(total, 1)} kg · {fmt(Number(route.distance_km), 1)} km in straight lines, from the depot and back · planned in {route.solve_ms} ms
        </p>
      </div>
      <div>
        <ol>
          {route.pickups.map((s) => (
            <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 border-b py-3" data-testid="stop">
              <span>
                <b>
                  {s.stop_order}. {s.shop_name}
                </b>
                <small className="block text-muted-foreground">
                  {s.thana} · about {kilos(s.planned_kg)} in the bin
                </small>
              </span>
              <StopAction stop={s} route={route} />
            </li>
          ))}
        </ol>
        <h3 className="mt-4 text-sm font-bold">Where the plastic goes</h3>
        <ul className="mt-1 text-sm">
          {route.stream_destinations.map((d) => (
            <li key={d.pack_type} className="py-0.5">
              <b>{PACKS[d.pack_type]}</b> → {d.destination_name} <span className="text-muted-foreground">({fmt(Number(d.distance_km), 1)} km)</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export default function Pickups() {
  const errorText = useErrorText();
  const { data } = useSuspenseQuery(q.bins());
  const { data: routes } = useSuspenseQuery(q.routes());
  const plan = useChange(() => api.planRoute());
  const bins = [...data].sort((a, b) => Number(b.projected_24h_fill_pct) - Number(a.projected_24h_fill_pct));
  const due = bins.filter((s) => s.due_for_pickup).length;
  const current = routes.find((r) => r.status !== "completed");
  const finished = routes.filter((r) => r.status === "completed");

  return (
    <Page>
      <PageHeader eyebrow="Admin" title="Pickups" sub="Which bins will be full within a day, from what each shop collected on the last days." />

      <Card className="mb-3.5">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Route className="size-5 text-primary" /> Van route
          </CardTitle>
          <CardDescription>{current ? "Every step is written to the ledger" : `${due} of ${bins.length} bins are due`}</CardDescription>
        </CardHeader>
        {current ? (
          <CurrentRoute route={current} />
        ) : (
          <>
            <p className="mb-3 text-sm text-muted-foreground">
              {due > 0 ? "Phero finds the shortest way past all bins that are due, and the best recycler for each kind of plastic." : "No bins are due. Come back when a bin is nearly full."}
            </p>
            <Button disabled={due === 0 || plan.isPending} onClick={() => plan.mutate(undefined)} data-testid="plan-route">
              <Route /> {plan.isPending ? "Planning…" : "Plan the route"}
            </Button>
            {plan.error && <p className="mt-2 text-sm text-danger">{errorText(plan.error)}</p>}
          </>
        )}
      </Card>

      <Card className="mb-3.5">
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
              </tr>
            </thead>
            <tbody>
              {bins.map((s) => {
                const fill = Number(s.fill_pct);
                const onRoute = current?.pickups.some((p) => p.shop_id === s.shop_id && !p.picked_at);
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
                    <td className={`${td} text-right tabular-nums`}>{kilos(s.bin_current_kg)}</td>
                    <td className={`${td} text-right tabular-nums`}>{kilos(s.ewma_daily_kg)}</td>
                    <td className={`${td} text-right tabular-nums`}>{Math.round(Number(s.projected_24h_fill_pct))}%</td>
                    <td className={td}>{onRoute ? <Badge variant="success">On the route</Badge> : s.due_for_pickup ? <Badge variant="danger">Due</Badge> : <Badge>OK</Badge>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {finished.length > 0 && (
        <Card>
          <CardTitle className="mb-2">Finished routes</CardTitle>
          <ul className="text-sm">
            {finished.map((r) => (
              <li key={r.id} className="border-b py-2 last:border-0">
                <b>{dateTimeOf(r.planned_at)}</b> · {r.pickups.map((p) => p.shop_name).join(" → ")} · {fmt(r.pickups.reduce((sum, p) => sum + Number(p.collected_kg), 0), 1)} kg
              </li>
            ))}
          </ul>
        </Card>
      )}
    </Page>
  );
}
