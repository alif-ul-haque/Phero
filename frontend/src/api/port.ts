/* PheroApi: the one door the screens use for data (CLAUDE.md rule 11, build plan §8.1, D-010).
   Two adapters implement it, picked once at startup by VITE_DATA_MODE:
     local  LocalApi (src/api/local): the Round-1 store in this browser's localStorage. No server,
            works offline; it is the Demo Day fallback if the API fails.
     api    HttpApi (src/api/http, from FE-02): the FastAPI backend.
   Every method returns a Promise so both adapters fit the same shape, even though the local one
   answers at once. Errors are thrown as ApiError with the backend's RFC 9457 `code`. */
import type { ReasonCode } from "@/lib/agent";
import type { BrandAccount, Collector, DropoffRec, DropoffStatus, Reward, Session, ShareLink, ShopRec } from "@/state/types";

export type DataMode = "local" | "api";

/** What a shopkeeper types to open a shop (FR-SHOP-01). */
export type NewShop = Pick<ShopRec, "name" | "owner" | "phone" | "thana" | "address" | "lat" | "lng">;

/** A waste picker or household, registered by the shop (they never sign in). */
export type NewCollector = Omit<Collector, "since">;

/** A photo from the camera (compressed file) or one of the two built-in Round-1 sample photos
    (local mode only). `key` identifies the image: the SHA-256 of the original file, or the sample's name. */
export interface CapturedPhoto {
  file?: Blob;
  key: string;
  variant: "A" | "B";
  sample: boolean;
  /** Read from the original file's EXIF before compressing */
  exifTakenAt?: string;
}

/** Everything the shop records for one drop-off (FR-DROP-01…05). */
export interface DropoffCapture {
  /** Used by the local adapter; the server takes the shop from the token */
  shopId: string;
  /** A registered collector's phone number */
  collectorPhone: string;
  kg: number;
  reward: Reward;
  mat: CapturedPhoto;
  scale: CapturedPhoto;
  /** Made when the form opens and reused on a resubmit, so a retry never records twice */
  idempotencyKey: string;
  capturedAt: string;
  gps?: { lat: number; lng: number; accuracyM?: number };
  allItemsOnMat: boolean;
}

export interface SubmitOptions {
  /** Upload progress from 0 to 1 */
  onProgress?: (fraction: number) => void;
}

/** Live progress of one drop-off (FR-DROP-06). `plan` comes first: the steps to list before they
    run. In api mode the steps are the agent's graph nodes (lib/agent.ts); in local mode they are the
    Round-1 steps (proc.* labels). */
export type ProgressEvent =
  | { type: "plan"; nodes: string[] }
  | { type: "step"; node: string; ok: boolean; summary?: string }
  | { type: "decision"; status: DropoffStatus; reasons: ReasonCode[] }
  | { type: "payout"; amountBdt: number }
  | { type: "done"; status: DropoffStatus };

/** The result of walking the hash chain (GET /ledger/verify, FR-LED-03). */
export interface LedgerCheck {
  ok: boolean;
  /** entries recomputed */
  checked: number;
  /** first seq whose stored hash does not match, when broken */
  brokenAt?: number;
  latestSeq?: number;
  latestHash?: string;
}

/** A recorded drop-off before the ledger gives it an id, a sequence number and a hash (local store). */
export type NewDropoff = Omit<DropoffRec, "id" | "seq" | "prev" | "hash" | "custody">;

export type NewBrandAccount = Pick<BrandAccount, "company" | "contact" | "email">;

/** The answer to "send me a code". `simulatedCode` is set when no real SMS is sent (FR-AUTH-05):
    the screen then shows the code in an on-screen SMS, as the backend does with SMS_PROVIDER=console. */
export interface OtpChallenge {
  challengeId: string;
  expiresInS: number;
  simulatedCode?: string;
}

/** Error codes the backend sends in problem+json (backend/src/phero/domain/errors.py and use cases),
    plus SHOP_NOT_FOUND and SHOP_REJECTED for the local shop check. */
