import { Link, Navigate, useParams } from "react-router";
import { useTranslation } from "react-i18next";
import { useSuspenseQuery } from "@tanstack/react-query";
import { useApi } from "@/api";
import { Page } from "@/components/layout/Page";
import { MatPhoto, ScalePhoto } from "@/components/art/MatPhoto";
import { Checks } from "@/components/Checks";
import { StatusBanner } from "@/components/StatusBanner";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { DATA, type ClassKey } from "@/data/sample";
import { timeOf } from "@/lib/dropoff";
import { toBanglaDigits, useFormat } from "@/lib/format";
import type { DropoffRec } from "@/state/types";
import { ApiResult } from "./ApiResult";
import { useAllDropoffs, useMyShop } from "./common";

const D = DATA.dropoff;

function Chip({ color, label, value }: { color?: string; label: string; value: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-sm font-semibold">
      {color && <i className="inline-block size-2.5 rounded-[3px]" style={{ background: color }} />}
      {label} <b>{value}</b>
    </span>
  );
}

function Actions({ rec }: { rec: DropoffRec }) {
  const { t } = useTranslation();
  return (
    <div className="grid gap-2 pt-1 lg:flex lg:flex-wrap lg:items-center">
      <Link to="/shop/new" className={buttonVariants()}>
        {t("res.new")}
      </Link>
      <Link to={`/shop/collectors/${encodeURIComponent(rec.collectorPhone)}`} className={buttonVariants({ variant: "outline" })}>
        {t("res.passport", { name: rec.collectorName })}
      </Link>
      <Link to="/shop" className={buttonVariants({ variant: "ghost" })}>
        {t("res.home")}
      </Link>
    </div>
  );
}

