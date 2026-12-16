/* HttpApi: the PheroApi port over the FastAPI backend (VITE_DATA_MODE=api). It maps the wire
   types in dto.ts to the records the screens already use (state/types.ts). Parts whose screens
   have not moved to the API yet throw NOT_IMPLEMENTED naming the task that brings them, and parts
   the backend does not offer yet name the backend task. */
import { isReasonCode, MAIN_STEPS } from "@/lib/agent";
import { normPhone, randomToken } from "@/lib/hash";
import type { BrandAccount, Collector, Session, ShopRec } from "@/state/types";
import { ApiError, type PheroApi } from "../port";
import { createHttpClient, type HttpClientOptions } from "./client";
import { STATUS, toDropoffDetail, toDropoffSummary } from "./dropoffs";
import type {
  BrandUserResponse,
  CollectorListResponse,
  CollectorResponse,
  CompanyResponse,
  DropoffAcceptedResponse,
  DropoffDetailResponse,
  DropoffListResponse,
  LedgerVerifyResponse,
  ReviewQueueResponse,
  DropoffStatusDto,
  OtpRequestResponse,
  ShopListResponse,
  ShopResponse,
  TokenResponse,
} from "./dto";

const SHOP_STATUSES = ["pending", "approved", "rejected", "suspended"] as const;

const notYet = (what: string, task: string) => () => Promise.reject(new ApiError("NOT_IMPLEMENTED", `${what} in API mode arrives with ${task}.`, 501));

export const toShop = (r: ShopResponse): ShopRec => ({
  id: r.id,
  code: r.code,
  name: r.name,
  owner: r.owner_name,
  phone: r.phone,
  thana: r.thana,
  address: r.address,
  status: r.status,
  appliedAt: r.applied_at,
  lat: r.lat,
  lng: r.lng,
  binFill: Math.round(Number(r.bin_fill_pct)),
  pickupBooked: false, // pickups come from /admin/pickups (BE-16)
});

export const toCollector = (r: CollectorResponse): Collector => ({
  phone: r.phone,
  name: r.name,
  bkash: r.payout_msisdn,
  reward: r.reward_pref,
  shopId: r.registered_shop_id,
  since: r.created_at,
});

