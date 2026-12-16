/* Wire types of the FastAPI backend (OpenAPI v0), written by hand from the Pydantic schemas in
   backend/src/phero/presentation/schemas/ (auth.py, shops.py, dropoffs.py, ledger.py, common.py).
   Decimals arrive as strings ("2.800"), times as ISO strings, ids as UUID strings.
   Replace with the generated schema.d.ts (openapi-typescript) once a running backend can serve
   /openapi.json to this machine; until then keep this file in step with the schemas by hand. */
import type { ReasonCode } from "@/lib/agent";

export type Role = "shopkeeper" | "brand" | "admin";
export type ShopStatusDto = "pending" | "approved" | "rejected" | "suspended";
export type RewardDto = "bkash" | "discount";
export type DropoffStatusDto =
  | "received"
  | "processing"
  | "retake_requested"
  | "held"
  | "blocked"
  | "approved"
  | "paid"
  | "payout_failed"
  | "rejected";
export type CheckResultDto = "pass" | "warn" | "hold" | "block";
export type DecimalStr = string;

/** RFC 9457 application/problem+json */
export interface ProblemDetail {
  type: string;
  title: string;
  status: number;
  detail: string;
  code: string;
  errors?: { loc: string[]; msg: string; type: string }[] | null;
}

// ---- auth.py
export interface OtpRequestResponse {
  challenge_id: string;
  expires_in_s: number;
  simulated: boolean;
  simulated_code: string | null;
}
export interface UserProfile {
  id: string;
  role: Role;
  display_name: string;
  phone: string | null;
  email: string | null;
  shop_id: string | null;
  company_id: string | null;
}
export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_s: number;
  user: UserProfile;
}

// ---- shops.py
export interface ShopCreateRequest {
  name: string;
  owner_name: string;
  phone: string;
  thana: string;
  address: string;
  lat: number;
  lng: number;
}
export interface ShopResponse extends ShopCreateRequest {
  id: string;
  code: string;
  status: ShopStatusDto;
  bin_capacity_kg: DecimalStr;
  bin_current_kg: DecimalStr;
  bin_fill_pct: DecimalStr;
  commission_bdt_per_kg: DecimalStr;
  applied_at: string;
  approved_at: string | null;
}
export interface ShopListResponse {
  items: ShopResponse[];
  next_cursor: string | null;
}
export interface CollectorCreateRequest {
  phone: string;
  name: string;
  payout_msisdn: string;
  reward_pref: RewardDto;
  consent_granted: boolean;
}
export interface CollectorResponse {
  id: string;
  code: string;
  phone: string;
  msisdn_masked: string;
  name: string;
  payout_msisdn: string;
  reward_pref: RewardDto;
  registered_shop_id: string;
  daily_cap_kg: DecimalStr;
  consent_at: string | null;
  created_at: string;
}
export interface CollectorListResponse {
  items: CollectorResponse[];
}
export interface CompanyResponse {
  id: string;
  name: string;
  kind: "producer" | "brand_owner" | "importer" | "pro";
  created_at: string;
}
export interface BrandUserResponse {
  id: string;
  company_id: string;
  email: string;
  display_name: string;
  created_at: string;
}

// ---- dropoffs.py
export interface DropoffAcceptedResponse {
  id: string;
  code: string;
  status: DropoffStatusDto;
  events_url: string;
}
export interface DropoffRef {
  id: string;
  code: string;
  name: string;
}
export interface DropoffCollectorRef extends DropoffRef {
  msisdn_masked: string;
}
export interface DropoffSummary {
  id: string;
  code: string;
  status: DropoffStatusDto;
  typed_kg: DecimalStr;
  reward: RewardDto;
  payout_bdt: DecimalStr | null;
  commission_bdt: DecimalStr | null;
  reasons: ReasonCode[];
  shop: DropoffRef;
  collector: DropoffCollectorRef;
  received_at: string;
  decided_at: string | null;
}
export interface DropoffListResponse {
  items: DropoffSummary[];
  next_cursor: string | null;
}
export interface DetectionItem {
  cls: string;
  conf: number;
  box: [number, number, number, number];
  brand: string | null;
  brand_conf: number | null;
  brand_source: "classifier" | "ocr" | "knn" | "unknown";
}
export interface BrandShareItem {
  brand: string | null;
  epr_category: string;
  items: number;
  share_pct: DecimalStr;
  kg: DecimalStr;
}
export interface IntegrityCheckItem {
  code: ReasonCode;
  result: CheckResultDto;
  value: unknown;
  threshold: unknown;
}
export interface LedgerRefItem {
  seq: number;
  event: string;
  prev_hash: string;
  hash: string;
}
export interface DropoffDetailResponse {
  id: string;
  code: string;
  status: DropoffStatusDto;
  typed_kg: DecimalStr;
  reward: RewardDto;
  all_items_on_mat: boolean;
  retakes: number;
  gps_lat: number | null;
  gps_lng: number | null;
  gps_distance_m: number | null;
  shop: DropoffRef;
  collector: DropoffCollectorRef;
  images: { kind: "mat" | "scale"; attempt: number; url: string; sha256: string }[];
  detections: DetectionItem[];
  shares: BrandShareItem[];
  checks: IntegrityCheckItem[];
  decision: { status: DropoffStatusDto; reasons: ReasonCode[]; decided_at: string | null };
  payout: { provider: string; amount_bdt: DecimalStr; ref: string | null; status: string; simulated: boolean } | null;
  commission_bdt: DecimalStr | null;
  ledger: LedgerRefItem[];
  model_versions: Record<string, string>;
  received_at: string;
}
export interface ReviewQueueResponse {
  items: DropoffDetailResponse[];
  next_cursor: string | null;
}

// ---- ledger.py
export interface LedgerVerifyResponse {
  ok: boolean;
  checked: number;
  first_broken_seq: number | null;
  latest_seq: number | null;
  latest_hash: string | null;
}
