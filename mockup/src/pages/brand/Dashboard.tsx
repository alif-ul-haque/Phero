import { Link } from "react-router";
import { useMutation, useSuspenseQuery } from "@tanstack/react-query";
import { Download, FileText, Link2 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { api, type PartnerShop } from "@/api";
import { q, useErrorText } from "@/api/hooks";
import { AskEpr } from "@/components/AskEpr";
import { Page } from "@/components/layout/Page";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { download } from "@/lib/download";
import { fmt, weight } from "@/lib/format";
import { CATEGORIES, yearElapsed, yearName } from "@/lib/plastic";
import { BrandPage, PACKS, useBrandData } from "./common";

/* Brand / PRO dashboard (English, B2B). */

function Kpi({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <Card className="px-4 py-3.5">
      <small className="block text-sm font-semibold">{label}</small>
      <b className="block text-[1.7rem] tracking-tight text-primary-dark">{value}</b>
      <span className="text-[13px] text-muted-foreground">{sub}</span>
    </Card>
  );
}

function ShopMap({ shops }: { shops: PartnerShop[] }) {
  const most = Math.max(...shops.map((s) => Number(s.collected_kg)), 1);
  return (
    <MapContainer bounds={shops.map((s) => [s.lat, s.lng] as [number, number])} boundsOptions={{ padding: [30, 30] }} scrollWheelZoom={false} className="z-0 h-80 overflow-hidden rounded-[10px] border">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {shops.map((s) => (
        <CircleMarker
          key={s.id}
          center={[s.lat, s.lng]}
          radius={5 + 9 * Math.sqrt(Number(s.collected_kg) / most)}
          pathOptions={{ color: "#fff", weight: 2, fillColor: "#0f7b5f", fillOpacity: 0.85 }}
        >
          <Popup>
            <strong>{s.name}</strong>
            <br />
            {s.thana}
            <br />
            {weight(s.collected_kg)} of your packaging
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";
const td = "border-b px-2 py-2 align-top";

function Dashboard() {
  const d = useBrandData();
  const errorText = useErrorText();
  const { data: trend } = useSuspenseQuery(q.trend());
  const csv = useMutation({ mutationFn: () => api.report("csv"), onSuccess: download });
  const elapsed = yearElapsed();
  const main = d.categories[0];
  const now = new Date().toISOString().slice(0, 7);
  const monthly = trend.map((m) => ({
    m: new Date(`${m.month}-01`).toLocaleDateString("en-GB", { month: "short" }) + (m.month === now ? "*" : ""),
    t: Number(m.collected_kg) / 1000,
  }));

  return (
    <Page>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Brand / PRO dashboard</p>
          <h1 className="mt-0.5 mb-1 text-[1.6rem] font-bold">{d.company}</h1>
          <p className="text-muted-foreground">
            EPR year {yearName(d.year)} · as of {d.updated}
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Button variant="outline" onClick={() => csv.mutate()} disabled={csv.isPending}>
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
      {csv.error && <p className="mb-3 text-sm font-semibold text-danger">{errorText(csv.error)}</p>}

      <div className="mb-3.5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi label="Collected this EPR year" value={weight(d.total)} sub="all categories, verified" />
        <Kpi
          label={CATEGORIES[main.category].en}
          value={`${fmt(Number(main.progress_pct), 1)}%`}
          sub={`of the target (${weight(main.collected_kg)} of ${weight(main.target_kg)})`}
        />
        <Kpi label="Verified drop-offs" value={fmt(d.dropoffs)} sub="with your packaging in them" />
        <Kpi label="Partner shops" value={fmt(d.shops.length)} sub={`${d.thanas.length} thanas in Dhaka`} />
      </div>

      <div className="grid gap-3.5 lg:grid-cols-3 [&>*]:min-w-0">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Collection vs target, by EPR category</CardTitle>
            <CardDescription>Dashed line = {fmt(elapsed, 1)}% of the EPR year gone</CardDescription>
          </CardHeader>
          {d.categories.map((c) => {
            const { en, desc, colour } = CATEGORIES[c.category];
            const pct = Number(c.progress_pct);
            return (
              <div key={c.category} className="border-b py-3 last:border-b-0">
                <div className="flex items-baseline justify-between gap-3">
                  <div>
                    <strong>{en}</strong> <small className="text-muted-foreground">{desc}</small>
                  </div>
                  <div className="text-right tabular-nums">
                    <b>{weight(c.collected_kg)}</b> <small className="text-muted-foreground">of {weight(c.target_kg)}</small>
                  </div>
                </div>
                <Progress value={pct} color={colour} marker={elapsed} className="my-2" />
                <div className="flex items-center justify-between gap-3 text-[13px]">
                  <span className="text-muted-foreground">
                    {fmt(pct, 1)}% of the {Number(c.collect_target_pct)}% collection target · placed on market {weight(c.placed_on_market_kg)}
                  </span>
                  <Badge variant={pct < elapsed ? "warning" : "success"}>{pct < elapsed ? "Behind pace" : pct >= 100 ? "Target reached" : "On pace"}</Badge>
                </div>
              </div>
            );
          })}
          {d.unattributed > 0 && (
            <p className="mt-2 text-[13px] text-muted-foreground">{weight(d.unattributed)} more was collected without a brand that we could read. We bill nobody for it.</p>
          )}
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Collected per month (t)</CardTitle>
            <CardDescription>*this month so far</CardDescription>
          </CardHeader>
          <div className="h-60 lg:h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthly} margin={{ top: 4, right: 4, bottom: 0, left: -18 }}>
                <CartesianGrid vertical={false} stroke="#eef3f0" />
                <XAxis dataKey="m" tickLine={false} axisLine={false} fontSize={12} />
                <YAxis tickLine={false} axisLine={false} fontSize={12} />
                <Tooltip formatter={(v) => [`${fmt(Number(v), 2)} t`, "Collected"]} contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Bar dataKey="t" fill="#0f7b5f" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Partner shops</CardTitle>
            <CardDescription>A bigger circle collected more of your packaging</CardDescription>
          </CardHeader>
          {d.shops.length > 0 && <ShopMap shops={d.shops} />}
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
              {d.thanas.map((t) => (
                <tr key={t.thana}>
                  <td className={td}>{t.thana}</td>
                  <td className={`${td} text-right`}>{t.shops}</td>
                  <td className={`${td} text-right tabular-nums`}>{weight(t.collected_kg)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <CardTitle className="mt-5 mb-2">End of life</CardTitle>
          <table className="w-full text-sm">
            <tbody>
              {d.routes.map(([name, kg]) => (
                <tr key={name}>
                  <td className={td}>{name}</td>
                  <td className={`${td} text-right whitespace-nowrap tabular-nums`}>{weight(kg)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Collected by SKU</CardTitle>
            <CardDescription>The split uses the weight of one empty pack from our weighing table</CardDescription>
          </CardHeader>
          <div className="max-h-[520px] overflow-auto">
            <table className="w-full text-sm">
              <thead>
                <tr>
                  <th className={th}>SKU</th>
                  <th className={th}>Pack</th>
                  <th className={th}>EPR category</th>
                  <th className={`${th} text-right`}>Items</th>
                  <th className={`${th} text-right`}>Collected</th>
                </tr>
              </thead>
              <tbody>
                {d.skus.map((s) => (
                  <tr key={s.sku_id}>
                    <td className={td}>{s.name}</td>
                    <td className={td}>{PACKS[s.pack_type]}</td>
                    <td className={td}>
                      <i className="mr-1.5 inline-block size-2.5 rounded-[3px]" style={{ background: CATEGORIES[s.epr_category].colour }} />
                      {CATEGORIES[s.epr_category].en}
                    </td>
                    <td className={`${td} text-right tabular-nums`}>{fmt(s.items)}</td>
                    <td className={`${td} text-right tabular-nums`}>{weight(s.kg)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <AskEpr />
      </div>
    </Page>
  );
}

export default function BrandDashboard() {
  return (
    <BrandPage>
      <Dashboard />
    </BrandPage>
  );
}
