import { useState } from "react";
import { Navigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { BadgeCheck, Store } from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Page, PhoneFrame } from "@/components/layout/Page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DATA } from "@/data/sample";
import { useFormat } from "@/lib/format";
import { normPhone } from "@/lib/hash";
import { findCollector, maskPhone, useAllCollectors, useAllDropoffs } from "./common";

/* Picker Passport: a collector's verified 30-day income record, built from the ledger.
   The pilot collector Rokeya also carries her history from before this device's records. */

const PP = DATA.passport;
const DAY = 86_400_000;
const dayKey = (d: Date) => d.toDateString();

export default function Passport() {
  const { t, i18n } = useTranslation();
  const { num, taka, digits, bn } = useFormat();
  const { phone = "" } = useParams();
  const collectors = useAllCollectors();
  const dropoffs = useAllDropoffs();
  const [shared, setShared] = useState(false);
  const c = findCollector(collectors, phone);
  if (!c) return <Navigate to="/shop/collectors" replace />;

  const pilot = normPhone(c.phone) === normPhone(DATA.picker.phoneFull);
  const name = pilot && bn ? DATA.picker.nameBn : c.name;
  const locale = i18n.language === "bn" ? "bn-BD" : "en-GB";
  const fmtDay = (d: Date) => d.toLocaleDateString(locale, { day: "numeric", month: "short" });
  const today = new Date();
  const paid = dropoffs.filter((d) => normPhone(d.collectorPhone) === normPhone(c.phone) && d.status === "paid");

  // 30 days of income, oldest first
  const series = Array.from({ length: 30 }, (_, i) => {
    const date = new Date(today.getTime() - (29 - i) * DAY);
    const mine = paid.filter((d) => dayKey(new Date(d.at)) === dayKey(date));
    let tk = mine.reduce((s, d) => s + d.tk, 0);
    let kg = mine.reduce((s, d) => s + d.kg, 0);
    if (pilot && i < 29) {
      kg = PP.dailyKg[i];
      tk = Math.round(kg * DATA.rates.pickerPerKg);
    }
    return { day: fmtDay(date), kg, tk };
  });
  const totalTk = series.reduce((s, d) => s + d.tk, 0);
  const totalKg = series.reduce((s, d) => s + d.kg, 0);
  const active = series.filter((d) => d.kg > 0).length;
  const max = Math.max(...series.map((d) => d.tk));

  const recent = [
    ...paid.map((d) => ({ key: d.id, date: fmtDay(new Date(d.at)), shop: d.shopName, kg: d.kg, tk: d.tk })),
    ...(pilot ? PP.recent.slice(1).map((r, i) => ({ key: r.date, date: fmtDay(new Date(today.getTime() - [2, 3, 4, 5][i] * DAY)), shop: r.shop, kg: r.kg, tk: r.tk })) : []),
  ].slice(0, 6);

  const visits = new Map<string, number>(pilot ? PP.shops.map((s) => [s.name, s.visits]) : []);
  for (const d of paid) if (!d.photoKey.startsWith("seed-") || !pilot) visits.set(d.shopName, (visits.get(d.shopName) ?? 0) + 1);

  const since = new Date(c.since).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" });

  return (
    <Page phone>
      <PhoneFrame>
        <div className="flex items-center gap-3">
          <div className="grid size-13 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-emerald-500 text-2xl font-bold text-white">
            {name.slice(0, 1)}
          </div>
          <div className="flex-1">
            <div className="text-xs font-semibold text-muted-foreground">{t("pp.eyebrow")}</div>
            <h1 className="text-2xl leading-tight font-bold">{name}</h1>
            <small className="text-[13px] text-muted-foreground">
              {maskPhone(c.phone)} · {t("pp.verified", { date: since })}
            </small>
          </div>
          <BadgeCheck className="size-7 text-primary" />
        </div>

        <div className="lg:mt-2 lg:grid lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-8">
        <div>
        <div className="mt-4 grid grid-cols-3 gap-2">
          {[
            [t("pp.earned"), taka(totalTk)],
            [t("pp.collected"), `${num(totalKg, 1)} kg`],
            [t("pp.days"), `${digits(active)}/${digits(30)}`],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl bg-primary-soft p-2.5">
              <small className="block text-xs text-primary-dark">{label}</small>
              <b className="text-lg">{value}</b>
            </div>
          ))}
        </div>
        <p className="mt-1.5 text-xs text-muted-foreground">{t("pp.last30")}</p>

        <div className="mt-4 rounded-xl border p-3">
          <div className="mb-1 flex items-baseline justify-between">
            <h2 className="text-[15px] font-bold">{t("pp.chart")}</h2>
            <small className="text-xs text-muted-foreground">
              {t("pp.max")} {taka(max)}
            </small>
          </div>
          <div className="h-32 lg:h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={series} margin={{ top: 4, right: 0, bottom: 0, left: 0 }} barCategoryGap={2}>
                <XAxis dataKey="day" hide />
                <YAxis hide domain={[0, "dataMax"]} />
                <Tooltip
                  cursor={{ fill: "rgba(15,123,95,.08)" }}
                  formatter={(v) => [taka(Number(v)), t("pp.earned")]}
                  contentStyle={{ borderRadius: 10, fontSize: 12 }}
                />
                <Bar dataKey="tk" radius={[3, 3, 0, 0]} isAnimationActive={false}>
                  {series.map((_, i) => (
                    <Cell key={i} fill={i === series.length - 1 ? "#0f7b5f" : "#8cc9b3"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-1 flex justify-between text-xs text-muted-foreground">
            <span>{series[0].day}</span>
            <span>
              {t("pp.today")} · {series[29].day}
            </span>
          </div>
        </div>
        <p className="mt-3 rounded-[10px] bg-warning-soft px-3 py-2.5 text-sm">{t("pp.before")}</p>
        </div>

        <div>
        <h2 className="mt-5 mb-2 font-bold lg:mt-4">{t("pp.recent")}</h2>
        {recent.length === 0 && <p className="text-sm text-muted-foreground">{t("pp.empty")}</p>}
        <ul>
          {recent.map((r) => (
            <li key={r.key} className="flex justify-between gap-3 border-b py-2.5 last:border-b-0">
              <div>
                <strong>{r.shop}</strong>
                <small className="block text-[13px] text-muted-foreground">
                  {r.date} · {num(r.kg, 1)} kg
                </small>
              </div>
              <div className="flex flex-col items-end gap-0.5">
                <b>{taka(r.tk)}</b>
                <Badge variant="success">{t("pp.paid")}</Badge>
              </div>
            </li>
          ))}
        </ul>

        {visits.size > 0 && (
          <>
            <h2 className="mt-5 mb-2 font-bold">{t("pp.shops")}</h2>
            <div className="flex flex-wrap gap-1.5">
              {[...visits].map(([shop, n]) => (
                <span key={shop} className="inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-sm font-semibold">
                  <Store className="size-3.5 text-primary" /> {shop} <b>{t("pp.visits", { n: digits(n) })}</b>
                </span>
              ))}
            </div>
          </>
        )}

        <div className="mt-5 rounded-xl bg-muted p-3 text-sm">
          <p className="mb-3">{t("pp.proof")}</p>
          <Button className="w-full" onClick={() => setShared(true)}>
            {t("pp.share")}
          </Button>
          {shared && <p className="mt-2 text-[13px] text-primary-dark">{t("pp.shared")}</p>}
        </div>
        <p className="mt-3 text-center text-xs text-muted-foreground">{t("pp.privacy")}</p>
        </div>
        </div>
      </PhoneFrame>
    </Page>
  );
}
