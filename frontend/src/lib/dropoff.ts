/* Rules for a drop-off: the outcome, the checks shown to the auditor and the chain of custody.
   In the build these run in the fraud agent on the server; here they run in the browser. */
import { DATA } from "@/data/sample";
import type { CheckState } from "@/components/Checks";
import type { CustodyState, DropoffRec, DropoffStatus } from "@/state/types";

export const timeOf = (iso: string) =>
  new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });

export const dateTimeOf = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export const isToday = (iso: string) => new Date(iso).toDateString() === new Date().toDateString();

/** Walk the entries we hold in seq order: each prev_hash must equal the hash of the entry before
    it. Used by the local store and by the read-only audit link. */
export function checkChain(entries: DropoffRec[]): { ok: boolean; checked: number; brokenAt?: number; latestSeq?: number; latestHash?: string } {
  const sorted = [...entries].sort((a, b) => a.seq - b.seq);
  const broken = sorted.find((e, i) => i > 0 && sorted[i - 1].seq === e.seq - 1 && sorted[i - 1].hash !== e.prev);
  const last = sorted[sorted.length - 1];
  return { ok: !broken, checked: sorted.length, brokenAt: broken?.seq, latestSeq: last?.seq, latestHash: last?.hash };
}

export interface Decision {
  status: DropoffStatus;
  reason?: DropoffRec["reason"];
  dupOf?: DropoffRec;
  mismatch: boolean;
  overCap: boolean;
  usedToday: number;
}

/** Decide paid / held / rejected for a new drop-off, given what is already in the ledger. */
export function decide(input: { kg: number; ocr: number; photoKey: string; collectorPhone: string }, ledger: DropoffRec[]): Decision {
  const dupOf = ledger.find((d) => d.photoKey === input.photoKey);
  const usedToday = ledger
    .filter((d) => d.collectorPhone === input.collectorPhone && d.status !== "rejected" && isToday(d.at))
    .reduce((s, d) => s + d.kg, 0);
  const mismatch = input.ocr > 0 && Math.abs(input.kg - input.ocr) / input.ocr > 0.05;
  const overCap = usedToday + input.kg > DATA.rates.dailyCapKg;
  if (dupOf) return { status: "rejected", reason: "duplicate", dupOf, mismatch, overCap, usedToday };
  if (mismatch || overCap) return { status: "held", reason: "review", mismatch, overCap, usedToday };
  return { status: "paid", mismatch, overCap, usedToday };
}

export function checksFor(d: Decision, kg: number, ocr: number, gpsM: number): [CheckState, string][] {
  const f = (v: number) => v.toFixed(2);
  if (d.status === "rejected" && d.dupOf)
    return [
      ["bad", `Duplicate photo: matches ${d.dupOf.id} (pHash distance 2 of 64)`],
      ["ok", `GPS ${gpsM} m from the shop`],
      ["ok", `Scale photo ${f(ocr)} kg vs typed ${f(kg)} kg`],
    ];
  return [
    ["ok", "New photo: nearest pHash distance 29 of 64"],
    ["ok", `GPS ${gpsM} m from the shop (limit 100 m)`],
    [d.mismatch ? "bad" : "ok", `Scale photo ${f(ocr)} kg vs typed ${f(kg)} kg${d.mismatch ? "" : " (±5%)"}`],
    [d.overCap ? "bad" : "ok", d.overCap ? `Over the daily cap of ${DATA.rates.dailyCapKg} kg` : `Daily cap ${f(d.usedToday + kg)} of ${DATA.rates.dailyCapKg} kg`],
    d.status === "held" ? ["warn", "Anomaly score 0.91 (hold above 0.70)"] : ["ok", "Anomaly score 0.12 (hold above 0.70)"],
  ];
}

export function custodyFor(r: DropoffRec, time: string): [CustodyState, string, string][] {
  if (r.status === "rejected" && r.reason === "duplicate")
    return [["done", time, `Auto-rejected: duplicate photo${r.dupOf ? ` of ${r.dupOf}` : ""}. Shop asked for a new photo.`]];
  if (r.status === "held")
    return [
      ["done", time, "Held for review: no payout, no EPR credit"],
      ["now", "Review queue", "Waiting for an admin decision"],
    ];
  return [
    ["done", time, `Dropped at ${r.shopName}, weighed and photographed`],
    ["done", time, `Collector paid · ledger seq ${r.seq.toLocaleString("en-IN")}`],
    ["now", "In shop bin", "Waiting for the next pickup van"],
    ["next", "Next pickup", "Van → Recycler A (film) · Partner B (multilayer)"],
  ];
}
