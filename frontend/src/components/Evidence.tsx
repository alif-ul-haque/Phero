import { useTranslation } from "react-i18next";
import { Checks } from "@/components/Checks";
import { brandName, DetectionPhoto } from "@/components/DetectionPhoto";
import { STATUS_VARIANT } from "@/components/Ledger";
import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { reasonKey, severityOf } from "@/lib/agent";
import { dateTimeOf } from "@/lib/dropoff";
import { useFormat } from "@/lib/format";
import type { DropoffRec, Evidence } from "@/state/types";

function H3({ children }: { children: React.ReactNode }) {
  return <h3 className="mt-5 mb-2 text-xs font-bold tracking-wide text-muted-foreground uppercase">{children}</h3>;
}

/** Admin view of one drop-off the server's agent checked: both photos (boxes on the mat), the
    facts, the checks that did not pass with what was measured, brand shares and the ledger entry.
    `children` goes under the facts (the review decision). */
export function EvidenceDetail({ b, ev, children }: { b: DropoffRec; ev: Evidence; children?: React.ReactNode }) {
  const { t } = useTranslation();
  const { num, taka, digits } = useFormat();
  const flagged = ev.checks.filter((c) => c.result !== "pass");
  const passed = ev.checks.length - flagged.length;
  const facts: [string, string][] = [
    [t("adm.shopCollector"), `${b.shopName} · ${b.collectorName}`],
    [t("adm.time"), `${dateTimeOf(b.at)} ${new Date(b.at).getFullYear()}`],
    [t("adm.gps"), ev.gpsDistanceM == null ? "—" : t("adm.gpsFar", { m: digits(Math.round(ev.gpsDistanceM)) })],
    [t("adm.typed"), `${num(b.kg, 2)} kg`],
    [t("adm.payout"), b.tk ? `${taka(b.tk)} · ${b.reward === "bkash" ? "bKash" : "shop discount"} · ${b.payRef}` : t("adm.none")],
    ...(ev.retakes > 0 ? [[t("adm.retakes"), digits(ev.retakes)] as [string, string]] : []),
  ];

  return (
    <Card data-evidence={b.id}>
      <CardHeader>
        <CardTitle>{b.code ?? b.id}</CardTitle>
        <Badge variant={STATUS_VARIANT[b.status]}>{t(`status.${b.status}`)}</Badge>
      </CardHeader>
      <div className="grid grid-cols-2 gap-2">
        <figure>
          <DetectionPhoto src={ev.matUrl} detections={ev.detections} />
          <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("adm.matPhoto", { n: digits(ev.detections.length) })}</figcaption>
        </figure>
        <figure>
          {ev.scaleUrl ? (
            <img src={ev.scaleUrl} alt={t("shop.scale")} className="block w-full overflow-hidden rounded-xl border" />
          ) : (
            <div className="grid aspect-[4/3] place-items-center rounded-xl border bg-muted text-sm text-muted-foreground">{t("res.noPhoto")}</div>
          )}
          <figcaption className="mt-1 text-center text-xs text-muted-foreground">{t("adm.scalePhoto")}</figcaption>
        </figure>
      </div>

      <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
        {facts.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-muted-foreground">{k}</dt>
            <dd className="font-semibold">{v}</dd>
          </div>
        ))}
      </dl>

      {children}

      <H3>{t("adm.why")}</H3>
      <Checks
        items={[
          ...flagged.map((c) => ({
            state: severityOf(c.code) === "warn" ? ("warn" as const) : ("bad" as const),
            text: (
              <span data-check={c.code}>
                {t(reasonKey(c.code))}
                {c.value != null && c.threshold != null && (
                  <small className="block text-muted-foreground">{t("adm.measured", { value: num(c.value, 2), threshold: num(c.threshold, 2) })}</small>
                )}
              </span>
            ),
          })),
          ...(passed > 0 ? [{ state: "ok" as const, text: t("res.checksPassed", { n: digits(passed) }) }] : []),
        ]}
      />

      {ev.shares.length > 0 && (
        <>
          <H3>{t("res.brands")}</H3>
          <ul className="text-sm">
            {ev.shares.map((s, i) => (
              <li key={i} className="flex justify-between border-t py-1.5 first:border-t-0">
                <span>{s.brand ? brandName(s.brand) : t("res.unattributed")}</span>
                <span className="tabular-nums">
                  {num(s.sharePct, 1)}% · <b>{num(s.kg, 2)}</b> kg
                </span>
              </li>
            ))}
          </ul>
        </>
      )}

      {b.seq > 0 ? (
        <>
          <H3>{t("adm.ledgerEntry", { seq: num(b.seq) })}</H3>
          <div className="font-mono text-xs break-all text-muted-foreground">prev_hash {b.prev}</div>
          <div className="mt-1 font-mono text-xs break-all">hash {b.hash}</div>
        </>
      ) : (
        <p className="mt-5 text-xs text-muted-foreground">{t("adm.noLedger")}</p>
      )}
    </Card>
  );
}
