import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useSuspenseQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Loader2 } from "lucide-react";
import { api, type DetectorClass, type Dropoff, type EprCategory, type Photo } from "@/api";
import { q, useChange, useErrorText, useMyShop } from "@/api/hooks";
import { Checks } from "@/components/Checks";
import { DemoRetake } from "@/components/DemoPhotos";
import { Page } from "@/components/layout/Page";
import { MatView, PhotoFigure, photoOf } from "@/components/MatView";
import { PhotoButton } from "@/components/PhotoButton";
import { StatusBanner } from "@/components/StatusBanner";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { reasonKey } from "@/lib/agent";
import { brandColour, brandName } from "@/lib/brands";
import { toBanglaDigits, useFormat } from "@/lib/format";
import { CATEGORIES, CLASSES } from "@/lib/plastic";

const BANNER = {
  paid: "ok",
  received: "warn",
  processing: "warn",
  approved: "warn",
  retake_requested: "warn",
  held: "warn",
  payout_failed: "warn",
  blocked: "bad",
  rejected: "bad",
} as const;

function Banner({ d }: { d: Dropoff }) {
  const { t } = useTranslation();
  const { taka } = useFormat();
  const { payout, collector, shop, status } = d;
  if (status === "paid" && payout) {
    const discount = d.reward === "discount";
    const values = { amount: taka(Number(payout.amount_bdt)), name: collector.name, shop: shop.name, ref: payout.ref };
    return (
      <StatusBanner variant="ok" title={t(discount ? "res.sentDiscount" : "res.sent", values)}>
        {t(discount ? "res.discountSub" : "res.sentSub", values)}
        {payout.simulated && <> · {t("res.simulated")}</>}
        {d.ledger.some((e) => e.event === "REVIEW_DECIDED") && <> · {t("res.approved")}</>}
      </StatusBanner>
    );
  }
  return (
    <StatusBanner variant={BANNER[status]} title={t(`view.${status}`)}>
      {t(`view.${status}Sub`)}
    </StatusBanner>
  );
}

/** Why it stopped, in words, and what to do now. */
function Reasons({ d }: { d: Dropoff }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const errorText = useErrorText();
  const { digits } = useFormat();
  const [photo, setPhoto] = useState<Photo | null>(null);
  const [sent, setSent] = useState(0);
  const retake = useChange((mat: Photo) => api.retake(d.id, mat, setSent));
  const send = (mat: Photo) => {
    setPhoto(mat);
    setSent(0);
    retake.mutate(mat, { onSuccess: () => navigate(`/shop/processing/${d.id}`, { state: "retake" }) });
  };
  return (
    <Card data-testid="reasons">
      <CardTitle className="mb-2">{t("view.why")}</CardTitle>
      <ul className="list-disc space-y-1 pl-5">
        {d.decision.reasons.map((r) => (
          <li key={r}>{t(reasonKey(r))}</li>
        ))}
      </ul>
      {d.status === "retake_requested" ? (
        <div className="mt-4 space-y-3">
          {photo && <img src={photo.src} alt="" className="w-full rounded-xl border" />}
          {retake.isPending ? (
            <p className="flex items-center gap-2 font-semibold">
              <Loader2 className="size-4 animate-spin" /> {sent > 0 && sent < 1 ? t("shop.uploading", { pct: digits(Math.round(sent * 100)) }) : t("shop.sending")}
            </p>
          ) : (
            <div className="flex flex-wrap items-center gap-3">
              <PhotoButton kind="mat" primary label={t("blk.new")} onPhoto={send} />
              <DemoRetake onPick={send} />
            </div>
          )}
          {retake.error && <p className="text-sm font-semibold text-danger">{errorText(retake.error)}</p>}
        </div>
      ) : (
        <p className="mt-2.5 text-muted-foreground">{t(d.status === "held" ? "held.next" : "view.nothingSent")}</p>
      )}
    </Card>
  );
}

function Chip({ colour, label, value }: { colour?: string; label: string; value: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-sm font-semibold">
      <i className="inline-block size-2.5 rounded-[3px]" style={{ background: colour }} />
      {label} <b>{value}</b>
    </span>
  );
}