export type ApiErrorCode =
  | "VALIDATION_ERROR"
  | "UNAUTHORIZED"
  | "FORBIDDEN"
  | "NOT_FOUND"
  | "CONFLICT"
  | "PAYLOAD_TOO_LARGE"
  | "SERVICE_NOT_READY"
  | "INVALID_PHONE"
  | "INVALID_CREDENTIALS"
  | "OTP_INVALID"
  | "OTP_CONSUMED"
  | "OTP_EXPIRED"
  | "OTP_MAX_ATTEMPTS"
  | "SHOP_NOT_APPROVED"
  | "SHOP_NOT_FOUND"
  | "SHOP_REJECTED"
  | "NETWORK_ERROR"
  | "NOT_IMPLEMENTED";

export class ApiError extends Error {
  constructor(
    readonly code: ApiErrorCode | (string & {}),
    message?: string,
    readonly status = 0,
  ) {
    super(message ?? code);
    this.name = "ApiError";
  }
}

export interface PheroApi {
  readonly mode: DataMode;

  /** Calls `listener` after any change to the data (also from another tab in local mode),
      so screens can read again. Returns the function that stops listening. */
  subscribe(listener: () => void): () => void;

  auth: {
    /** Shopkeeper sign-in, step 1 (FR-AUTH-01). */
    requestOtp(phone: string): Promise<OtpChallenge>;
    /** Shopkeeper sign-in, step 2. */
    verifyOtp(phone: string, code: string, challenge: OtpChallenge): Promise<Session>;
    /** Brand and admin sign-in with email and password (FR-AUTH-02). */
    login(email: string, password: string): Promise<Session>;
  };

  shops: {
    /** Apply to become a collection point; the shop starts as pending (FR-SHOP-01). */
    register(input: NewShop): Promise<ShopRec>;
    get(id: string): Promise<ShopRec | undefined>;
    findByPhone(phone: string): Promise<ShopRec | undefined>;
    /** Admin: every shop. */
    list(): Promise<ShopRec[]>;
    /** Admin: approve or reject a pending shop (FR-SHOP-02). */
    decide(id: string, decision: "approve" | "reject"): Promise<void>;
  };

  collectors: {
    list(): Promise<Collector[]>;
    findByPhone(phone: string): Promise<Collector | undefined>;
    /** Add a collector, or update the one with the same phone number. */
    register(input: NewCollector): Promise<Collector>;
  };

  dropoffs: {
    /** Newest first. */
    list(): Promise<DropoffRec[]>;
    get(id: string): Promise<DropoffRec | undefined>;
    /** Record a drop-off. Local mode decides at once with the Round-1 rules and appends it to the
        hash-chained ledger; api mode uploads it and the server's agent decides (follow it on the
        processing screen). Returns the new drop-off's id. */
    submit(input: DropoffCapture, options?: SubmitOptions): Promise<{ id: string }>;
    /** Send a new mat photo when the agent asked for one (status "retake", FR-DROP-07); checking
        resumes, so follow it again with watch(). */
    retake(id: string, mat: { file: Blob; exifTakenAt?: string }, options?: SubmitOptions): Promise<{ id: string }>;
    /** Follow a drop-off while it is checked. Returns the function that stops following. */
    watch(id: string, onEvent: (e: ProgressEvent) => void): () => void;
  };

  reviews: {
    /** Admin: held drop-offs waiting for a person (FR-DEC-03). */
    queue(): Promise<DropoffRec[]>;
    /** Approve or reject with a note for the audit trail (the server requires one). Approving pays
        the collector; the agent resumes from where it stopped. */
    decide(id: string, decision: "approve" | "reject", note: string): Promise<void>;
  };

  ledger: {
    /** Recompute every hash from seq 1. */
    verify(): Promise<LedgerCheck>;
  };

  brands: {
    /** Admin: brand and PRO accounts. */
    list(): Promise<BrandAccount[]>;
    create(input: NewBrandAccount): Promise<BrandAccount>;
  };

  shareLinks: {
    list(brandId: string): Promise<ShareLink[]>;
    get(token: string): Promise<ShareLink | undefined>;
    create(brandId: string): Promise<ShareLink>;
    revoke(token: string): Promise<void>;
  };

  pickups: {
    book(shopId: string): Promise<void>;
    complete(shopId: string): Promise<void>;
  };

  /** Put the pilot data back (local mode only; the API refuses). */
  resetDemoData(): Promise<void>;
}
