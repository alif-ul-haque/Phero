import { useEffect, useRef, useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import { Page } from "@/components/layout/AppShell";
import { MatPhoto, ScalePhoto } from "@/components/art/MatPhoto";
import { Checks } from "@/components/Checks";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { BATCHES, type Batch, type BatchStatus, type CustodyState } from "@/data/audit";
import { DATA } from "@/data/sample";
import { fmt } from "@/lib/format";
import { cn } from "@/lib/utils";

/* Auditor / DoE view: open any batch to see its evidence, and re-check the hash chain. Sample data. */

const STATUS_VARIANT: Record<BatchStatus, "success" | "warning" | "danger"> = { paid: "success", held: "warning", rejected: "danger" };
const LAST_SEQ = DATA.company.evidence.lastSeq;
const TAMPERED_SEQ = 24602;

const DOT: Record<CustodyState, string> = {
  done: "border-primary bg-primary",
  now: "border-warning bg-warning ring-4 ring-warning/25",
  next: "border-border bg-card",
};

function H3({ children }: { children: React.ReactNode }) {
  return <h3 className="mt-5 mb-2 text-xs font-bold tracking-wide text-muted-foreground uppercase">{children}</h3>;
}

function BatchDetail({ b }: { b: Batch }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Batch {b.id}</CardTitle>
        <Badge variant={STATUS_VARIANT[b.status]}>{b.status}</Badge>
      </CardHeader>
      <div className="grid grid-cols-2 gap-2">
        <figure>
          <MatPhoto boxes={b.status !== "rejected"} className="block w-full overflow-hidden rounded-xl border" />
          <figcaption className="mt-1 text-center text-xs text-muted-foreground">Mat photo · sha256 {b.hash.slice(8, 16)}…</figcaption>
        </figure>
        <figure>
          <ScalePhoto kg={b.ocr} className="block w-full overflow-hidden rounded-xl border" />
          <figcaption className="mt-1 text-center text-xs text-muted-foreground">Scale photo · OCR {fmt(b.ocr, 2)} kg</figcaption>
        </figure>
      </div>

      <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
        {[
          ["Shop · picker", `${b.shop} · ${b.picker}`],
          ["Time", `${b.time} 2026`],
          ["GPS", b.gps],
          ["Typed weight", `${fmt(b.kg, 2)} kg`],
          ["Payout", b.tk ? `Tk ${b.tk} · ${b.ref} (simulated)` : "none"],
        ].map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-muted-foreground">{k}</dt>
            <dd className="font-semibold">{v}</dd>
          </div>
        ))}
      </dl>

      <H3>Checks</H3>
      <Checks items={b.checks.map(([state, text]) => ({ state, text }))} />

      <H3>Ledger entry · seq {fmt(b.seq)}</H3>
      <div className="font-mono text-xs break-all text-muted-foreground">prev_hash {b.prev}</div>
      <div className="mt-1 font-mono text-xs break-all">hash {b.hash}</div>
      <p className="mt-1.5 text-xs text-muted-foreground">hash = SHA-256(prev_hash + entry JSON + SHA-256 of each photo)</p>

      <H3>Chain of custody</H3>
      <ol className="relative ml-1.5 border-l-2 border-border">
        {b.custody.map(([state, when, what]) => (
          <li key={when + what} className="relative pb-3 pl-5 last:pb-0">
            <span className={cn("absolute top-1 -left-[7px] size-3 rounded-full border-2", DOT[state])} />
            <b className="block text-sm">{when}</b>
            <span className={cn("text-sm", state === "next" ? "text-muted-foreground" : "")}>{what}</span>
          </li>
        ))}
      </ol>
    </Card>
  );
}

type Verify = { state: "idle" } | { state: "running"; n: number; target: number } | { state: "ok" } | { state: "broken"; at: number };

