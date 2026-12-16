/* Maps the backend's drop-off answers (dto.ts) to the DropoffRec the screens use. Fields the API
   does not have (Round-1 photo variant, custody chain) get neutral values; the API's own findings
   go into `evidence`. */
import type { DropoffRec, DropoffStatus } from "@/state/types";
import type { DropoffDetailResponse, DropoffStatusDto, DropoffSummary } from "./dto";

export const STATUS: Record<DropoffStatusDto, DropoffStatus> = {
  received: "processing",
  processing: "processing",
  retake_requested: "retake",
  held: "held",
  blocked: "rejected",
  approved: "processing", // approved, payment on its way
  paid: "paid",
  payout_failed: "payout_failed",
  rejected: "rejected",
};

const num = (v: string | null | undefined) => (v == null ? 0 : Number(v));

function base(r: DropoffSummary | DropoffDetailResponse): DropoffRec {
  const reasons = "reasons" in r ? r.reasons : r.decision.reasons;
  const status = STATUS[r.status];
  return {
    id: r.id,
    code: r.code,
    at: r.received_at,
    shopId: r.shop.id,
    shopName: r.shop.name,
    collectorPhone: r.collector.msisdn_masked,
    collectorName: r.collector.name,
    kg: num(r.typed_kg),
    ocr: 0, // the scale reading is inside the agent's checks, not a field
    status,
    reason: reasons.some((c) => c === "DUP_EXACT" || c === "DUP_NEAR") ? "duplicate" : status === "held" ? "review" : undefined,
    tk: "payout_bdt" in r ? num(r.payout_bdt) : num(r.payout?.amount_bdt),
    commission: num(r.commission_bdt),
    reward: r.reward,
    payRef: "—",
    photoKey: "",
    photoVariant: "A",
    gps: "",
    seq: 0,
    prev: "",
    hash: "",
    checks: [],
    custody: [],
    reasons,
  };
}

export const toDropoffSummary = (r: DropoffSummary): DropoffRec => base(r);

export function toDropoffDetail(r: DropoffDetailResponse): DropoffRec {
  const rec = base(r);
  const last = r.ledger[r.ledger.length - 1];
  const latest = (kind: "mat" | "scale") =>
    r.images.filter((i) => i.kind === kind).sort((a, b) => b.attempt - a.attempt)[0]?.url;
  return {
    ...rec,
    payRef: r.payout?.ref ?? "—",
    photoKey: r.images.find((i) => i.kind === "mat")?.sha256 ?? "",
    gps: r.gps_distance_m == null ? "" : `${Math.round(r.gps_distance_m)} m from shop`,
    seq: last?.seq ?? 0,
    prev: last?.prev_hash ?? "",
    hash: last?.hash ?? "",
    evidence: {
      matUrl: latest("mat"),
      scaleUrl: latest("scale"),
      detections: r.detections.map((d) => ({ cls: d.cls, conf: d.conf, box: d.box, brand: d.brand })),
      shares: r.shares.map((s) => ({ brand: s.brand, category: s.epr_category, items: s.items, sharePct: num(s.share_pct), kg: num(s.kg) })),
      checks: r.checks.map((c) => ({
        code: c.code,
        result: c.result,
        value: typeof c.value === "number" ? c.value : undefined,
        threshold: typeof c.threshold === "number" ? c.threshold : undefined,
      })),
      retakes: r.retakes,
      gpsDistanceM: r.gps_distance_m,
      payoutSimulated: r.payout?.simulated,
    },
  };
}
