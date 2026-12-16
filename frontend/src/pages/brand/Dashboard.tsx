import { Link } from "react-router";
import { Download, FileText, Link2 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { Page } from "@/components/layout/Page";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Cite } from "@/components/Cite";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { DATA } from "@/data/sample";
import { CAT_COLORS, YEAR_ELAPSED, pctOfTarget, targetT, totalCollected } from "@/lib/epr";
import { fmt } from "@/lib/format";
import { Onboarding, useBrand } from "./common";

/* Brand / PRO dashboard (English, B2B). */

const C = DATA.company;

const binColor = (fill: number) => (fill > 85 ? "#d64545" : fill >= 60 ? "#f2a516" : "#0f7b5f");

function downloadCsv() {
  const rows: (string | number)[][] = [["category", "placed_on_market_t", "target_pct", "target_t", "collected_t", "pct_of_target"]];
  C.categories.forEach((c) => rows.push([c.key, c.placedT, C.targetPct, targetT(c).toFixed(2), c.collectedT.toFixed(2), pctOfTarget(c).toFixed(1)]));
  rows.push([], ["sku", "pack", "category", "unit_g", "collected_t"]);
  C.skus.forEach((s) => rows.push([s.sku, s.pack, s.cat, s.unitG, s.t.toFixed(2)]));
  const blob = new Blob([rows.map((r) => r.join(",")).join("\n")], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "phero-epr-progress.csv";
  a.click();
  URL.revokeObjectURL(a.href);
}

function Kpi({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <Card className="px-4 py-3.5">
      <small className="block text-sm font-semibold">{label}</small>
      <b className="block text-[1.7rem] tracking-tight text-primary-dark">{value}</b>
      <span className="text-[13px] text-muted-foreground">{sub}</span>
    </Card>
  );
}

function ShopMap() {
  return (
    <MapContainer
      bounds={DATA.shops.map((s) => [s.lat, s.lng] as [number, number])}
      boundsOptions={{ padding: [30, 30] }}
      scrollWheelZoom={false}
      className="z-0 h-80 overflow-hidden rounded-[10px] border"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {DATA.shops.map((s) => (
        <CircleMarker
          key={s.name}
          center={[s.lat, s.lng]}
          radius={6 + s.kg / 12}
          pathOptions={{ color: "#fff", weight: 2, fillColor: binColor(s.fill), fillOpacity: 0.9 }}
        >
          <Popup>
            <strong>{s.name}</strong>
            <br />
            {s.thana}
            <br />
            Bin {s.fill}% full · {s.kg} kg this month
            {s.fill > 85 && (
              <>
                <br />
                <b style={{ color: "#d64545" }}>Pickup due</b>
              </>
            )}
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2 align-top";

export default function BrandDashboard() {
  const brand = useBrand();
  if (!brand.hasData) return <Onboarding company={brand.company} />;
  const flex = C.categories[0];
  const monthly = C.monthly.map((m) => ({ ...m }));

  return (
    <Page>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Brand / PRO dashboard · {C.pro}</p>
          <h1 className="mt-0.5 mb-1 text-[1.6rem] font-bold">{C.name}</h1>
          <p className="text-muted-foreground">EPR year {C.year} · as of {C.asOf}</p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Button variant="outline" onClick={downloadCsv}>
            <Download /> Export CSV
          </Button>
          <Link to="/brand/share" className={buttonVariants({ variant: "outline" })}>
            <Link2 /> Share audit link
          </Link>
          <Link to="/brand/report" className={buttonVariants()}>
            <FileText /> Open EPR report
          </Link>
        </div>
      </div>

      <div className="mb-3.5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi label="Collected this EPR year" value={`${fmt(totalCollected(), 2)} t`} sub="all categories, verified" />
        <Kpi
          label="Flexible packaging"
          value={`${fmt(pctOfTarget(flex), 1)}%`}
          sub={`of the ${C.targetPct}% target (${fmt(flex.collectedT, 2)} of ${fmt(targetT(flex), 1)} t)`}
        />
        <Kpi label="Verified drop-offs" value={fmt(C.evidence.dropoffs)} sub={`${C.evidence.pickers} pickers paid`} />
        <Kpi label="Partner shops" value={String(C.evidence.shops)} sub={`${C.thanas.length} thanas in Dhaka`} />
      </div>

      <div className="grid gap-3.5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Collection vs target, by EPR category</CardTitle>
            <CardDescription>Dashed line = {YEAR_ELAPSED}% of the EPR year gone</CardDescription>
          </CardHeader>
          {C.categories.map((c) => {
            const pct = pctOfTarget(c);
            const behind = pct < YEAR_ELAPSED;
            return (
              <div key={c.key} className="border-b py-3 last:border-b-0">
                <div className="flex items-baseline justify-between gap-3">
                  <div>
                    <strong>{c.key}</strong> <small className="text-muted-foreground">{c.desc}</small>
                  </div>
                  <div className="text-right tabular-nums">
                    <b>{fmt(c.collectedT, 2)} t</b> <small className="text-muted-foreground">of {fmt(targetT(c), 1)} t</small>
                  </div>
                </div>
                <Progress value={pct} color={CAT_COLORS[c.key]} marker={YEAR_ELAPSED} className="my-2" />
                <div className="flex items-center justify-between gap-3 text-[13px]">
                  <span className="text-muted-foreground">
                    {fmt(pct, 1)}% of the {C.targetPct}% collection target · placed on market {fmt(c.placedT)} t
                  </span>
                  <Badge variant={behind ? "warning" : "success"}>{behind ? "Behind pace" : "On pace"}</Badge>
                </div>
              </div>
            );
          })}
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Collected per month (t)</CardTitle>
            <CardDescription>*Dec to date</CardDescription>
          </CardHeader>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthly} margin={{ top: 4, right: 4, bottom: 0, left: -18 }}>
                <CartesianGrid vertical={false} stroke="#eef3f0" />
                <XAxis dataKey="m" tickLine={false} axisLine={false} fontSize={12} />
                <YAxis tickLine={false} axisLine={false} fontSize={12} />
                <Tooltip formatter={(v) => `${fmt(Number(v), 2)} t`} contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Legend iconType="square" iconSize={9} wrapperStyle={{ fontSize: 12 }} />
                {C.categories.map((c, i) => (
                  <Bar key={c.key} dataKey={c.key} stackId="t" fill={CAT_COLORS[c.key]} radius={i === C.categories.length - 1 ? [5, 5, 0, 0] : 0} />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Partner shops</CardTitle>
            <CardDescription>Circle size = kg this month · colour = bin fill</CardDescription>
          </CardHeader>
          <ShopMap />
          <div className="mt-2.5 flex flex-wrap gap-3 text-[13px] text-muted-foreground">
            {[
              ["#0f7b5f", "Bin < 60%"],
              ["#f2a516", "60–85%"],
              ["#d64545", "> 85%: pickup due"],
            ].map(([c, l]) => (
              <span key={l} className="inline-flex items-center gap-1.5">
                <i className="inline-block size-2.5 rounded-full" style={{ background: c }} /> {l}
              </span>
            ))}
          </div>
        </Card>

        <Card>
          <CardTitle className="mb-2">By thana</CardTitle>
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Thana</th>
                <th className={`${th} text-right`}>Shops</th>
                <th className={`${th} text-right`}>Collected</th>
              </tr>
            </thead>
            <tbody>
              {C.thanas.map((t) => (
                <tr key={t.name}>
                  <td className={td}>{t.name}</td>
                  <td className={`${td} text-right`}>{t.shops}</td>
                  <td className={`${td} text-right tabular-nums`}>{fmt(t.t, 2)} t</td>
                </tr>
              ))}
            </tbody>
          </table>
          <CardTitle className="mt-5 mb-2">End of life</CardTitle>
          <table className="w-full text-sm">
            <tbody>
              {C.destinations.map((d) => (
                <tr key={d.name}>
                  <td className={td}>
                    {d.name}
                    <small className="block text-muted-foreground">{d.kind}</small>
                  </td>
                  <td className={`${td} text-right whitespace-nowrap tabular-nums`}>{fmt(d.t, 2)} t</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Collected by SKU</CardTitle>
            <CardDescription>Brand split uses each SKU's unit weight from our weighing table</CardDescription>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr>
                  <th className={th}>SKU</th>
                  <th className={th}>Pack</th>
                  <th className={th}>EPR category</th>
                  <th className={`${th} text-right`}>Unit (g)</th>
                  <th className={`${th} text-right`}>Collected</th>
                </tr>
              </thead>
              <tbody>
                {C.skus.map((s) => (
                  <tr key={s.sku}>
                    <td className={td}>{s.sku}</td>
                    <td className={td}>{s.pack}</td>
                    <td className={td}>
                      <i className="mr-1.5 inline-block size-2.5 rounded-[3px]" style={{ background: CAT_COLORS[s.cat] }} />
                      {s.cat}
                    </td>
                    <td className={`${td} text-right`}>{s.unitG}</td>
                    <td className={`${td} text-right tabular-nums`}>{fmt(s.t, 2)} t</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Ask the EPR agent</CardTitle>
            <Badge>Beta</Badge>
          </CardHeader>
          <div className="rounded-xl rounded-bl-sm bg-muted px-3 py-2.5 text-sm font-semibold">Do city-corporation collections count toward our target?</div>
          <div className="my-2 rounded-xl rounded-br-sm bg-primary-soft px-3 py-2.5 text-sm">
            No. Under the 2026 guidelines, plastic collected by city authorities does not count toward a producer's collection target{" "}
            <Cite>G-2</Cite>. Your {fmt(totalCollected(), 2)} t this year come from Phero shop drop-offs, so they are eligible.
          </div>
          <small className="text-[13px] text-muted-foreground">
            Answers come from the guideline text with the clause cited. Every number is checked against the ledger.
          </small>
        </Card>
      </div>
    </Page>
  );
}

