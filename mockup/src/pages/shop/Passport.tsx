import { useState } from "react";
import { useParams } from "react-router";
import { keepPreviousData, useQuery, useSuspenseQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { BadgeCheck, Printer, Store } from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type PassportDays } from "@/api";
import { q, startOfMonth, useChange, useErrorText } from "@/api/hooks";
import { Page, PhoneFrame } from "@/components/layout/Page";
import { Button } from "@/components/ui/button";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { StatusBadge } from "./common";

/* Picker Passport: a collector's verified income record of 30 or 90 days, built from the ledger. */

const WINDOWS: PassportDays[] = [30, 90];

export default function Passport() {
  const { t, i18n } = useTranslation();
  const { num, taka, digits } = useFormat();
  const { id = "" } = useParams();
  const errorText = useErrorText();
  const [days, setDays] = useState<PassportDays>(30);
  const { data: first } = useSuspenseQuery(q.passport(id));
  // The last record stays on the screen while the other one loads
  const { data: p = first, error } = useQuery({ ...q.passport(id, days), placeholderData: keepPreviousData });
  const { data: month } = useSuspenseQuery(q.dropoffs(startOfMonth(), 500));
  const stamp = useChange(() => api.stampPassport(id, days));

  const locale = i18n.language === "bn" ? "bn-BD" : "en-GB";
  const fmtDay = (iso: string) => new Date(iso).toLocaleDateString(locale, { day: "numeric", month: "short" });
  // The server tells only the days with a drop-off. The chart shows all of them.
  const income = new Map(p.daily.map((d) => [d.day, Number(d.income_bdt)]));
  const series = Array.from({ length: p.days }, (_, i) => {
    const day = new Date(Date.now() - (p.days - 1 - i) * 86_400_000).toLocaleDateString("en-CA"); // 2026-12-19
    return { day: fmtDay(day), tk: income.get(day) ?? 0 };
  });
  const active = p.daily.filter((d) => d.dropoffs_count > 0).length;
  const max = Math.max(...series.map((d) => d.tk));
  const recent = month.filter((d) => d.collector.id === id).slice(0, 6);
  const since = new Date(p.first_seen_at).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" });

  return (
    <Page phone>
      <PhoneFrame>
        <div className="flex items-center gap-3">
          <div className="grid size-13 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-emerald-500 text-2xl font-bold text-white">
            {p.collector_name.slice(0, 1)}
          </div>
          <div className="flex-1">
            <div className="text-xs font-semibold text-muted-foreground">{t("pp.eyebrow")}</div>
            <h1 className="text-2xl leading-tight font-bold">{p.collector_name}</h1>
            <small className="text-[13px] text-muted-foreground">
              {p.msisdn_masked} · {t("pp.verified", { date: since })}
            </small>
          </div>
          <BadgeCheck className="size-7 text-primary" />
        </div>

        <div className="lg:mt-2 lg:grid lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-8">
        <div>
        <div className="mt-4 grid grid-cols-3 gap-2">
          {[
            [t("pp.earned"), taka(Number(p.total_income_bdt))],
            [t("pp.collected"), `${num(Number(p.total_verified_kg), 1)} kg`],
            [t("pp.days"), `${digits(active)}/${digits(p.days)}`],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl bg-primary-soft p-2.5">
              <small className="block text-xs text-primary-dark">{label}</small>
              <b className="text-lg">{value}</b>
            </div>
          ))}
        </div>
        <div className="mt-2 flex items-center justify-between gap-3 text-xs text-muted-foreground">
          <span>{t("pp.lastDays", { n: digits(p.days) })}</span>
          <div className="flex gap-1 rounded-xl bg-muted p-1 print:hidden" role="group" aria-label={t("pp.window")}>
            {WINDOWS.map((n) => (
              <button
                key={n}
                type="button"
                aria-pressed={days === n}
                data-testid={`days-${n}`}
                onClick={() => {
                  setDays(n);
                  stamp.reset(); // the check was for the other record
                }}
                className={cn("h-11 rounded-[9px] px-3 text-sm font-semibold", days === n && "bg-card text-primary-dark shadow-sm")}
              >
                {t("pp.nDays", { n: digits(n) })}
              </button>
            ))}
          </div>
        </div>
        {error && <p className="mt-2 text-sm font-semibold text-danger" role="alert">{errorText(error)}</p>}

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
            <span>{series[0]?.day}</span>
            <span>
              {t("pp.today")} · {series.at(-1)?.day}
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
            <li key={r.id} className="flex justify-between gap-3 border-b py-2.5 last:border-b-0">
              <div>
                <strong>{r.code}</strong>
                <small className="block text-[13px] text-muted-foreground">
                  {fmtDay(r.received_at)} · {num(Number(r.typed_kg), 2)} kg
                </small>
              </div>
              <div className="flex flex-col items-end gap-0.5">
                {r.payout_bdt && <b>{taka(Number(r.payout_bdt))}</b>}
                <StatusBadge status={r.status} />
              </div>
            </li>
          ))}
        </ul>

        {p.shops_used.length > 0 && (
          <>
            <h2 className="mt-5 mb-2 font-bold">{t("pp.shops")}</h2>
            <div className="flex flex-wrap gap-1.5">
              {p.shops_used.map((s) => (
                <span key={s.shop_id} className="inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-sm font-semibold">
                  <Store className="size-3.5 text-primary" /> {s.shop_name} <b>{t("pp.visits", { n: digits(s.dropoffs_count) })}</b>
                </span>
              ))}
            </div>
          </>
        )}

        <div className="mt-5 rounded-xl bg-muted p-3 text-sm">
          <p className="mb-3">{t("pp.proof")}</p>
          {stamp.data ? (
            <>
              <p className="mb-3 text-[13px] break-all text-primary-dark" data-testid="stamp">
                {t(stamp.data.ok ? "pp.stamped" : "pp.stampBad", { seq: digits(stamp.data.seq) })} <span className="font-mono">{stamp.data.hash}</span>
              </p>
              <Button className="w-full print:hidden" onClick={() => window.print()}>
                <Printer /> {t("pp.print")}
              </Button>
            </>
          ) : (
            <Button className="w-full print:hidden" onClick={() => stamp.mutate(undefined)} disabled={stamp.isPending}>
              {t("pp.share")}
            </Button>
          )}
          {stamp.error && <p className="mt-2 text-sm font-semibold text-danger">{errorText(stamp.error)}</p>}
        </div>
        <p className="mt-3 text-center text-xs text-muted-foreground">{t("pp.privacy")}</p>
        </div>
        </div>
      </PhoneFrame>
    </Page>
  );
}
