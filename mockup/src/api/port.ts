/* What the pages may ask for (buildplan §8.1). Two adapters answer:
     api/http   the Phero backend (FastAPI, the AI agents, PostgreSQL)
     api/local  this browser only, for a demo without a server
   Both speak the types of the backend, which are generated: npm run gen:api */
import type { components } from "./http/schema";
import type { AgentStep } from "@/lib/agent";

type Schemas = components["schemas"];

export type Shop = Schemas["ShopResponse"];
export type ShopInput = Schemas["ShopCreateRequest"];
export type Collector = Schemas["CollectorResponse"];
export type CollectorInput = Omit<Schemas["CollectorCreateRequest"], "consent_granted">;
export type Passport = Schemas["PickerPassportResponse"];
export type Reward = Schemas["RewardType"];
export type DropoffSummary = Schemas["DropoffSummary"];
export type Dropoff = Schemas["DropoffDetailResponse"];
export type DropoffStatus = Schemas["DropoffStatus"];
export type Detection = Schemas["DetectionItem"];
export type DetectorClass = Schemas["DetectorClass"];
export type Check = Schemas["IntegrityCheckItem"];
export type AdminOverview = Schemas["AdminOverviewResponse"];
export type Bin = Schemas["BinForecastItem"];
export type PackType = Schemas["PackType"];
export type PickupRoute = Schemas["PickupRouteResponse"];
export type PickupStop = Schemas["PickupStopItem"];
export type StreamDestination = Schemas["StreamDestinationItem"];
export type LedgerCheck = Schemas["LedgerVerifyResponse"];
export type BrandProgress = Schemas["BrandProgressResponse"];
export type EprCategory = Schemas["EprCategory"];
export type TrendPoint = Schemas["MonthlyTrendPoint"];
export type PartnerShop = Schemas["PartnerShopPoint"];
export type SkuRow = Schemas["SkuBreakdownItem"];
export type Answer = Schemas["AskResponse"];
export type Audit = Schemas["AuditOverviewResponse"];

export type Role = Schemas["UserRole"];

export interface Session {
  role: Role;
  id: string;
  name: string;
  token?: string;
}

/** A photo to send. `demo` is the file name when it is one of our drawn demo pictures. */
export interface Photo {
  blob: Blob;
  src: string;
  demo?: string;
  takenAt?: string; // when the camera took it, from the photo itself
}

export interface Place {
  lat: number;
  lng: number;
  accuracy: number;
}

export interface NewDropoff {
  key: string; // the same key sent twice gives one drop-off
  collectorPhone: string;
  kg: string;
  reward: Reward;
  allOnMat: boolean;
  mat: Photo;
  scale: Photo;
  place: Place | null;
}

export interface StepDone {
  step: AgentStep;
  ok: boolean;
  ms: number;
}

export interface BrandAccount {
  company: string;
  contact: string;
  email: string;
  createdAt: string;
  password?: string; // only right after the account was made
}

export interface ShareLink {
  id: string;
  createdAt: string;
  expiresAt: string;
  revokedAt?: string | null;
  token?: string; // only right after the link was made
}

export interface PheroApi {
  readonly mode: "api" | "local";

  /** `code` is only there while SMS are simulated. */
  requestOtp(phone: string): Promise<{ code: string | null }>;
  verifyOtp(phone: string, code: string): Promise<Session>;
  login(role: "brand" | "admin", email: string, password: string): Promise<Session>;

  applyShop(input: ShopInput): Promise<Shop>;
  myShop(): Promise<Shop>;
  collectors(): Promise<Collector[]>;
  findCollector(phone: string): Promise<Collector | null>;
  registerCollector(input: CollectorInput): Promise<Collector>;
  passport(collectorId: string): Promise<Passport>;
  /** The ledger entry up to which the passport was checked. */
  stampPassport(collectorId: string): Promise<{ ok: boolean; seq: number; hash: string }>;

  /** `onProgress` tells how much of the photos is sent, from 0 to 1. */
  submitDropoff(input: NewDropoff, onProgress?: (part: number) => void): Promise<string>;
  retake(id: string, mat: Photo, onProgress?: (part: number) => void): Promise<void>;
  /** Calls `onStep` for every step of the agent, and returns when it stops or waits for a person. */
  follow(id: string, onStep: (step: StepDone) => void, signal: AbortSignal): Promise<DropoffStatus>;
  dropoffs(filter?: { since?: Date; limit?: number }): Promise<DropoffSummary[]>;
  dropoff(id: string): Promise<Dropoff>;

  overview(): Promise<AdminOverview>;
  shops(): Promise<Shop[]>;
  decideShop(id: string, approve: boolean): Promise<void>;
  reviews(): Promise<Dropoff[]>;
  review(id: string, approve: boolean, note: string): Promise<void>;
  bins(): Promise<Bin[]>;
  /** The van routes, newest first. */
  routes(): Promise<PickupRoute[]>;
  /** Plans a route past all bins that are due. */
  planRoute(): Promise<void>;
  collectStop(id: string, kg: string): Promise<void>;
  deliverStop(id: string, to: StreamDestination): Promise<void>;
  createBrand(input: { company: string; contact: string; email: string }): Promise<BrandAccount>;
  verifyLedger(): Promise<LedgerCheck>;

  progress(): Promise<BrandProgress>;
  trend(): Promise<TrendPoint[]>;
  partnerShops(): Promise<PartnerShop[]>;
  skus(): Promise<SkuRow[]>;
  report(format: "pdf" | "csv"): Promise<File>;
  ask(question: string, lang: "bn" | "en"): Promise<Answer>;
  shareLinks(): Promise<ShareLink[]>;
  createShareLink(): Promise<ShareLink>;
  revokeShareLink(id: string): Promise<void>;

  audit(token: string): Promise<Audit>;
  auditDropoff(token: string, id: string): Promise<Dropoff>;

  /** Only in this browser: start again from the sample data. */
  local?: { reset(): void };
}

/** Something the server refused, with its stable `code` (RFC 9457). */
export class ApiError extends Error {
  constructor(
    readonly code: string,
    readonly status: number,
    detail: string,
  ) {
    super(detail);
  }
}
