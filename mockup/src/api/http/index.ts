import type { components } from "./schema";
import { isAgentStep } from "@/lib/agent";
import { CATEGORY_OF } from "@/lib/plastic";
import { randomPassword } from "@/lib/hash";
import type {
  AdminOverview, Answer, Audit, Bin, BrandProgress, Collector, Dropoff, DropoffStatus, DropoffSummary, LedgerCheck, PartnerShop, Passport,
  PickupRoute,  PheroApi, Photo, Session, ShareLink, Shop, SkuRow, TrendPoint,
} from "../port";
import { absolute, again, events, get, post, send, upload } from "./client";

/* The real Phero backend. */

type Schemas = components["schemas"];

const WAITS: DropoffStatus[] = ["retake_requested", "held", "blocked", "paid", "payout_failed", "rejected"];
const ORDER = { pending: 0, approved: 1, suspended: 2, rejected: 3 };

const session = ({ access_token, user }: Schemas["TokenResponse"]): Session => ({
  role: user.role,
  id: user.id,
  name: user.display_name,
  token: access_token,
});

const withPhotos = (d: Dropoff): Dropoff => ({ ...d, images: d.images.map((i) => ({ ...i, url: absolute(i.url) })) });

const link = (l: Schemas["ShareLinkResponse"]): ShareLink => ({
  id: l.id,
  createdAt: l.created_at,
  expiresAt: l.expires_at,
  revokedAt: l.revoked_at,
  token: l.token ?? undefined,
});

function attach(form: FormData, field: string, photo: Photo) {
  form.append(field, photo.blob, `${field}.jpg`);
}

