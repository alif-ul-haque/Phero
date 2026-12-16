import { useState } from "react";
import { useTranslation } from "react-i18next";
import { errorText } from "@/api/messages";
import type { LedgerCheck } from "@/api/port";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { MatPhoto, ScalePhoto } from "@/components/art/MatPhoto";
import { Checks } from "@/components/Checks";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { checkChain, dateTimeOf } from "@/lib/dropoff";
import { fmt } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { CustodyState, DropoffRec, DropoffStatus } from "@/state/types";

/* Ledger building blocks shared by the admin console and the brand's read-only audit link. */

export const STATUS_VARIANT: Record<DropoffStatus, "success" | "warning" | "danger"> = {
  paid: "success",
  held: "warning",
  rejected: "danger",
  processing: "warning",
  retake: "warning",
  payout_failed: "danger",
};

const DOT: Record<CustodyState, string> = {
  done: "border-primary bg-primary",
  now: "border-warning bg-warning ring-4 ring-warning/25",
  next: "border-border bg-card",
};

function H3({ children }: { children: React.ReactNode }) {
  return <h3 className="mt-5 mb-2 text-xs font-bold tracking-wide text-muted-foreground uppercase">{children}</h3>;
}

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";

export function BatchTable({ rows, selected, onSelect }: { rows: DropoffRec[]; selected?: string; onSelect: (id: string) => void }) {
  return (
    <table className="w-full text-sm">
      <thead>
        <tr>
          <th className={th}>Batch</th>
          <th className={th}>Shop · collector</th>
          <th className={`${th} text-right`}>kg</th>
          <th className={th}>Status</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((b) => (
          <tr
            key={b.id}
            tabIndex={0}
            aria-selected={b.id === selected}
            onClick={() => onSelect(b.id)}
            onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onSelect(b.id)}
            className={cn(
              "cursor-pointer border-b hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-primary",
              b.id === selected && "bg-primary-soft hover:bg-primary-soft",
            )}
          >
            <td className="px-2 py-2">
              <b>{b.code ?? b.id}</b>
              <small className="block text-muted-foreground">{dateTimeOf(b.at)}</small>
            </td>
            <td className="px-2 py-2">
              {b.shopName}
              <small className="block text-muted-foreground">{b.collectorName}</small>
            </td>
            <td className="px-2 py-2 text-right tabular-nums">{fmt(b.kg, 2)}</td>
            <td className="px-2 py-2">
              <Badge variant={STATUS_VARIANT[b.status]}>{b.status}</Badge>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function BatchDetail({ b, children }: { b: DropoffRec; children?: React.ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Batch {b.id}</CardTitle>
        <Badge variant={STATUS_VARIANT[b.status]}>{b.status}</Badge>
      </CardHeader>
      <div className="grid grid-cols-2 gap-2">
        <figure>
          <MatPhoto boxes={b.status !== "rejected"} variant={b.photoVariant} className="block w-full overflow-hidden rounded-xl border" />
          <figcaption className="mt-1 text-center text-xs text-muted-foreground">Mat photo · sha256 {b.hash.slice(8, 16)}…</figcaption>
        </figure>
        <figure>
          <ScalePhoto kg={b.ocr} className="block w-full overflow-hidden rounded-xl border" />
          <figcaption className="mt-1 text-center text-xs text-muted-foreground">Scale photo · OCR {fmt(b.ocr, 2)} kg</figcaption>
        </figure>
      </div>

      <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
        {[
          ["Shop · collector", `${b.shopName} · ${b.collectorName}`],
          ["Time", `${dateTimeOf(b.at)} ${new Date(b.at).getFullYear()}`],
          ["GPS", b.gps],
          ["Typed weight", `${fmt(b.kg, 2)} kg`],
          ["Payout", b.tk ? `Tk ${b.tk} · ${b.reward === "bkash" ? "bKash" : "shop discount"} · ${b.payRef}` : "none"],
        ].map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-muted-foreground">{k}</dt>
            <dd className="font-semibold">{v}</dd>
          </div>
        ))}
      </dl>

      {children}

      <H3>Checks</H3>
      <Checks items={b.checks.map(([state, text]) => ({ state, text }))} />

      <H3>Ledger entry · seq {fmt(b.seq)}</H3>
      <div className="font-mono text-xs break-all text-muted-foreground">prev_hash {b.prev}</div>
      <div className="mt-1 font-mono text-xs break-all">hash {b.hash}</div>
      <p className="mt-1.5 text-xs text-muted-foreground">hash = SHA-256(prev_hash + entry JSON + SHA-256 of each photo)</p>

      <H3>Chain of custody</H3>
      <ol className="relative ml-1.5 border-l-2 border-border">
        {b.custody.map(([state, when, what], i) => (
          <li key={i} className="relative pb-3 pl-5 last:pb-0">
            <span className={cn("absolute top-1 -left-[7px] size-3 rounded-full border-2", DOT[state])} />
            <b className="block text-sm">{when}</b>
            <span className={cn("text-sm", state === "next" && "text-muted-foreground")}>{what}</span>
          </li>
        ))}
      </ol>
    </Card>
  );
}

type Verify = { state: "idle" } | { state: "running" } | { state: "done"; r: LedgerCheck } | { state: "error"; text: string };

/** GET /ledger/verify: walks the chain from seq 1 and checks every link. Without `verify` (the
    read-only audit link) it checks the links of the entries shown. */
export function VerifyCard({ entries, verify }: { entries: DropoffRec[]; verify?: () => Promise<LedgerCheck> }) {
  const { t } = useTranslation();
  const last = Math.max(0, ...entries.map((e) => e.seq));
  const [v, setV] = useState<Verify>({ state: "idle" });

  async function run() {
    setV({ state: "running" });
    try {
      // a short pause so the check is seen to run, as in Round 1
      const [r] = await Promise.all([verify ? verify() : Promise.resolve(checkChain(entries)), new Promise((ok) => setTimeout(ok, 700))]);
      setV({ state: "done", r });
    } catch (e) {
      setV({ state: "error", text: errorText(t, e) });
    }
  }

  const broken = v.state === "done" && !v.r.ok;
  const pct = v.state === "running" ? 90 : v.state === "done" ? 100 : 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Verify the ledger</CardTitle>
        <CardDescription className="font-mono">GET /ledger/verify</CardDescription>
      </CardHeader>
      <p className="text-sm text-muted-foreground">Recomputes every hash from seq 1 and compares the last one with the root published each night.</p>
      <div className="my-3 h-2.5 overflow-hidden rounded-full bg-muted">
        <div className={cn("h-full rounded-full transition-[width] duration-700", broken || v.state === "error" ? "bg-danger" : "bg-primary")} style={{ width: `${pct}%` }} />
      </div>
      <p className={cn("mb-3 min-h-10 text-sm", v.state === "done" && (broken ? "font-semibold text-danger" : "font-semibold text-primary-dark"), v.state === "error" && "text-danger")} role="status">
        {v.state === "idle" && last > 0 && `Last entry: seq ${fmt(last)}.`}
        {v.state === "running" && t("adm.verifyRunning")}
        {v.state === "done" && !broken && (
          <span className="inline-flex gap-1.5">
            <ShieldCheck className="size-4 shrink-0" /> {t("adm.verifyOk", { n: fmt(v.r.checked), seq: fmt(v.r.latestSeq ?? 0) })}
          </span>
        )}
        {v.state === "done" && broken && (
          <span className="inline-flex gap-1.5">
            <ShieldAlert className="size-4 shrink-0" /> {t("adm.verifyBroken", { seq: fmt(v.r.brokenAt ?? 0) })}
          </span>
        )}
        {v.state === "error" && v.text}
      </p>
      <Button size="sm" onClick={run} disabled={v.state === "running"}>
        Verify hash chain
      </Button>
    </Card>
  );
}

/** Batches on the left, the selected batch's evidence on the right. */
export function LedgerExplorer({
  entries,
  title = "Ledger entries",
  description,
  verify,
  detail = (b) => <BatchDetail b={b} />,
}: {
  entries: DropoffRec[];
  title?: string;
  description?: string;
  verify?: () => Promise<LedgerCheck>;
  /** how to show the selected batch (api mode loads its evidence) */
  detail?: (b: DropoffRec) => React.ReactNode;
}) {
  const [selected, setSelected] = useState(entries[0]?.id);
  const batch = entries.find((b) => b.id === selected) ?? entries[0];
  return (
    <div className="grid items-start gap-3.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
      <div className="space-y-3.5">
        <Card>
          <CardHeader>
            <CardTitle>{title}</CardTitle>
            <CardDescription>{description ?? "Click a row to see its evidence"}</CardDescription>
          </CardHeader>
          <div className="max-h-[520px] overflow-y-auto">
            <BatchTable rows={entries} selected={batch?.id} onSelect={setSelected} />
          </div>
        </Card>
        <VerifyCard entries={entries} verify={verify} />
      </div>
      {batch && detail(batch)}
    </div>
  );
}
