import { useState } from "react";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { ChevronRight, Search, UserPlus } from "lucide-react";
import { Page } from "@/components/layout/Page";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useFormat } from "@/lib/format";
import { normPhone } from "@/lib/hash";
import { maskPhone, useMyShop } from "./common";

export default function Collectors() {
  const { t } = useTranslation();
  const { num, digits } = useFormat();
  const { shop, dropoffs, store } = useMyShop();
  const [q, setQ] = useState("");

  // Collectors registered here, plus anyone who has dropped off here
  const phones = new Set([...store.collectors.filter((c) => c.shopId === shop.id), ...dropoffs].map((x) => normPhone("phone" in x ? x.phone : x.collectorPhone)));
  const rows = store.collectors
    .filter((c) => phones.has(normPhone(c.phone)))
    .map((c) => {
      const mine = dropoffs.filter((d) => normPhone(d.collectorPhone) === normPhone(c.phone) && d.status === "paid");
      return { c, n: mine.length, kg: mine.reduce((s, d) => s + d.kg, 0) };
    })
    .filter(({ c }) => !q || c.name.toLowerCase().includes(q.toLowerCase()) || normPhone(c.phone).includes(normPhone(q) || "x"));

  return (
    <Page phone className="space-y-3.5">
      <div className="flex flex-col gap-3.5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold">{t("col.title")}</h1>
          <p className="text-sm text-muted-foreground">{t("col.sub")}</p>
        </div>
        <Link to="/shop/collectors/new" className={buttonVariants({ className: "w-full lg:w-auto lg:px-6" })}>
          <UserPlus /> {t("col.add")}
        </Link>
      </div>
      <div className="relative lg:max-w-md">
        <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("col.search")} className="h-11 pl-9 text-base" />
      </div>
      <Card className="px-0 py-1 lg:border-0 lg:bg-transparent lg:p-0 lg:shadow-none">
        {rows.length === 0 && <p className="px-5 py-3 text-sm text-muted-foreground">{t("col.none")}</p>}
        <ul className="lg:grid lg:grid-cols-2 lg:gap-3 2xl:grid-cols-3">
          {rows.map(({ c, n, kg }) => (
            <li key={c.phone}>
              <Link to={`/shop/collectors/${encodeURIComponent(c.phone)}`} className="flex items-center gap-3 border-b px-5 py-3 last:border-b-0 hover:bg-muted/60 lg:rounded-2xl lg:border lg:bg-card lg:py-4 lg:shadow-card lg:last:border-b lg:hover:border-primary">
                <span className="grid size-10 shrink-0 place-items-center rounded-full bg-primary-soft font-bold text-primary-dark">{c.name.slice(0, 1)}</span>
                <span className="min-w-0 flex-1">
                  <b className="block truncate">{c.name}</b>
                  <small className="block text-muted-foreground">{maskPhone(c.phone)}</small>
                  <small className="block text-muted-foreground">{t("col.drops", { n: digits(n), kg: num(kg, 1) })}</small>
                </span>
                <Badge variant={c.reward === "bkash" ? "success" : "default"}>{t(c.reward === "bkash" ? "shop.bkash" : "shop.discount")}</Badge>
                <ChevronRight className="size-4 text-muted-foreground" />
              </Link>
            </li>
          ))}
        </ul>
      </Card>
    </Page>
  );
}