function Saw({ d }: { d: Dropoff }) {
  const { t, i18n } = useTranslation();
  const { digits } = useFormat();
  const lang = i18n.language === "bn" ? "bn" : "en";
  const [boxes, setBoxes] = useState(true);
  const counts = new Map<DetectorClass, number>();
  for (const { cls } of d.detections) counts.set(cls, (counts.get(cls) ?? 0) + 1);
  const mat = photoOf(d, "mat");
  const scale = photoOf(d, "scale");
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("res.saw")}</CardTitle>
        <Badge>{d.code}</Badge>
      </CardHeader>
      {mat && <MatView src={mat.url} detections={boxes ? d.detections : []} />}
      {d.detections.length > 0 ? (
        <>
          <div className="mt-2 flex items-start justify-between gap-3 text-sm text-muted-foreground">
            <span>{t("res.sawSub", { n: digits(d.detections.length) })}</span>
            <button type="button" className="shrink-0 font-semibold text-primary" onClick={() => setBoxes((b) => !b)}>
              {t(boxes ? "res.hideBoxes" : "res.showBoxes")}
            </button>
          </div>
          <h3 className="mt-3.5 mb-2 text-sm font-bold">{t("res.types")}</h3>
          <div className="flex flex-wrap gap-1.5">
            {[...counts].map(([c, n]) => (
              <Chip key={c} colour={CLASSES[c].colour} label={CLASSES[c][lang]} value={digits(n)} />
            ))}
          </div>
        </>
      ) : (
        <p className="mt-2 text-sm text-muted-foreground">{t(api.mode === "local" ? "res.noServer" : "res.noItems")}</p>
      )}
      {scale && (
        <div className="mt-3.5 max-w-[220px]">
          <PhotoFigure src={scale.url} caption={t("shop.scale")} />
        </div>
      )}
    </Card>
  );
}

function Split({ d }: { d: Dropoff }) {
  const { t, i18n } = useTranslation();
  const { num } = useFormat();
  const bn = i18n.language === "bn";
  const byBrand = new Map<string | null, { pct: number; kg: number; items: number }>();
  const byCategory = new Map<EprCategory, number>();
  for (const s of d.shares) {
    const b = byBrand.get(s.brand ?? null) ?? { pct: 0, kg: 0, items: 0 };
    byBrand.set(s.brand ?? null, { pct: b.pct + Number(s.share_pct), kg: b.kg + Number(s.kg), items: b.items + s.items });
    byCategory.set(s.epr_category, (byCategory.get(s.epr_category) ?? 0) + Number(s.kg));
  }
  // The biggest first; what nobody is billed for comes last
  const rows = [...byBrand].sort(([a, x], [b, y]) => Number(a === null) - Number(b === null) || y.kg - x.kg);
  return (
    <Card data-testid="split">
      <CardHeader>
        <CardTitle>{t("res.brands")}</CardTitle>
        <span className="text-sm text-muted-foreground">{num(Number(d.typed_kg), 2)} kg</span>
      </CardHeader>
      {rows.map(([brand, { pct, kg }]) => (
        <div key={brand ?? "none"} className="grid grid-cols-[1fr_56px_68px] items-center gap-x-2.5 gap-y-1 border-t py-2 text-[15px] first-of-type:border-t-0">
          <div className="flex min-w-0 items-center gap-2">
            <i className="inline-block size-2.5 shrink-0 rounded-[3px]" style={{ background: brandColour(brand) }} />
            <span>{brand ? brandName(brand, bn) : t("res.unattributed")}</span>
          </div>
          <div className="text-right text-muted-foreground tabular-nums">{num(pct, 1)}%</div>
          <div className="text-right tabular-nums">
            <b>{num(kg, 2)}</b> kg
          </div>
          <div className="col-span-3 h-1.5 overflow-hidden rounded-full bg-muted">
            <div className="h-full rounded-full" style={{ width: `${pct}%`, background: brandColour(brand) }} />
          </div>
        </div>
      ))}
      <h3 className="mt-3.5 mb-2 text-sm font-bold">{t("res.cats")}</h3>
      <div className="flex flex-wrap gap-1.5">
        {[...byCategory].map(([c, kg]) => (
          <Chip key={c} colour={CATEGORIES[c].colour} label={CATEGORIES[c][bn ? "bn" : "en"]} value={`${num(kg, 2)} kg`} />
        ))}
      </div>
    </Card>
  );
}