export function createHttpApi(opts: HttpClientOptions): PheroApi {
  const http = createHttpClient(opts);
  const listeners = new Set<() => void>();
  const changed = () => listeners.forEach((l) => l());

  const session = (t: TokenResponse, id: string, name: string): Session => ({
    role: t.user.role,
    id,
    name,
    token: t.access_token,
    expiresAt: Date.now() + t.expires_in_s * 1000,
  });

  // GET /admin/shops answers one status at a time (pending when none is given), at most 100 each
  async function allShops(): Promise<ShopRec[]> {
    const pages = await Promise.all(SHOP_STATUSES.map((st) => http.get<ShopListResponse>(`/admin/shops?status=${st}&limit=100`)));
    return pages.flatMap((p) => p.items.map(toShop));
  }

  return {
    mode: "api",
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },

    auth: {
      async requestOtp(phone) {
        const r = await http.post<OtpRequestResponse>("/auth/otp/request", { json: { phone: normPhone(phone) } });
        return { challengeId: r.challenge_id, expiresInS: r.expires_in_s, simulatedCode: r.simulated_code ?? undefined };
      },
      async verifyOtp(phone, code) {
        const t = await http.post<TokenResponse>("/auth/otp/verify", { json: { phone: normPhone(phone), code: code.trim() } });
        // The session carries the shop (its id and name), as in local mode
        const shop = await http.get<ShopResponse>("/shops/me", { token: t.access_token });
        return session(t, shop.id, shop.name);
      },
      async login(email, password) {
        const t = await http.post<TokenResponse>("/auth/login", { json: { email: email.trim().toLowerCase(), password } });
        const id = t.user.role === "brand" ? (t.user.company_id ?? t.user.id) : t.user.id;
        return session(t, id, t.user.display_name);
      },
    },

    shops: {
      async register(input) {
        const r = await http.post<ShopResponse>("/shops", {
          json: { name: input.name, owner_name: input.owner, phone: normPhone(input.phone), thana: input.thana, address: input.address, lat: input.lat, lng: input.lng },
        });
        changed();
        return toShop(r);
      },
      async get(id) {
        // A shopkeeper may read only their own shop; an admin reads the list
        try {
          const mine = toShop(await http.get<ShopResponse>("/shops/me"));
          if (mine.id === id) return mine;
        } catch (e) {
          if (!(e instanceof ApiError) || (e.status !== 403 && e.status !== 401)) throw e;
        }
        return (await allShops()).find((s) => s.id === id);
      },
      // No public lookup by phone: the backend answers sign-in and sign-up attempts itself
      findByPhone: async () => undefined,
      async list() {
        return allShops();
      },
      async decide(id, decision) {
        await http.post(`/admin/shops/${id}/decision`, { json: { decision, note: "" } });
        changed();
      },
    },

    collectors: {
      async list() {
        const r = await http.get<CollectorListResponse>("/collectors");
        return r.items.map(toCollector);
      },
      async findByPhone(phone) {
        const r = await http.get<CollectorListResponse>("/collectors", { query: { phone: normPhone(phone) } });
        const c = r.items.find((x) => normPhone(x.phone) === normPhone(phone));
        return c && toCollector(c);
      },
      async register(input) {
        const r = await http.post<CollectorResponse>("/collectors", {
          json: { phone: normPhone(input.phone), name: input.name, payout_msisdn: normPhone(input.bkash || input.phone), reward_pref: input.reward, consent_granted: true },
        });
        changed();
        return toCollector(r);
      },
    },

    dropoffs: {
      async list() {
        // Shopkeepers get their own shop's drop-offs, admins all of them (newest first)
        const r = await http.get<DropoffListResponse>("/dropoffs", { query: { limit: 100 } });
        return r.items.map(toDropoffSummary);
      },
      async get(id) {
        try {
          return toDropoffDetail(await http.get<DropoffDetailResponse>(`/dropoffs/${id}`));
        } catch (e) {
          if (e instanceof ApiError && e.status === 404) return undefined;
          throw e;
        }
      },
      async submit(c, options) {
        if (!c.mat.file || !c.scale.file) throw new ApiError("VALIDATION_ERROR", "Take both photos with the camera.", 422);
        const form = new FormData();
        form.append("mat_photo", c.mat.file, "mat.jpg");
        form.append("scale_photo", c.scale.file, "scale.jpg");
        form.append("collector_phone", normPhone(c.collectorPhone));
        form.append("typed_kg", c.kg.toFixed(2));
        form.append("reward", c.reward);
        form.append("idempotency_key", c.idempotencyKey);
        form.append("all_items_on_mat", String(c.allItemsOnMat));
        form.append("captured_at", c.capturedAt);
        if (c.mat.exifTakenAt) form.append("exif_taken_at", c.mat.exifTakenAt);
        if (c.gps) {
          form.append("gps_lat", String(c.gps.lat));
          form.append("gps_lng", String(c.gps.lng));
          if (c.gps.accuracyM !== undefined) form.append("gps_accuracy_m", String(Math.round(c.gps.accuracyM)));
        }
        const r = await http.upload<DropoffAcceptedResponse>("/dropoffs", form, options?.onProgress);
        changed();
        return { id: r.id };
      },
      async retake(id, mat, options) {
        const form = new FormData();
        form.append("mat_photo", mat.file, "mat.jpg");
        if (mat.exifTakenAt) form.append("exif_taken_at", mat.exifTakenAt);
        const r = await http.upload<DropoffAcceptedResponse>(`/dropoffs/${id}/retake`, form, options?.onProgress);
        changed();
        return { id: r.id };
      },
      watch(id, onEvent) {
        // GET /dropoffs/{id}/events (SSE: step, decision, payout, done). If the stream fails or ends
        // while the drop-off is still being checked, poll GET /dropoffs/{id} every 1.5 s.
        const ctrl = new AbortController();
        let finished = false;
        const decision = (status: DropoffStatusDto, reasons: string[]) =>
          onEvent({ type: "decision", status: STATUS[status], reasons: reasons.filter(isReasonCode) });
        const end = (status: DropoffStatusDto) => {
          if (finished) return;
          finished = true;
          onEvent({ type: "done", status: STATUS[status] });
          changed();
        };
        const handle = (event: string, data: Record<string, unknown>) => {
          if (event === "step") onEvent({ type: "step", node: String(data.node), ok: Boolean(data.ok), summary: data.summary ? String(data.summary) : undefined });
          else if (event === "decision") decision(data.status as DropoffStatusDto, (data.reasons as string[]) ?? []);
          else if (event === "payout") onEvent({ type: "payout", amountBdt: Number(data.amount_bdt ?? 0) });
          // done with final_status "processing" means the server stopped streaming early: poll instead
          else if (event === "done" && data.final_status !== "processing") end(data.final_status as DropoffStatusDto);
        };
        onEvent({ type: "plan", nodes: [...MAIN_STEPS] });
        void (async () => {
          try {
            const res = await http.open(`/dropoffs/${id}/events`, ctrl.signal);
            const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
            let buf = "";
            while (!finished) {
              const { value, done } = await reader.read();
              if (done) break;
              buf += value.replace(/\r\n/g, "\n");
              let cut: number;
              while ((cut = buf.indexOf("\n\n")) >= 0) {
                const block = buf.slice(0, cut);
                buf = buf.slice(cut + 2);
                const event = block.match(/^event: ?(.*)$/m)?.[1] ?? "message";
                const data = block.match(/^data: ?(.*)$/m)?.[1];
                if (data) handle(event.trim(), JSON.parse(data));
              }
            }
          } catch {
            if (ctrl.signal.aborted) return;
          }
          while (!finished && !ctrl.signal.aborted) {
            try {
              const d = await http.get<DropoffDetailResponse>(`/dropoffs/${id}`, { signal: ctrl.signal });
              if (d.status !== "received" && d.status !== "processing" && d.status !== "approved") {
                decision(d.status, d.decision.reasons);
                return end(d.status);
              }
            } catch {
              if (ctrl.signal.aborted) return;
            }
            await new Promise((r) => setTimeout(r, 1500));
          }
        })();
        return () => ctrl.abort();
      },
    },

    reviews: {
      async queue() {
        const r = await http.get<ReviewQueueResponse>("/admin/reviews?limit=100");
        return r.items.map(toDropoffDetail);
      },
      async decide(id, decision, note) {
        await http.post(`/admin/reviews/${id}`, { json: { decision, note: note.trim() } });
        changed();
      },
    },

    ledger: {
      async verify() {
        const r = await http.get<LedgerVerifyResponse>("/ledger/verify");
        return { ok: r.ok, checked: r.checked, brokenAt: r.first_broken_seq ?? undefined, latestSeq: r.latest_seq ?? undefined, latestHash: r.latest_hash ?? undefined };
      },
    },

    brands: {
      // The backend has no endpoint that lists brand accounts yet
      list: async () => [],
      async create(input): Promise<BrandAccount> {
        const company = await http.post<CompanyResponse>("/admin/companies", { json: { name: input.company.trim(), kind: "pro" } });
        const password = randomToken(12); // shown once to the admin, as in Round 1
        const user = await http.post<BrandUserResponse>("/admin/brand-users", {
          json: { company_id: company.id, email: input.email.trim().toLowerCase(), display_name: input.contact.trim(), password },
        });
        changed();
        return { id: company.id, company: company.name, contact: user.display_name, email: user.email, password, createdAt: user.created_at };
      },
    },

    shareLinks: {
      list: notYet("Audit links", "FE-06"),
      get: notYet("Audit links", "FE-06"),
      create: notYet("Audit links", "FE-06"),
      revoke: notYet("Audit links", "FE-06"),
    },

    pickups: {
      book: notYet("Pickups", "FE-08 (needs BE-16)"),
      complete: notYet("Pickups", "FE-08 (needs BE-16)"),
    },

    resetDemoData: () => Promise.reject(new ApiError("FORBIDDEN", "Resetting data works only in local mode.", 403)),
  };
}