function Paid({ rec }: { rec: DropoffRec }) {
  const { t, i18n } = useTranslation();
  const { num, taka, digits } = useFormat();
  const { dropoffs } = useMyShop();
  const lang = i18n.language === "bn" ? "bn" : "en";
  const kg = rec.status === "paid" && rec.reason === "admin" ? rec.ocr : rec.kg;
  const discount = rec.reward === "discount";
  const month = dropoffs.filter((d) => d.collectorPhone === rec.collectorPhone && d.status === "paid").reduce((s, d) => s + d.tk, 0);
  const counts = D.items.reduce<Partial<Record<ClassKey, number>>>((acc, it) => ({ ...acc, [it.cls]: (acc[it.cls] ?? 0) + 1 }), {});
  const kgBn = toBanglaDigits(kg.toFixed(2));
  const sms = discount
    ? `ফেরো: ${kgBn} কেজি জমা হয়েছে। ${rec.shopName}-এ আপনার ৳${toBanglaDigits(rec.tk)} ছাড় জমা হয়েছে।`
    : `ফেরো: ${kgBn} কেজি জমা হয়েছে। আপনার বিকাশে ৳${toBanglaDigits(rec.tk)} পাঠানো হয়েছে। এই দোকানে মোট আয়: ৳${toBanglaDigits(month)}।`;

  return (
    <>
      <StatusBanner
        variant="ok"
        title={discount ? t("res.sentDiscount", { amount: taka(rec.tk), name: rec.collectorName }) : t("res.sent", { amount: taka(rec.tk), name: rec.collectorName })}
      >
        {discount ? t("res.discountSub", { shop: rec.shopName, ref: rec.payRef }) : t("res.sentSub", { ref: rec.payRef })}
        {rec.reason === "admin" && <> · {t("res.approved")}</>}
      </StatusBanner>

      <div className="grid items-start gap-3.5 lg:grid-cols-2 lg:gap-5">
      <div className="space-y-3.5">
      <Card>
        <CardHeader>
          <CardTitle>{t("res.saw")}</CardTitle>
          <Badge>{rec.id}</Badge>
        </CardHeader>
        <MatPhoto boxes variant={rec.photoVariant} className="block w-full overflow-hidden rounded-xl border" />
        <p className="mt-2 text-sm text-muted-foreground">{t("res.sawSub", { n: digits(D.items.length) })}</p>
        {!rec.photoKey.startsWith("sample-") && !rec.photoKey.startsWith("seed-") && <p className="mt-1 text-[13px] text-muted-foreground">{t("res.preview")}</p>}
        <h3 className="mt-3.5 mb-2 text-sm font-bold">{t("res.types")}</h3>
        <div className="flex flex-wrap gap-1.5">
          {(Object.keys(counts) as ClassKey[]).map((c) => (
            <Chip key={c} color={DATA.classes[c].color} label={DATA.classes[c][lang]} value={digits(counts[c] ?? 0)} />
          ))}
        </div>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("res.brands")}</CardTitle>
          <span className="text-sm text-muted-foreground">{num(kg, 2)} kg</span>
        </CardHeader>
        {D.shares.map((s) => {
          const b = s.brand ? DATA.brands[s.brand] : null;
          const color = b ? b.color : "#9aa5a0";
          return (
            <div key={s.brand ?? "none"} className="grid grid-cols-[1fr_56px_68px] items-center gap-x-2.5 gap-y-1 border-t py-2 text-[15px] first:border-t-0">
              <div className="flex min-w-0 items-center gap-2">
                <i className="inline-block size-2.5 shrink-0 rounded-[3px]" style={{ background: color }} />
                <span>{b ? b.name : t("res.unattributed")}</span>
              </div>
              <div className="text-right text-muted-foreground tabular-nums">{num(s.pct, 1)}%</div>
              <div className="text-right tabular-nums">
                <b>{num((s.pct / 100) * kg, 2)}</b> kg
              </div>
              <div className="col-span-3 h-1.5 overflow-hidden rounded-full bg-muted">
                <div className="h-full rounded-full" style={{ width: `${s.pct}%`, background: color }} />
              </div>
            </div>
          );
        })}
      </Card>

      </div>

      <div className="space-y-3.5">
      <Card>
        <CardTitle className="mb-2">{t("res.weight")}</CardTitle>
        <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1.5 text-[15px]">
          <dt className="text-muted-foreground">{t("res.typed")}</dt>
          <dd className="text-right font-semibold">{num(rec.kg, 2)} kg</dd>
          <dt className="text-muted-foreground">{t("res.ocr")}</dt>
          <dd className="text-right font-semibold">{num(rec.ocr, 2)} kg</dd>
        </dl>
        <h3 className="mt-3.5 mb-2 text-sm font-bold">{t("res.cats")}</h3>
        <div className="flex flex-wrap gap-1.5">
          {D.byCategory.map((c) => (
            <Chip key={c.cat} label={c.cat} value={`${num((c.pct / 100) * kg, 2)} kg`} />
          ))}
        </div>
      </Card>

      <Card>
        <CardTitle className="mb-2">{t("res.checks")}</CardTitle>
        <Checks items={rec.checks.map(([state, text]) => ({ state, text }))} />
      </Card>

      <Card>
        <CardTitle className="mb-2">{t("res.money")}</CardTitle>
        <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1.5 text-[15px]">
          <dt className="text-muted-foreground">{t("res.payout", { rate: taka(DATA.rates.pickerPerKg) })}</dt>
          <dd className="text-right font-semibold">{taka(rec.tk)}</dd>
          <dt className="text-muted-foreground">{t("res.commission", { rate: taka(DATA.rates.shopPerKg) })}</dt>
          <dd className="text-right font-semibold">{taka(rec.commission, 2)}</dd>
        </dl>
      </Card>

      <Card>
        <CardTitle className="mb-2">{t("res.sms", { name: rec.collectorName })}</CardTitle>
        <div className="max-w-[92%] rounded-2xl rounded-bl-sm bg-muted px-3.5 py-3 font-[family-name:var(--font-bangla)] leading-relaxed">{sms}</div>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("res.ledger")}</CardTitle>
          <Badge variant="success">seq {num(rec.seq)}</Badge>
        </CardHeader>
        <div className="font-mono text-xs break-all text-muted-foreground">prev_hash {rec.prev}</div>
        <div className="mt-1.5 font-mono text-xs break-all">hash {rec.hash}</div>
      </Card>
      </div>
      </div>
    </>
  );
}

