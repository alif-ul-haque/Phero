import type { CheckState } from "@/components/Checks";
import type { ReasonCode } from "@/lib/agent";

export type Role = "shopkeeper" | "brand" | "admin";
export type Reward = "bkash" | "discount";

export type ShopStatus = "pending" | "approved" | "rejected" | "suspended"; // suspended: api mode only
export interface ShopRec {
  id: string;
  /** Short code shown to people, e.g. S-014 (api mode; in local mode the id is the code) */
  code?: string;
  name: string;
  owner: string;
  phone: string;
  thana: string;
  address: string;
  status: ShopStatus;
  appliedAt: string; // ISO
  lat: number;
  lng: number;
  binFill: number; // % of the 50 L bin
  pickupBooked: boolean;
}

/** Waste pickers and households. They never log in: the shop registers them by phone. */
export interface Collector {
  phone: string;
  name: string;
  bkash: string;
  reward: Reward;
  shopId: string;
  since: string; // ISO
}

/** paid, held, rejected: both modes. processing, retake, payout_failed: api mode only (the agent is
    still running, it asked for a new photo, or the payment failed and an admin must retry it). */
export type DropoffStatus = "paid" | "held" | "rejected" | "processing" | "retake" | "payout_failed";
export type CustodyState = "done" | "now" | "next";

export interface DropoffRec {
  id: string;
  at: string; // ISO
  shopId: string;
  shopName: string;
  collectorPhone: string;
  collectorName: string;
  kg: number;
  ocr: number;
  status: DropoffStatus;
  reason?: "duplicate" | "review" | "admin";
  dupOf?: string;
  tk: number;
  commission: number;
  reward: Reward;
  payRef: string;
  photoKey: string;
  photoVariant: "A" | "B";
  gps: string;
  seq: number;
  prev: string;
  hash: string;
  checks: [CheckState, string][];
  custody: [CustodyState, string, string][];
  /** api mode: short code shown to people (e.g. D-1043; the id is a UUID), the agent's reason
      codes, and what the agent found */
  code?: string;
  reasons?: ReasonCode[];
  evidence?: Evidence;
}

/** One detected item; box is [x1, y1, x2, y2] as fractions of the photo's width and height. */
export interface Detection {
  cls: string;
  conf: number;
  box: [number, number, number, number];
  brand: string | null;
}

export interface BrandShare {
  brand: string | null; // null: weight no brand could be given to
  category: string;
  items: number;
  sharePct: number;
  kg: number;
}

/** What the drop-off agent recorded (api mode), from GET /dropoffs/{id}. */
export interface Evidence {
  matUrl?: string;
  scaleUrl?: string;
  detections: Detection[];
  shares: BrandShare[];
  /** value and threshold as the check measured them (e.g. GPS_FAR: metres), when it has numbers */
  checks: { code: ReasonCode; result: "pass" | "warn" | "hold" | "block"; value?: number; threshold?: number }[];
  retakes: number;
  gpsDistanceM: number | null;
  payoutSimulated?: boolean;
}

export interface BrandAccount {
  id: string;
  company: string;
  contact: string;
  email: string;
  password: string;
  createdAt: string;
}

export interface ShareLink {
  token: string;
  brandId: string;
  createdAt: string;
  revoked: boolean;
}

export interface Session {
  role: Role;
  id: string; // shop id, brand id or admin id (a UUID in api mode)
  name: string;
  /** api mode only: the bearer token from /auth/otp/verify or /auth/login, and when it expires */
  token?: string;
  expiresAt?: number;
}
