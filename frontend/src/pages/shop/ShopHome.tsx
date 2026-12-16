import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { ArrowRight, Check, ChevronRight, Clock, PackagePlus, TriangleAlert, Truck } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { THANAS } from "@/pages/auth/Signup";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { DATA } from "@/data/sample";
import { isToday, timeOf } from "@/lib/dropoff";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { StatusBadge, useMyShop } from "./common";

function Pending() {
  const { t, i18n } = useTranslation();
  const { digits } = useFormat();
  const { shop } = useMyShop();
  const bn = i18n.language === "bn";
  const thana = THANAS.find((x) => x.en === shop.thana);
  const rejected = shop.status === "rejected";

  return (
    <Page phone className="grid items-start gap-3.5 lg:max-w-[960px] lg:grid-cols-2 lg:gap-5">
      <div className="space-y-3.5">
      <Card className={cn("text-center", rejected && "border-red-200 bg-danger-soft")}>
        <span className={cn("mx-auto grid size-14 place-items-center rounded-full", rejected ? "bg-danger text-white" : "bg-warning-soft text-warning-foreground")}>
          {rejected ? <TriangleAlert className="size-7" /> : <Clock className="size-7" />}
        </span>
        <h1 className="mt-3 text-xl font-bold">{rejected ? t("status.rejected") : t("pend.title")}</h1>
        <p className="mt-1 text-sm text-muted-foreground">{rejected ? t("pend.rejected") : t("pend.sub")}</p>
      </Card>
      {!rejected && (
        <Card>
          <ol className="space-y-3">
            {[1, 2, 3].map((i) => (
              <li key={i} className="flex items-center gap-3">
                <span
                  className={cn(
                    "grid size-7 shrink-0 place-items-center rounded-full border-2 text-xs font-bold",
                    i === 1 ? "border-primary bg-primary text-white" : i === 2 ? "border-warning" : "text-muted-foreground",
                  )}
                >
                  {i === 1 ? <Check className="size-4" strokeWidth={3} /> : digits(i)}
                </span>
                <span className={cn("text-sm", i === 3 && "text-muted-foreground")}>{t(`pend.s${i}`)}</span>
              </li>
            ))}
          </ol>
        </Card>
      )}
      </div>
      <Card>
        <h2 className="mb-2 font-bold">{t("pend.details")}</h2>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
          {[
            [t("su.shopName"), shop.name],
            [t("su.owner"), shop.owner],
            [t("su.phone"), shop.phone],
            [t("su.thana"), bn && thana ? thana.bn : shop.thana],
            [t("su.address"), shop.address],
          ].map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="font-semibold">{v}</dd>
            </div>
          ))}
        </dl>
      </Card>
    </Page>
  );
}

export default function ShopHome() {
  const { t } = useTranslation();
  const { num, taka, digits } = useFormat();
  const { shop, dropoffs } = useMyShop();
  if (shop.status !== "approved") return <Pending />;

  const today = dropoffs.filter((d) => isToday(d.at));
  const paid = today.filter((d) => d.status === "paid");
  const kg = paid.reduce((s, d) => s + d.kg, 0);
  const commission = paid.reduce((s, d) => s + d.commission, 0);
  const held = today.filter((d) => d.status === "held").length;

  return (
    <Page phone className="space-y-3.5">
      <div>
        <p className="text-sm text-muted-foreground">{t("sh.hello", { name: shop.owner })}</p>
        <h1 className="text-2xl font-bold">{shop.name}</h1>
      </div>

      <div className="grid items-start gap-3.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:gap-5">
      <div className="space-y-3.5">
      <Link to="/shop/new" className="flex items-center gap-3.5 rounded-2xl bg-primary p-4 text-white lg:p-5 shadow-card transition hover:bg-primary-dark">
        <span className="grid size-12 place-items-center rounded-xl bg-white/20">
          <PackagePlus className="size-7" />
        </span>
        <span className="flex-1">
          <b className="block text-lg">{t("snav.new")}</b>
          <small className="opacity-90">{t("sh.newSub")}</small>
        </span>
        <ArrowRight />
      </Link>

      <div>
        <h2 className="mb-2 text-sm font-bold text-muted-foreground">{t("sh.today")}</h2>
        <div className="grid grid-cols-3 gap-2">
          {[
            [t("sh.dropoffs"), digits(today.length)],
            [t("sh.kg"), num(kg, 1)],
            [t("sh.commission"), taka(commission, 2)],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl border bg-card p-2.5 lg:p-4">
              <b className="block text-lg lg:text-2xl">{value}</b>
              <small className="text-xs text-muted-foreground">{label}</small>
            </div>
          ))}
        </div>
      </div>

      {held > 0 && (
        <p className="flex items-center gap-2 rounded-xl border border-amber-200 bg-warning-soft px-3 py-2.5 text-sm text-warning-foreground">
          <TriangleAlert className="size-4 shrink-0" /> {t("sh.held", { n: digits(held) })}
        </p>
      )}

      </div>

      <div className="space-y-3.5">
      <Card className="px-0 pb-1">
        <h2 className="mb-1 px-5 font-bold">{t("sh.recent")}</h2>
        {today.length === 0 && <p className="px-5 pb-3 text-sm text-muted-foreground">{t("sh.none")}</p>}
        <ul>
          {today.map((d) => (
            <li key={d.id}>
              <Link to={`/shop/dropoffs/${d.id}`} className="flex items-center gap-3 border-t px-5 py-2.5 hover:bg-muted/60">
                <span className="w-11 text-sm text-muted-foreground tabular-nums">{digits(timeOf(d.at))}</span>
                <span className="min-w-0 flex-1">
                  <b className="block truncate">{d.collectorName}</b>
                  <small className="text-muted-foreground">
                    {num(d.kg, 2)} kg · {d.status === "paid" ? taka(d.tk) : d.id}
                  </small>
                </span>
                <StatusBadge status={d.status} />
                <ChevronRight className="size-4 text-muted-foreground" />
              </Link>
            </li>
          ))}
        </ul>
      </Card>

      <Card>
        <div className="flex items-baseline justify-between">
          <h2 className="font-bold">{t("sh.bin")}</h2>
          <b className={cn(shop.binFill > 85 && "text-danger")}>{t("sh.binFull", { n: digits(shop.binFill) })}</b>
        </div>
        <Progress value={shop.binFill} color={shop.binFill > 85 ? "#d64545" : shop.binFill >= 60 ? "#f2a516" : "#0f7b5f"} className="my-2.5" />
        <p className="flex items-center gap-1.5 text-[13px] text-muted-foreground">
          <Truck className="size-4 shrink-0" /> {shop.pickupBooked ? t("sh.pickupBooked") : t("sh.pickupAuto")}
        </p>
      </Card>
      <p className="text-center text-xs text-muted-foreground">
        {taka(DATA.rates.pickerPerKg)}/kg → {t("w.collector")} · {taka(DATA.rates.shopPerKg)}/kg → {t("w.shop")}
      </p>
      </div>
      </div>
    </Page>
  );
}
