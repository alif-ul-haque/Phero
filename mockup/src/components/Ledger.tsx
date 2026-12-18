import { Suspense, useState } from "react";
import { useMutation, useSuspenseQuery, type UseSuspenseQueryOptions } from "@tanstack/react-query";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import type { Dropoff, DropoffSummary, LedgerCheck } from "@/api";
import { useErrorText } from "@/api/hooks";
import { Checks } from "@/components/Checks";
import { Failure } from "@/components/Failure";
import { PhotoFigure, photoOf } from "@/components/MatView";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { brandColour, brandName } from "@/lib/brands";
import { fmt } from "@/lib/format";
import { CATEGORIES } from "@/lib/plastic";
import { STATUS_VARIANT, statusText } from "@/lib/status";
import { dateTimeOf } from "@/lib/time";
import { cn } from "@/lib/utils";

/* Ledger building blocks shared by the admin console and the brand's read-only audit link. */

const EVENTS: Record<Dropoff["ledger"][number]["event"], string> = {
  DROPOFF_ACCEPTED: "Drop-off accepted",
  DROPOFF_HELD: "Held for a person: no payout, no EPR credit",
  DROPOFF_BLOCKED: "Blocked: no payout, no EPR credit",
  REVIEW_DECIDED: "Decided by an admin",
  PAYOUT_SENT: "Collector paid",
  PICKUP_COLLECTED: "Collected from the shop bin",
  BATCH_DELIVERED: "Delivered to the recycler",
};

export function StatusTag({ status }: { status: DropoffSummary["status"] }) {
  return <Badge variant={STATUS_VARIANT[status]}>{statusText(status)}</Badge>;
}

function H3({ children }: { children: React.ReactNode }) {
  return <h3 className="mt-5 mb-2 text-xs font-bold tracking-wide text-muted-foreground uppercase">{children}</h3>;
}

const th = "border-b px-2 py-1.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase";