function VerifyCard() {
  const [v, setV] = useState<Verify>({ state: "idle" });
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (v.state !== "running") return;
    if (v.n >= v.target) {
      setV(v.target === LAST_SEQ ? { state: "ok" } : { state: "broken", at: v.target });
      return;
    }
    timer.current = window.setTimeout(() => setV({ ...v, n: Math.min(v.n + 1650, v.target) }), 60);
    return () => window.clearTimeout(timer.current);
  }, [v]);

  const pct = v.state === "running" ? (v.n / LAST_SEQ) * 100 : v.state === "ok" ? 100 : v.state === "broken" ? (v.at / LAST_SEQ) * 100 : 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Verify the ledger</CardTitle>
        <span className="font-mono text-xs text-muted-foreground">GET /ledger/verify</span>
      </CardHeader>
      <p className="text-sm text-muted-foreground">Recomputes every hash from seq 1 and compares the last one with the root we publish each night.</p>
      <div className="my-3 h-2.5 overflow-hidden rounded-full bg-muted">
        <div
          className={cn("h-full rounded-full transition-[width] duration-75", v.state === "broken" ? "bg-danger" : "bg-primary")}
          style={{ width: `${pct}%` }}
        />
      </div>
      <p
        className={cn(
          "mb-3 min-h-10 text-sm",
          v.state === "ok" && "font-semibold text-primary-dark",
          v.state === "broken" && "font-semibold text-danger",
        )}
        role="status"
      >
        {v.state === "idle" && "Not run yet."}
        {v.state === "running" && `Recomputing… seq ${fmt(v.n)} of ${fmt(LAST_SEQ)}`}
        {v.state === "ok" && (
          <span className="inline-flex gap-1.5">
            <ShieldCheck className="size-4 shrink-0" /> Chain intact: {fmt(LAST_SEQ)} entries recomputed. The last hash matches the published daily root.
          </span>
        )}
        {v.state === "broken" && (
          <span className="inline-flex gap-1.5">
            <ShieldAlert className="size-4 shrink-0" /> Chain broken at seq {fmt(v.at)}: the stored hash does not match the recomputed one. Entries from
            here on cannot be trusted.
          </span>
        )}
      </p>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" onClick={() => setV({ state: "running", n: 0, target: LAST_SEQ })}>
          Verify hash chain
        </Button>
        <Button size="sm" variant="danger" onClick={() => setV({ state: "running", n: 0, target: TAMPERED_SEQ })}>
          Tamper demo: edit one old row
        </Button>
      </div>
    </Card>
  );
}

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";

export default function Auditor() {
  const [selected, setSelected] = useState("D-1043");
  const batch = BATCHES.find((b) => b.id === selected)!;

  return (
    <Page>
      <div className="mb-4">
        <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Auditor / DoE view</p>
        <h1 className="mt-0.5 mb-1 text-[1.6rem] font-bold">Drop-off batches and ledger</h1>
        <p className="text-muted-foreground">Open any batch to see its evidence. Anyone can re-check the hash chain. Sample data.</p>
      </div>

      <div className="grid items-start gap-3.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <div className="space-y-3.5">
          <Card>
            <CardHeader>
              <CardTitle>Recent batches</CardTitle>
              <CardDescription>Click a row</CardDescription>
            </CardHeader>
            <table className="w-full text-sm">
              <thead>
                <tr>
                  <th className={th}>Batch</th>
                  <th className={th}>Shop</th>
                  <th className={`${th} text-right`}>kg</th>
                  <th className={th}>Status</th>
                </tr>
              </thead>
              <tbody>
                {BATCHES.map((b) => (
                  <tr
                    key={b.id}
                    tabIndex={0}
                    aria-selected={b.id === selected}
                    onClick={() => setSelected(b.id)}
                    onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && setSelected(b.id)}
                    className={cn("cursor-pointer border-b hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-primary", b.id === selected && "bg-primary-soft hover:bg-primary-soft")}
                  >
                    <td className="px-2 py-2">
                      <b>{b.id}</b>
                      <small className="block text-muted-foreground">{b.time}</small>
                    </td>
                    <td className="px-2 py-2">
                      {b.shop}
                      <small className="block text-muted-foreground">{b.picker}</small>
                    </td>
                    <td className="px-2 py-2 text-right tabular-nums">{fmt(b.kg, 2)}</td>
                    <td className="px-2 py-2">
                      <Badge variant={STATUS_VARIANT[b.status]}>{b.status}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          <VerifyCard />
        </div>
        <BatchDetail b={batch} />
      </div>
    </Page>
  );
}