export const httpApi: PheroApi = {
  mode: "api",

  async requestOtp(phone) {
    const r = await post<Schemas["OtpRequestResponse"]>("/auth/otp/request", { json: { phone }, open: true });
    return { code: r.simulated_code ?? null };
  },
  verifyOtp: async (phone, code) => session(await post("/auth/otp/verify", { json: { phone, code }, open: true })),
  login: async (_role, email, password) => session(await post("/auth/login", { json: { email, password }, open: true })),

  applyShop: (input) => post<Shop>("/shops", { json: input, open: true }),
  myShop: () => get<Shop>("/shops/me"),
  collectors: async () => (await get<Schemas["CollectorListResponse"]>("/collectors")).items,
  findCollector: async (phone) => (await get<Schemas["CollectorListResponse"]>("/collectors", { query: { phone } })).items[0] ?? null,
  registerCollector: (input) => post<Collector>("/collectors", { json: { ...input, consent_granted: true } }),
  passport: (id) => get<Passport>(`/collectors/${id}/passport`),
  async stampPassport(id) {
    const p = await get<Schemas["ShareablePickerPassportResponse"]>(`/collectors/${id}/passport/share`);
    return { ok: p.ledger_ok, seq: p.latest_seq, hash: p.latest_hash };
  },

  async submitDropoff(d, onProgress) {
    const form = new FormData();
    attach(form, "mat_photo", d.mat);
    attach(form, "scale_photo", d.scale);
    form.set("collector_phone", d.collectorPhone);
    form.set("typed_kg", d.kg);
    form.set("reward", d.reward);
    form.set("all_items_on_mat", String(d.allOnMat));
    form.set("idempotency_key", d.key);
    form.set("captured_at", new Date().toISOString());
    if (d.mat.takenAt) form.set("exif_taken_at", d.mat.takenAt);
    if (d.place) {
      form.set("gps_lat", String(d.place.lat));
      form.set("gps_lng", String(d.place.lng));
      form.set("gps_accuracy_m", String(d.place.accuracy));
    }
    // The key makes a second try safe: the server answers with the drop-off it already has (AT-07).
    return (await again(() => upload<Schemas["DropoffAcceptedResponse"]>("/dropoffs", form, onProgress))).id;
  },
  async retake(id, mat, onProgress) {
    const form = new FormData();
    attach(form, "mat_photo", mat);
    if (mat.takenAt) form.set("exif_taken_at", mat.takenAt);
    await upload(`/dropoffs/${id}/retake`, form, onProgress);
  },
  async follow(id, onStep, signal) {
    // The stream ends after half a minute. Open it again until the drop-off has a result.
    const told = new Set<number>();
    for (;;) {
      let number = 0;
      for await (const { event, data } of events(`/dropoffs/${id}/events`, signal)) {
        if (event === "step") {
          const s = data as { node: string; ok: boolean; ms: number };
          if (!told.has(number) && isAgentStep(s.node)) onStep({ step: s.node, ok: s.ok, ms: s.ms });
          told.add(number++);
        }
        if (event === "done") {
          const status = (data as { final_status: DropoffStatus }).final_status;
          if (WAITS.includes(status)) return status;
        }
      }
      await new Promise((r) => setTimeout(r, 1000));
      signal.throwIfAborted();
    }
  },
  async dropoffs({ since, limit = 100 } = {}) {
    const items: DropoffSummary[] = [];
    let cursor: string | undefined;
    do {
      const query = { from: since?.toISOString(), limit: Math.min(100, limit - items.length), cursor };
      const page = await get<{ items: DropoffSummary[]; next_cursor?: string | null }>("/dropoffs", { query });
      items.push(...page.items);
      cursor = page.next_cursor ?? undefined;
    } while (cursor && items.length < limit);
    return items;
  },
  dropoff: async (id) => withPhotos(await get<Dropoff>(`/dropoffs/${id}`)),

  overview: () => get<AdminOverview>("/admin/overview"),
  async shops() {
    // Without a status the server answers with the pending shops only.
    const statuses = Object.keys(ORDER) as Shop["status"][];
    const lists = await Promise.all(statuses.map((status) => get<{ items: Shop[] }>("/admin/shops", { query: { status, limit: 100 } })));
    return lists.flatMap((l) => l.items);
  },
  async decideShop(id, approve) {
    await send(`/admin/shops/${id}/decision`, { method: "POST", json: { decision: approve ? "approve" : "reject" } });
  },
  reviews: async () => (await get<{ items: Dropoff[] }>("/admin/reviews", { query: { limit: 100 } })).items.map(withPhotos),
  async review(id, approve, note) {
    await send(`/admin/reviews/${id}`, { method: "POST", json: { decision: approve ? "approve" : "reject", note } });
  },
  bins: async () => (await get<{ items: Bin[] }>("/admin/bins")).items,
  routes: async () => (await get<{ items: PickupRoute[] }>("/admin/routes")).items,
  async planRoute() {
    await post("/admin/routes/plan", { json: {} });
  },
  async collectStop(id, kg) {
    await post(`/admin/pickups/${id}/collect`, { json: { collected_kg: kg } });
  },
  async deliverStop(id, to) {
    await post(`/admin/pickups/${id}/deliver`, { json: { destination_id: to.destination_id, epr_category: CATEGORY_OF[to.pack_type] } });
  },
  async createBrand({ company, contact, email }) {
    const password = randomPassword();
    const made = await post<Schemas["CompanyResponse"]>("/admin/companies", { json: { name: company, kind: "brand_owner" } });
    const user = await post<Schemas["BrandUserResponse"]>("/admin/brand-users", {
      json: { company_id: made.id, email, display_name: contact, password },
    });
    return { company: made.name, contact: user.display_name, email: user.email, createdAt: user.created_at, password };
  },
  verifyLedger: () => get<LedgerCheck>("/ledger/verify"),

  progress: () => get<BrandProgress>("/brand/progress"),
  trend: async () => (await get<{ months: TrendPoint[] }>("/brand/trend")).months,
  partnerShops: async () => (await get<{ items: PartnerShop[] }>("/brand/shops")).items,
  skus: async () => (await get<{ items: SkuRow[] }>("/brand/skus")).items,
  async report(format) {
    const answer = await send(`/brand/report.${format}`);
    return new File([await answer.blob()], `phero-epr-report.${format}`);
  },
  ask: (question, lang) => post<Answer>("/brand/ask", { json: { question, lang } }),
  shareLinks: async () => (await get<{ items: Schemas["ShareLinkResponse"][] }>("/brand/share-links")).items.map(link),
  createShareLink: async () => link(await post("/brand/share-links", { json: { expires_in_days: 14 } })),
  async revokeShareLink(id) {
    await send(`/brand/share-links/${id}`, { method: "DELETE" });
  },

  audit: (token) => get<Audit>(`/audit/${encodeURIComponent(token)}`, { open: true }),
  auditDropoff: async (token, id) => withPhotos(await get<Dropoff>(`/audit/${encodeURIComponent(token)}/dropoffs/${id}`, { open: true })),
};