export function BatchTable({ rows, selected, onSelect }: { rows: Omit<DropoffSummary, "payout_bdt">[]; selected?: string; onSelect: (id: string) => void }) {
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
              <b>{b.code}</b>
              <small className="block text-muted-foreground">{dateTimeOf(b.received_at)}</small>
            </td>
            <td className="px-2 py-2">
              {b.shop.name}
              <small className="block text-muted-foreground">{b.collector.name}</small>
            </td>
            <td className="px-2 py-2 text-right tabular-nums">{fmt(Number(b.typed_kg), 2)}</td>
            <td className="px-2 py-2">
              <StatusTag status={b.status} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function BatchDetail({ b, children }: { b: Dropoff; children?: React.ReactNode }) {
  const mat = photoOf(b, "mat");
  const scale = photoOf(b, "scale");
  const read = b.checks.find((c) => c.code === "SCALE_MISMATCH")?.value;
  const facts: [string, string][] = [
    ["Shop · collector", `${b.shop.name} · ${b.collector.name} (${b.collector.msisdn_masked})`],
    ["Time", `${dateTimeOf(b.received_at)} ${new Date(b.received_at).getFullYear()}`],
    ["GPS", b.gps_lat != null && b.gps_lng != null ? `${b.gps_lat.toFixed(5)}, ${b.gps_lng.toFixed(5)} · ${Math.round(b.gps_distance_m ?? 0)} m from shop` : "not available"],
    ["Typed weight", `${fmt(Number(b.typed_kg), 2)} kg`],
    ["Payout", b.payout ? `Tk ${fmt(Number(b.payout.amount_bdt))} · ${b.reward === "bkash" ? "bKash" : "shop discount"} · ${b.payout.ref ?? b.payout.status}${b.payout.simulated ? " · simulated" : ""}` : "none"],
  ];
  return (
    <Card data-testid="batch-detail">
      <CardHeader>
        <CardTitle>Batch {b.code}</CardTitle>
        <StatusTag status={b.status} />
      </CardHeader>
      <div className="grid grid-cols-2 items-start gap-2">
        {mat && <PhotoFigure src={mat.url} detections={b.detections} caption={`Mat photo · sha256 ${mat.sha256.slice(0, 8)}…`} />}
        {scale && <PhotoFigure src={scale.url} caption={read ? `Scale photo · reads ${read} kg` : "Scale photo"} />}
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

      {b.shares.length > 0 && (
        <>
          <H3>Brand split</H3>
          <ul className="grid gap-x-6 text-sm sm:grid-cols-2">
            {b.shares.map((s) => (
              <li key={`${s.brand}-${s.epr_category}`} className="flex items-center gap-2 py-0.5">
                <i className="size-2.5 shrink-0 rounded-[3px]" style={{ background: brandColour(s.brand) }} />
                <span className="flex-1">
                  {s.brand ? brandName(s.brand) : "Unattributed"} <small className="text-muted-foreground">{CATEGORIES[s.epr_category].en}</small>
                </span>
                <span className="tabular-nums">{fmt(Number(s.kg), 2)} kg</span>
              </li>
            ))}
          </ul>
        </>
      )}

      <H3>Checks</H3>
      <Checks items={b.checks} />

      <H3>Ledger entries</H3>
      <ol className="relative ml-1.5 border-l-2 border-border">
        {b.ledger.map((e) => (
          <li key={e.seq} className="relative pb-3 pl-5 last:pb-0">
            <span className="absolute top-1 -left-[7px] size-3 rounded-full border-2 border-primary bg-primary" />
            <b className="block text-sm">
              #{fmt(e.seq)} · {EVENTS[e.event]}
            </b>
            <span className="block font-mono text-xs break-all text-muted-foreground">prev_hash {e.prev_hash}</span>
            <span className="block font-mono text-xs break-all">hash {e.hash}</span>
          </li>
        ))}
      </ol>
      <p className="mt-1.5 text-xs text-muted-foreground">Every hash covers the entry and the hash before it, so no old entry can be changed unseen.</p>
    </Card>
  );
}

/** Asks for the whole chain to be checked again. */
export function VerifyCard({ verify }: { verify: () => Promise<LedgerCheck> }) {
  const errorText = useErrorText();
  const { mutate, data, error, isPending } = useMutation({ mutationFn: verify });
  return (
    <Card>
      <CardTitle className="mb-2">Verify the ledger</CardTitle>
      <p className="text-sm text-muted-foreground">Goes through the chain from the first entry and checks that every hash still fits.</p>
      <p className={cn("my-3 min-h-10 text-sm font-semibold", data?.ok && "text-primary-dark", (error || data?.ok === false) && "text-danger")} role="status" data-testid="verify-result">
        {isPending && "Checking…"}
        {error && errorText(error)}
        {data && (
          <span className="inline-flex gap-1.5">
            {data.ok ? <ShieldCheck className="size-4 shrink-0" /> : <ShieldAlert className="size-4 shrink-0" />}
            {data.ok
              ? `Chain intact: ${fmt(data.checked)} entries checked. Last hash ${data.latest_hash?.slice(0, 12) ?? "none"}…`
              : `Chain broken${data.first_broken_seq ? ` at entry ${fmt(data.first_broken_seq)}` : ""}. Entries from here on cannot be trusted.`}
          </span>
        )}
      </p>
      <Button size="sm" onClick={() => mutate()} disabled={isPending}>
        Verify hash chain
      </Button>
    </Card>
  );
}

type Load = (id: string) => Pick<UseSuspenseQueryOptions<Dropoff, Error, Dropoff, string[]>, "queryKey"> & { queryFn?: unknown };

function Loaded({ id, load }: { id: string; load: Load }) {
  const { data } = useSuspenseQuery(load(id) as UseSuspenseQueryOptions<Dropoff, Error, Dropoff, string[]>);
  return <BatchDetail b={data} />;
}

/** Batches on the left, the selected batch's evidence on the right. */
export function LedgerExplorer({ rows, load, verify, title = "Drop-offs" }: { rows: DropoffSummary[]; load: Load; verify: () => Promise<LedgerCheck>; title?: string }) {
  const [selected, setSelected] = useState(rows[0]?.id);
  const id = selected ?? rows[0]?.id;
  return (
    <div className="grid items-start gap-3.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
      <div className="space-y-3.5">
        <Card>
          <CardHeader>
            <CardTitle>{title}</CardTitle>
            <CardDescription>Click a row to see its evidence</CardDescription>
          </CardHeader>
          {rows.length === 0 && <p className="text-sm text-muted-foreground">No drop-offs yet.</p>}
          <div className="max-h-[520px] overflow-y-auto">
            <BatchTable rows={rows} selected={id} onSelect={setSelected} />
          </div>
        </Card>
        <VerifyCard verify={verify} />
      </div>
      {id && (
        <Failure key={id}>
          <Suspense fallback={<Card className="text-sm text-muted-foreground">…</Card>}>
            <Loaded id={id} load={load} />
          </Suspense>
        </Failure>
      )}
    </div>
  );
}
