import { useTranslation } from "react-i18next";
import { Checks } from "@/components/Checks";
import { brandName, className, classColor, DetectionPhoto } from "@/components/DetectionPhoto";
import { StatusBanner } from "@/components/StatusBanner";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { reasonKey, severityOf } from "@/lib/agent";
import { useFormat } from "@/lib/format";
import type { DropoffRec, Evidence } from "@/state/types";
import { Retake } from "./Retake";

/** The result of a drop-off checked by the server's agent (api mode): what it saw (photo with
    boxes, plastic types, brand shares), the checks that did not pass, the money and the ledger. */
export function ApiResult({ rec, ev }: { rec: DropoffRec; ev: Evidence }) {
  const { t, i18n } = useTranslation();
  const { num, taka, digits } = useFormat();
  const lang = i18n.language === "bn" ? "bn" : "en";
  const counts = ev.detections.reduce<Record<string, number>>((acc, d) => ({ ...acc, [d.cls]: (acc[d.cls] ?? 0) + 1 }), {});
  const flagged = ev.checks.filter((c) => c.result !== "pass");
  const passed = ev.checks.length - flagged.length;
  const dup = rec.reasons?.some((c) => c === "DUP_EXACT" || c === "DUP_NEAR");

  return (
    <>
      {rec.status === "paid" && (
        <StatusBanner variant="ok" title={t("res.sent", { amount: taka(rec.tk), name: rec.collectorName })}>
          {t("res.sentSub", { ref: rec.payRef })}
          {ev.payoutSimulated && <> · {t("res.simulated")}</>}
        </StatusBanner>
      )}
      {rec.status === "processing" && <StatusBanner variant="warn" title={t("res.paying", { name: rec.collectorName })} />}
      {rec.status === "payout_failed" && <StatusBanner variant="bad" title={t("res.payFailed")} />}
      {rec.status === "retake" && (
        <>
          <StatusBanner variant="warn" title={t("res.retakeTitle")}>
            {t("res.retakeSub")}
          </StatusBanner>
          <Retake rec={rec} />
        </>
      )}
      {rec.status === "held" && (
        <StatusBanner variant="warn" title={t("held.title")}>
          {t("held.sub")}
        </StatusBanner>
      )}
      {rec.status === "rejected" && (
        <StatusBanner variant="bad" title={t(dup ? "blk.title" : "rej.title")}>
          {dup ? t("blk.retry") : t("rej.sub")}
        </StatusBanner>
      )}

      <div className="grid items-start gap-3.5 lg:grid-cols-2 lg:gap-5">
        <div className="space-y-3.5">
          <Card>
            <CardHeader>
              <CardTitle>{t("res.saw")}</CardTitle>
              <Badge>{rec.code ?? rec.id}</Badge>
            </CardHeader>
            <DetectionPhoto src={ev.matUrl} detections={ev.detections} />
            <p className="mt-2 text-sm text-muted-foreground">{t("res.found", { n: digits(ev.detections.length) })}</p>
            {Object.keys(counts).length > 0 && (
              <>
                <h3 className="mt-3.5 mb-2 text-sm font-bold">{t("res.types")}</h3>
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(counts).map(([cls, n]) => (
                    <span key={cls} className="inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-sm font-semibold">
                      <i className="inline-block size-2.5 rounded-[3px]" style={{ background: classColor(cls) }} />
                      {className(cls, lang)} <b>{digits(n)}</b>
                    </span>
                  ))}
                </div>
              </>
            )}
          </Card>

          {ev.shares.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>{t("res.brands")}</CardTitle>
                <span className="text-sm text-muted-foreground">{num(rec.kg, 2)} kg</span>
              </CardHeader>
              {ev.shares.map((s, i) => (
                <div key={`${s.brand ?? "none"}-${i}`} data-share={s.brand ?? "unattributed"} className="grid grid-cols-[1fr_56px_68px] items-center gap-x-2.5 border-t py-2 text-[15px] first:border-t-0">
                  <span>{s.brand ? brandName(s.brand) : t("res.unattributed")}</span>
                  <span className="text-right text-muted-foreground tabular-nums">{num(s.sharePct, 1)}%</span>
                  <span className="text-right tabular-nums">
                    <b>{num(s.kg, 2)}</b> kg
                  </span>
                </div>
              ))}
            </Card>
          )}
        </div>

        <div className="space-y-3.5">
          <Card>
            <CardTitle className="mb-2">{t("res.checks")}</CardTitle>
            <Checks
              items={[
                ...flagged.map((c) => ({ state: severityOf(c.code) === "warn" ? ("warn" as const) : ("bad" as const), text: t(reasonKey(c.code)) })),
                ...(passed > 0 ? [{ state: "ok" as const, text: t("res.checksPassed", { n: digits(passed) }) }] : []),
              ]}
            />
          </Card>

          {(rec.status === "paid" || rec.status === "processing") && (
            <Card>
              <CardHeader>
                <CardTitle>{t("res.money")}</CardTitle>
                {ev.payoutSimulated && <Badge variant="warning">{t("res.simulated")}</Badge>}
              </CardHeader>
              <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1.5 text-[15px]">
                <dt className="text-muted-foreground">{rec.collectorName}</dt>
                <dd className="text-right font-semibold">{taka(rec.tk)}</dd>
                <dt className="text-muted-foreground">{t("res.typed")}</dt>
                <dd className="text-right font-semibold">{num(rec.kg, 2)} kg</dd>
              </dl>
            </Card>
          )}

          {rec.seq > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>{t("res.ledger")}</CardTitle>
                <Badge variant="success">seq {num(rec.seq)}</Badge>
              </CardHeader>
              <div className="font-mono text-xs break-all text-muted-foreground">prev_hash {rec.prev}</div>
              <div className="mt-1.5 font-mono text-xs break-all">hash {rec.hash}</div>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
