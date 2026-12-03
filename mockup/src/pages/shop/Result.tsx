import { Link, Navigate, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { TriangleAlert } from "lucide-react";
import { Page } from "@/components/layout/AppShell";
import { NAV } from "@/components/layout/AppShell";
import { MatPhoto } from "@/components/art/MatPhoto";
import { Checks } from "@/components/Checks";
import { StatusBanner } from "@/components/StatusBanner";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { DATA, type ClassKey } from "@/data/sample";
import { toBanglaDigits, useFormat } from "@/lib/format";
import { useDropoff } from "@/state/dropoff";

const D = DATA.dropoff;
const PREV_29_DAYS_TK = 618; // the sample Picker Passport's income before today

function Chip({ color, label, value }: { color?: string; label: string; value: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-sm font-semibold">
      {color && <i className="inline-block size-2.5 rounded-[3px]" style={{ background: color }} />}
      {label} <b>{value}</b>
    </span>
  );
}

export default function Result() {
  const { t, i18n } = useTranslation();
  const { num, taka, digits } = useFormat();
  const navigate = useNavigate();
  const { draft, kg, ocrKg, update, reset } = useDropoff();
  if (!draft.mat) return <Navigate to="/shop" replace />;

  const lang = i18n.language === "bn" ? "bn" : "en";
  const name = lang === "bn" ? DATA.picker.nameBn : DATA.picker.name;
  const payout = Math.round(kg * DATA.rates.pickerPerKg);
  const commission = kg * DATA.rates.shopPerKg;
  const monthIncome = PREV_29_DAYS_TK + payout;
  const discount = draft.reward === "discount";
  const has = (to: string) => NAV.some((n) => n.to === to);

  const counts = D.items.reduce<Partial<Record<ClassKey, number>>>((acc, it) => ({ ...acc, [it.cls]: (acc[it.cls] ?? 0) + 1 }), {});

  const kgBn = toBanglaDigits(kg.toFixed(2));
  const sms = discount
    ? `ফেরো: ${kgBn} কেজি জমা হয়েছে। ${DATA.shop.name}-এ আপনার ৳${toBanglaDigits(payout)} ছাড় জমা হয়েছে।`
    : `ফেরো: ${kgBn} কেজি জমা হয়েছে। আপনার বিকাশে ৳${toBanglaDigits(payout)} পাঠানো হয়েছে। গত ৩০ দিনে আপনার আয়: ৳${toBanglaDigits(monthIncome)}।`;

  return (
    <Page phone className="space-y-3.5">
      <StatusBanner
        variant="ok"
        title={discount ? t("res.sentDiscount", { amount: taka(payout), name }) : t("res.sent", { amount: taka(payout), name })}
      >
        {discount ? t("res.discountSub", { shop: DATA.shop.name, ref: D.payoutRef }) : t("res.sentSub", { ref: D.payoutRef })}
      </StatusBanner>

      <Card>
        <CardHeader>
          <CardTitle>{t("res.saw")}</CardTitle>
          <Badge>{D.id}</Badge>
        </CardHeader>
        <MatPhoto boxes className="block w-full overflow-hidden rounded-xl border" />
        <p className="mt-2 text-sm text-muted-foreground">{t("res.sawSub", { n: digits(D.items.length) })}</p>
        {draft.mat !== "sample" && <p className="mt-1 text-[13px] text-muted-foreground">{t("res.ownPhoto")}</p>}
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

      <Card>
        <CardTitle className="mb-2">{t("res.weight")}</CardTitle>
        <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1.5 text-[15px]">
          <dt className="text-muted-foreground">{t("res.typed")}</dt>
          <dd className="text-right font-semibold">{num(kg, 2)} kg</dd>
          <dt className="text-muted-foreground">{t("res.ocr")}</dt>
          <dd className="text-right font-semibold">
            {num(ocrKg, 2)} kg · <span className="text-primary-dark">{t("res.within")}</span>
          </dd>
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
        <Checks
          items={[
            { state: "ok", text: t("res.c1") },
            { state: "ok", text: t("res.c2", { m: digits(D.gpsMeters) }) },
            { state: "ok", text: t("res.c3", { used: num(D.usedTodayKg + kg, 2), cap: digits(DATA.rates.dailyCapKg) }) },
            { state: "ok", text: t("res.c4", { s: num(D.anomalyScore, 2) }) },
          ]}
        />
      </Card>

      <Card>
        <CardTitle className="mb-2">{t("res.money")}</CardTitle>
        <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1.5 text-[15px]">
          <dt className="text-muted-foreground">{t("res.payout", { rate: taka(DATA.rates.pickerPerKg) })}</dt>
          <dd className="text-right font-semibold">{taka(payout)}</dd>
          <dt className="text-muted-foreground">{t("res.commission", { rate: taka(DATA.rates.shopPerKg) })}</dt>
          <dd className="text-right font-semibold">{taka(commission, 2)}</dd>
        </dl>
      </Card>

      <Card>
        <CardTitle className="mb-2">{t("res.sms", { name })}</CardTitle>
        <div className="max-w-[92%] rounded-2xl rounded-bl-sm bg-muted px-3.5 py-3 font-[family-name:var(--font-bangla)] leading-relaxed">{sms}</div>
        <p className="mt-1.5 text-xs text-muted-foreground">
          {t("res.smsMeta", { kg: kg.toFixed(2), amount: `Tk ${payout}`, month: `Tk ${monthIncome}` })}
        </p>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("res.ledger")}</CardTitle>
          <Badge variant="success">seq {num(D.ledger.seq)}</Badge>
        </CardHeader>
        <div className="font-mono text-xs break-all text-muted-foreground">prev_hash {D.ledger.prevHash}</div>
        <div className="mt-1.5 font-mono text-xs break-all">hash {D.ledger.hash}</div>
      </Card>

      <div className="grid gap-2 pt-1">
        <Button
          onClick={() => {
            reset();
            navigate("/shop");
          }}
        >
          {t("res.new")}
        </Button>
        {has("/passport") && (
          <Link to="/passport" className={buttonVariants({ variant: "outline" })}>
            {t("res.passport", { name })}
          </Link>
        )}
        {has("/audit") && (
          <Link to="/audit" className={buttonVariants({ variant: "outline" })}>
            {t("res.audit")}
          </Link>
        )}
        <Button
          variant="danger"
          onClick={() => {
            update({ resubmit: true });
            navigate("/shop/processing");
          }}
        >
          <TriangleAlert /> {t("res.fraudDemo")}
        </Button>
      </div>
    </Page>
  );
}
