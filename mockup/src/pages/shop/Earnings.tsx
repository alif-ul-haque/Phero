import { Link } from "react-router";
import { useSuspenseQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Wallet } from "lucide-react";
import { q, startOfDay, startOfMonth, useMyShop } from "@/api/hooks";
import { Page } from "@/components/layout/Page";
import { Card } from "@/components/ui/card";
import { useFormat } from "@/lib/format";
import { timeOf } from "@/lib/time";
import { isPaid, sumCommission, sumKg } from "./common";

/** Shop commission per paid kg, settled monthly to the shop's bKash. */
export default function Earnings() {
  const { t, i18n } = useTranslation();
  const { num, taka, digits } = useFormat();
  const shop = useMyShop();
  const { data } = useSuspenseQuery(q.dropoffs(startOfMonth(), 500));
  const locale = i18n.language === "bn" ? "bn-BD" : "en-GB";
  const dayOf = (iso: string) => new Date(iso).toLocaleDateString(locale, { day: "numeric", month: "short" });

  const month = data.filter(isPaid);
  const isToday = (iso: string) => Date.parse(iso) >= startOfDay().getTime();
  const today = month.filter((d) => isToday(d.received_at));
  const days = new Map<string, typeof month>();
  for (const d of month) {
    const day = dayOf(d.received_at);
    if (!isToday(d.received_at)) days.set(day, [...(days.get(day) ?? []), d]);
  }

  return (
    <Page phone className="space-y-3.5">
      <h1 className="text-2xl font-bold">{t("com.title")}</h1>

      <div className="grid items-start gap-3.5 lg:grid-cols-2 lg:gap-5">
        <div className="rounded-2xl bg-primary p-5 text-white shadow-card">
          <p className="flex items-center gap-2 text-sm opacity-90">
            <Wallet className="size-4" /> {t("com.month")} · {new Date().toLocaleDateString(locale, { month: "long" })}
          </p>
          <b className="mt-1 block text-4xl tracking-tight">{taka(sumCommission(month), 2)}</b>
          <p className="mt-1 text-sm opacity-90">{t("com.kg", { kg: num(sumKg(month), 2) })}</p>
          <p className="mt-3 border-t border-white/25 pt-3 text-[13px] opacity-90">{t("com.rate", { rate: taka(Number(shop.commission_bdt_per_kg)) })}</p>
        </div>

        <div className="space-y-3.5">
          <Card className="px-0 pb-1">
            <h2 className="mb-1 px-5 font-bold">{t("com.today")}</h2>
            {today.length === 0 && <p className="px-5 pb-3 text-sm text-muted-foreground">{t("com.noToday")}</p>}
            <ul>
              {today.map((d) => (
                <li key={d.id}>
                  <Link to={`/shop/dropoffs/${d.id}`} className="flex items-center justify-between gap-3 border-t px-5 py-2.5 hover:bg-muted/60">
                    <span>
                      <b>{d.collector.name}</b>
                      <small className="block text-muted-foreground">
                        {digits(timeOf(d.received_at))} · {num(Number(d.typed_kg), 2)} kg
                      </small>
                    </span>
                    <b className="text-primary-dark">+{taka(Number(d.commission_bdt ?? 0), 2)}</b>
                  </Link>
                </li>
              ))}
            </ul>
          </Card>

          {days.size > 0 && (
            <Card className="px-0 pb-1">
              <h2 className="mb-1 px-5 font-bold">{t("com.earlier")}</h2>
              <ul>
                {[...days].map(([day, list]) => (
                  <li key={day} className="flex items-center justify-between gap-3 border-t px-5 py-2.5">
                    <span>
                      <b>{day}</b>
                      <small className="block text-muted-foreground">{t("col.drops", { n: digits(list.length), kg: num(sumKg(list), 2) })}</small>
                    </span>
                    <b>{taka(sumCommission(list), 2)}</b>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      </div>
    </Page>
  );
}
