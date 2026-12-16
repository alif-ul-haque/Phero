import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { Wallet } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { DATA } from "@/data/sample";
import { isToday, timeOf } from "@/lib/dropoff";
import { useFormat } from "@/lib/format";
import { useMyShop } from "./common";

/** Shop commission: Tk 3 per paid kg, settled monthly to the shop's bKash. */
export default function Earnings() {
  const { t, i18n } = useTranslation();
  const { num, taka, digits } = useFormat();
  const { shop, dropoffs } = useMyShop();
  const locale = i18n.language === "bn" ? "bn-BD" : "en-GB";
  const now = new Date();

  const paid = dropoffs.filter((d) => d.status === "paid");
  const month = paid.filter((d) => {
    const at = new Date(d.at);
    return at.getMonth() === now.getMonth() && at.getFullYear() === now.getFullYear();
  });
  const monthKg = month.reduce((s, d) => s + d.kg, 0);
  const monthTk = month.reduce((s, d) => s + d.commission, 0);
  const today = paid.filter((d) => isToday(d.at));

  // Settled months for pilot shops that joined before this month
  const pilot = DATA.shops.find((s) => s.name === shop.name);
  const history = pilot
    ? [1, 2].map((back) => {
        const m = new Date(now.getFullYear(), now.getMonth() - back, 1);
        const kg = back === 1 ? pilot.kg : Math.round(pilot.kg * 0.74);
        return {
          label: m.toLocaleDateString(locale, { month: "long", year: "numeric" }),
          paidOn: new Date(m.getFullYear(), m.getMonth() + 1, 1).toLocaleDateString(locale, { day: "numeric", month: "short" }),
          kg,
          tk: kg * DATA.rates.shopPerKg,
        };
      })
    : [];

  return (
    <Page phone className="space-y-3.5">
      <h1 className="text-2xl font-bold">{t("com.title")}</h1>

      <div className="grid items-start gap-3.5 lg:grid-cols-2 lg:gap-5">
      <div className="space-y-3.5">
      <div className="rounded-2xl bg-primary p-5 text-white shadow-card">
        <p className="flex items-center gap-2 text-sm opacity-90">
          <Wallet className="size-4" /> {t("com.month")} · {now.toLocaleDateString(locale, { month: "long" })}
        </p>
        <b className="mt-1 block text-4xl tracking-tight">{taka(monthTk, 2)}</b>
        <p className="mt-1 text-sm opacity-90">{t("com.kg", { kg: num(monthKg, 2) })}</p>
        <p className="mt-3 border-t border-white/25 pt-3 text-[13px] opacity-90">{t("com.rate")}</p>
      </div>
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
                  <b>{d.collectorName}</b>
                  <small className="block text-muted-foreground">
                    {digits(timeOf(d.at))} · {num(d.kg, 2)} kg
                  </small>
                </span>
                <b className="text-primary-dark">+{taka(d.commission, 2)}</b>
              </Link>
            </li>
          ))}
        </ul>
      </Card>

      <Card className="px-0 pb-1">
        <h2 className="mb-1 px-5 font-bold">{t("com.history")}</h2>
        {history.length === 0 && <p className="px-5 pb-3 text-sm text-muted-foreground">{t("com.noHistory")}</p>}
        <ul>
          {history.map((h) => (
            <li key={h.label} className="flex items-center justify-between gap-3 border-t px-5 py-2.5">
              <span>
                <b>{h.label}</b>
                <small className="block text-muted-foreground">{t("com.kg", { kg: num(h.kg) })}</small>
              </span>
              <span className="flex flex-col items-end gap-0.5">
                <b>{taka(h.tk)}</b>
                <Badge variant="success">{t("com.paidOn", { date: h.paidOn })}</Badge>
              </span>
            </li>
          ))}
        </ul>
      </Card>
      </div>
      </div>
    </Page>
  );
}