function Blocked({ rec }: { rec: DropoffRec }) {
  const { t } = useTranslation();
  const { digits } = useFormat();
  const all = useAllDropoffs(); // the first use may be at another shop
  const first = all.find((d) => d.id === rec.dupOf);
  const time = first ? digits(timeOf(first.at)) : "";
  return (
    <>
      <StatusBanner variant="bad" title={t("blk.title")}>
        {t("blk.sub", { id: rec.dupOf, time })}
      </StatusBanner>
      <div className="grid items-start gap-3.5 lg:grid-cols-2 lg:gap-5">
      <Card>
        <div className="grid grid-cols-2 gap-2">
          <figure>
            <MatPhoto variant={rec.photoVariant} className="block w-full overflow-hidden rounded-xl border" />
            <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("blk.this")}</figcaption>
          </figure>
          <figure>
            <MatPhoto variant={first?.photoVariant ?? rec.photoVariant} className="block w-full overflow-hidden rounded-xl border" />
            <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("blk.prev", { id: rec.dupOf, time })}</figcaption>
          </figure>
        </div>
      </Card>
      <Card>
        <CardTitle className="mb-2">{t("blk.why")}</CardTitle>
        <Checks
          items={[
            { state: "bad", text: t("blk.w1") },
            { state: "bad", text: t("blk.w2", { id: rec.dupOf }) },
            { state: "warn", text: t("blk.w3") },
          ]}
        />
        <p className="mt-2.5 text-muted-foreground">{t("blk.retry")}</p>
      </Card>
      </div>
      <Link to="/shop/new" className={buttonVariants({ className: "w-full lg:w-auto lg:px-8" })}>
        {t("blk.new")}
      </Link>
    </>
  );
}

function Held({ rec }: { rec: DropoffRec }) {
  const { t } = useTranslation();
  const { num, digits } = useFormat();
  const mismatch = rec.checks.some(([s, text]) => s === "bad" && text.startsWith("Scale photo"));
  const overCap = rec.checks.some(([s, text]) => s === "bad" && text.startsWith("Over the daily cap"));
  return (
    <>
      <StatusBanner variant="warn" title={t("held.title")}>
        {t("held.sub")}
      </StatusBanner>
      <div className="grid items-start gap-3.5 lg:grid-cols-2 lg:gap-5">
      <Card>
        <div className="grid grid-cols-2 gap-2">
          <figure>
            <MatPhoto variant={rec.photoVariant} className="block w-full overflow-hidden rounded-xl border" />
            <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("shop.mat")}</figcaption>
          </figure>
          <figure>
            <ScalePhoto kg={rec.ocr} className="block w-full overflow-hidden rounded-xl border" />
            <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("shop.scale")}</figcaption>
          </figure>
        </div>
      </Card>
      <Card>
        <CardTitle className="mb-2">{t("held.why")}</CardTitle>
        <Checks
          items={[
            ...(mismatch ? [{ state: "bad" as const, text: t("held.w1", { typed: num(rec.kg, 2), ocr: num(rec.ocr, 2) }) }] : []),
            ...(overCap ? [{ state: "bad" as const, text: t("held.w2", { cap: digits(DATA.rates.dailyCapKg) }) }] : []),
            { state: "warn", text: t("held.w3") },
          ]}
        />
        <p className="mt-2.5 text-muted-foreground">{t("held.next")}</p>
      </Card>
      </div>
      <Link to="/shop" className={buttonVariants({ className: "w-full lg:w-auto lg:px-8" })}>
        {t("held.back")}
      </Link>
    </>
  );
}

function Rejected({ rec }: { rec: DropoffRec }) {
  const { t } = useTranslation();
  return (
    <>
      <StatusBanner variant="bad" title={t("rej.title")}>
        {t("rej.sub")}
      </StatusBanner>
      <Card className="lg:max-w-[560px]">
        <MatPhoto variant={rec.photoVariant} className="block w-full overflow-hidden rounded-xl border" />
      </Card>
      <Actions rec={rec} />
    </>
  );
}

export default function DropoffView() {
  const { id = "" } = useParams();
  const api = useApi();
  const rec = useSuspenseQuery({ queryKey: ["dropoff", id], queryFn: async () => (await api.dropoffs.get(id)) ?? null }).data;
  if (!rec) return <Navigate to="/shop" replace />;

  // api mode: the server's agent recorded what it found
  if (rec.evidence)
    return (
      <Page phone className="space-y-3.5">
        <ApiResult rec={rec} ev={rec.evidence} />
        <Actions rec={rec} />
      </Page>
    );

  return (
    <Page phone className="space-y-3.5">
      {rec.status === "paid" && (
        <>
          <Paid rec={rec} />
          <Actions rec={rec} />
        </>
      )}
      {rec.status === "held" && <Held rec={rec} />}
      {rec.status === "rejected" && (rec.reason === "duplicate" ? <Blocked rec={rec} /> : <Rejected rec={rec} />)}
    </Page>
  );
}
