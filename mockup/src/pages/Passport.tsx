import { useState } from "react";
import { useTranslation } from "react-i18next";
import { BadgeCheck, Store } from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Page, PhoneFrame } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DATA } from "@/data/sample";
import { useFormat } from "@/lib/format";

const PP = DATA.passport;

export default function Passport() {
  const { t, i18n } = useTranslation();
  const { num, taka, digits, bn } = useFormat();
  const [shared, setShared] = useState(false);
  const name = bn ? DATA.picker.nameBn : DATA.picker.name;

  const start = new Date(PP.startDate);
  const day = (i: number) => {
    const d = new Date(start);
    d.setDate(d.getDate() + i);
    return d.toLocaleDateString(i18n.language === "bn" ? "bn-BD" : "en-GB", { day: "numeric", month: "short" });
  };
  const series = PP.dailyKg.map((kg, i) => ({ day: day(i), kg, tk: Math.round(kg * DATA.rates.pickerPerKg) }));
  const totalTk = series.reduce((s, d) => s + d.tk, 0);
  const totalKg = PP.dailyKg.reduce<number>((s, x) => s + x, 0);
  const active = PP.dailyKg.filter((x) => x > 0).length;
  const max = Math.max(...series.map((d) => d.tk));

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
              {DATA.picker.phone} · {t("pp.verified", { date: bn ? "১৪ অক্টোবর ২০২৬" : PP.since })}
            </small>
          </div>
          <BadgeCheck className="size-7 text-primary" />
        </div>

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
          <div className="h-32">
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
                  {series.map((d, i) => (
                    <Cell key={i} fill={i === series.length - 1 ? "#0f7b5f" : d.tk === 0 ? "#dfe7e3" : "#8cc9b3"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-1 flex justify-between text-xs text-muted-foreground">
            <span>{day(0)}</span>
            <span>
              {t("pp.today")} · {day(29)}
            </span>
          </div>
        </div>
        <p className="mt-3 rounded-[10px] bg-warning-soft px-3 py-2.5 text-sm">{t("pp.before")}</p>

        <h2 className="mt-5 mb-2 font-bold">{t("pp.recent")}</h2>
        <ul>
          {PP.recent.map((r) => (
            <li key={r.date} className="flex justify-between gap-3 border-b py-2.5 last:border-b-0">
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

        <h2 className="mt-5 mb-2 font-bold">{t("pp.shops")}</h2>
        <div className="flex flex-wrap gap-1.5">
          {PP.shops.map((s) => (
            <span key={s.name} className="inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-sm font-semibold">
              <Store className="size-3.5 text-primary" /> {s.name} <b>{t("pp.visits", { n: digits(s.visits) })}</b>
            </span>
          ))}
        </div>

        <div className="mt-5 rounded-xl bg-muted p-3 text-sm">
          <p className="mb-3">{t("pp.proof")}</p>
          <Button className="w-full" onClick={() => setShared(true)}>
            {t("pp.share")}
          </Button>
          {shared && <p className="mt-2 text-[13px] text-primary-dark">{t("pp.shared")}</p>}
        </div>
        <p className="mt-3 text-center text-xs text-muted-foreground">{t("pp.privacy")}</p>
      </PhoneFrame>
    </Page>
  );
}