/** The same words as the server sends (backend: domain/services/sms_templates.py). */
function smsText(d: Dropoff) {
  if (d.status === "held") return `ফেরো (${d.code}): আপনার জমাটি যাচাইয়ের জন্য অপেক্ষমাণ আছে। অনুমোদনের পর টাকা পাঠানো হবে।`;
  if (d.status === "blocked" || d.status === "rejected") return `ফেরো (${d.code}): আপনার জমাটি অনুমোদিত হয়নি। কোনো টাকা পাঠানো হয়নি।`;
  if (d.status !== "paid" || !d.payout) return null;
  const kg = toBanglaDigits(Number(d.typed_kg));
  const taka = toBanglaDigits(Math.round(Number(d.payout.amount_bdt)));
  return `ফেরো (${d.code}): ${kg} কেজি প্লাস্টিক যাচাই হয়েছে। ${taka} টাকা পাঠানো হয়েছে।${d.payout.simulated ? " [সিমুলেটেড]" : ""}`;
}

function Money({ d }: { d: Dropoff }) {
  const { t } = useTranslation();
  const { taka } = useFormat();
  const shop = useMyShop();
  const paid = Number(d.payout!.amount_bdt);
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("res.money")}</CardTitle>
        {d.payout!.simulated && <Badge>{t("res.simulated")}</Badge>}
      </CardHeader>
      <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1.5 text-[15px]">
        <dt className="text-muted-foreground">{t("res.payout", { rate: taka(Math.round(paid / Number(d.typed_kg))) })}</dt>
        <dd className="text-right font-semibold">{taka(paid)}</dd>
        <dt className="text-muted-foreground">{t("res.commission", { rate: taka(Number(shop.commission_bdt_per_kg)) })}</dt>
        <dd className="text-right font-semibold">{taka(Number(d.commission_bdt ?? 0), 2)}</dd>
      </dl>
    </Card>
  );
}

export default function DropoffView() {
  const { id = "" } = useParams();
  const { t } = useTranslation();
  const { num } = useFormat();
  const { data: d } = useSuspenseQuery(q.dropoff(id));
  const sms = smsText(d);

  return (
    <Page phone className="space-y-3.5">
      <div data-testid="result" data-status={d.status}>
        <Banner d={d} />
      </div>
      <div className="grid items-start gap-3.5 lg:grid-cols-2 lg:gap-5">
        <div className="space-y-3.5">
          <Saw d={d} />
          {d.shares.length > 0 && <Split d={d} />}
        </div>
        <div className="space-y-3.5">
          {d.decision.reasons.length > 0 && d.status !== "paid" && <Reasons d={d} />}
          {d.checks.length > 0 && (
            <Card>
              <CardTitle className="mb-2">{t("res.checks")}</CardTitle>
              <Checks items={d.checks} />
            </Card>
          )}
          {d.payout && <Money d={d} />}
          {sms && (
            <Card>
              <CardTitle className="mb-2">{t("res.sms", { name: d.collector.name })}</CardTitle>
              <div className="max-w-[92%] rounded-2xl rounded-bl-sm bg-muted px-3.5 py-3 font-[family-name:var(--font-bangla)] leading-relaxed">{sms}</div>
            </Card>
          )}
          {d.ledger.length > 0 && (
            <Card>
              <CardTitle className="mb-2">{t("res.ledger")}</CardTitle>
              {d.ledger.map((e) => (
                <div key={e.seq} className="border-t py-2 first-of-type:border-t-0">
                  <Badge variant="success">#{num(e.seq)}</Badge> <small>{t(`ledger.${e.event}`)}</small>
                  <div className="mt-1 font-mono text-xs break-all text-muted-foreground">{e.hash}</div>
                </div>
              ))}
            </Card>
          )}
        </div>
      </div>
      <div className="grid gap-2 pt-1 lg:flex lg:flex-wrap lg:items-center">
        <Link to="/shop/new" className={buttonVariants()}>
          {t("res.new")}
        </Link>
        <Link to={`/shop/collectors/${d.collector.id}`} className={buttonVariants({ variant: "outline" })}>
          {t("res.passport", { name: d.collector.name })}
        </Link>
        <Link to="/shop" className={buttonVariants({ variant: "ghost" })}>
          {t("res.home")}
        </Link>
      </div>
    </Page>
  );
}
