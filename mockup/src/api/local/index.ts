import { DATA } from "@/data/sample";
import { ADMIN } from "@/data/accounts";
import { BRANCH_STEPS, MAIN_STEPS, type AgentStep } from "@/lib/agent";
import { demoUrl } from "@/lib/demo";
import { hashFile, normPhone, otpCode, randomPassword, randomToken } from "@/lib/hash";
import { thumbnail } from "@/lib/photo";
import { CATEGORY_OF } from "@/lib/plastic";
import {
  ApiError, type Check, type Collector, type Dropoff, type DropoffStatus, type DropoffSummary, type EprCategory, type PheroApi, type Photo, type Reward,
  type PickupStop, type Session, type Shop,
} from "../port";
import { readSession } from "../session";
import { DEPOT, nearestFirst, streams } from "./routes";
import { BIN_KG, chain, change, filled, makeCollector, makeShop, mask, newId, now, reset, SEEN, type StoredDropoff } from "./store";

/* Phero without a server: everything stays in this browser, and no AI model runs here.
   For our demo pictures the app shows what the real models saw (data/demo-seen.json). */

const R = DATA.rates;
const C = DATA.company;
const DAY = 86_400_000;
const refuse = (code: string, status = 400) => new ApiError(code, status, code);
const today = (iso: string) => new Date(iso).toDateString() === new Date().toDateString();
const iso = (minutesAgo = 0) => new Date(Date.now() - minutesAgo * 60_000).toISOString();
const sum = (list: string[]) => list.reduce((s, v) => s + Number(v), 0);

const me = () => readSession() ?? raise(refuse("UNAUTHORIZED", 401));
const raise = (e: Error): never => {
  throw e;
};

function changeStop(id: string, patch: Partial<PickupStop>): PickupStop {
  const stop = now().routes.flatMap((r) => r.pickups).find((p) => p.id === id) ?? raise(refuse("NOT_FOUND", 404));
  change((s) => ({
    routes: s.routes.map((r) => {
      if (r.id !== stop.route_id) return r;
      const pickups = r.pickups.map((p) => (p.id === id ? { ...p, ...patch } : p));
      return { ...r, pickups, status: pickups.every((p) => p.delivered_at) ? "completed" : "in_progress" };
    }),
  }));
  return stop;
}
const myShop = () => now().shops.find((s) => s.id === me().id) ?? raise(refuse("NOT_FOUND", 404));

/* ---- the checks of a drop-off ---- */

interface Facts {
  shop: Shop;
  collector: Collector;
  kg: number;
  reward: Reward;
  all: boolean;
  mat: Photo;
  scale: Photo;
  key: string;
  at: string;
  earlier: StoredDropoff[];
}

const PILE = (name: string) => name.replace("-again", "").replace("-blurred", "");

async function decide(f: Facts): Promise<{ status: DropoffStatus; checks: Check[]; reasons: Check["code"][] }> {
  const checks: Check[] = [];
  const add = (code: Check["code"], result: Check["result"], value?: string, threshold?: string) => checks.push({ code, result, value, threshold });
  const seen = f.mat.demo ? SEEN[f.mat.demo] : undefined;
  if (seen?.status === "retake_requested") return { status: "retake_requested", checks, reasons: ["QUALITY_BLUR"] };

  const read = f.scale.demo ? (SEEN[f.scale.demo.replace("scale", "mat")]?.scale ?? null) : null;
  if (read === null) add("SCALE_UNREADABLE", "warn");
  else add("SCALE_MISMATCH", Math.abs(f.kg - Number(read)) / Number(read) > 0.05 ? "hold" : "pass", read, `${f.kg.toFixed(3)} ±5%`);

  const used = f.earlier.filter((d) => d.status !== "retake_requested");
  add("DUP_EXACT", used.some((d) => d.photoKey === f.key) ? "block" : "pass");
  const near = f.mat.demo && used.some((d) => d.photoKey !== f.key && PILE(d.photoKey) === PILE(f.key));
  add("DUP_NEAR", near ? "block" : "pass", near ? "0" : undefined, "6");
  add("GPS_FAR", "pass", "0", "100");

  const kgToday = f.earlier.filter((d) => d.collector.id === f.collector.id && ["paid", "held"].includes(d.status) && today(d.received_at));
  const total = sum(kgToday.map((d) => d.typed_kg)) + f.kg;
  add("OVER_DAILY_CAP", total > R.dailyCapKg ? "hold" : "pass", total.toFixed(3), R.dailyCapKg.toFixed(3));

  const codes = (result: Check["result"]) => checks.filter((c) => c.result === result).map((c) => c.code);
  if (codes("block").length) return { status: "blocked", checks, reasons: codes("block") };
  if (codes("hold").length) return { status: "held", checks, reasons: codes("hold") };
  return { status: "paid", checks, reasons: [] };
}

function shares(kg: number, mat: Photo): Dropoff["shares"] {
  const seen = mat.demo ? (SEEN[mat.demo].shares.length ? SEEN[mat.demo] : SEEN[PILE(mat.demo)]) : undefined;
  if (!seen) return [{ brand: null, epr_category: "other", items: 0, share_pct: "100.00", kg: kg.toFixed(4) }];
  return seen.shares.map((s) => ({ ...s, kg: ((kg * Number(s.share_pct)) / 100).toFixed(4) }));
}

const pay = (kg: number): Pick<Dropoff, "payout" | "commission_bdt"> => ({
  payout: { provider: "simulated", amount_bdt: Math.round(kg * R.pickerPerKg).toFixed(2), ref: `SIM-${randomToken(6).toUpperCase()}`, status: "sent", simulated: true },
  commission_bdt: (kg * R.shopPerKg).toFixed(2),
});

const picture = async (photo: Photo) => (photo.demo ? demoUrl(photo.demo) : thumbnail(photo.blob));

async function record(f: Facts, old?: StoredDropoff): Promise<StoredDropoff> {
  const { status, checks, reasons } = await decide(f);
  const open = status === "retake_requested";
  const entry: StoredDropoff = {
    id: old?.id ?? newId(),
    code: old?.code ?? `D-${1000 + now().dropoffs.length + f.earlier.filter((d) => !now().dropoffs.includes(d)).length + 1}`,
    status,
    typed_kg: f.kg.toFixed(3),
    reward: f.reward,
    all_items_on_mat: f.all,
    retakes: old ? old.retakes + 1 : 0,
    gps_lat: f.shop.lat,
    gps_lng: f.shop.lng,
    gps_distance_m: 0,
    shop: { id: f.shop.id, code: f.shop.code, name: f.shop.name },
    collector: { id: f.collector.id, code: f.collector.code, name: f.collector.name, msisdn_masked: mask(f.collector.phone) },
    images: [
      ...(old?.images ?? []),
      { kind: "mat", attempt: old ? old.retakes + 1 : 0, url: await picture(f.mat), sha256: await hashFile(f.mat.blob) },
      ...(old ? [] : [{ kind: "scale" as const, attempt: 0, url: await picture(f.scale), sha256: await hashFile(f.scale.blob) }]),
    ],
    detections: f.mat.demo ? SEEN[f.mat.demo].detections : [],
    shares: open || status === "blocked" ? [] : shares(f.kg, f.mat),
    checks,
    decision: { status, reasons, decided_at: open || status === "held" ? null : f.at },
    payout: null,
    commission_bdt: null,
    ledger: [],
    model_versions: {},
    received_at: old?.received_at ?? f.at,
    photoKey: f.key,
    ...(status === "paid" && pay(f.kg)),
  };
  if (!open) {
    const last = [...f.earlier].sort((a, b) => (b.ledger[0]?.seq ?? 0) - (a.ledger[0]?.seq ?? 0))[0];
    entry.ledger = await chain(entry, last, status === "paid" ? "DROPOFF_ACCEPTED" : status === "held" ? "DROPOFF_HELD" : "DROPOFF_BLOCKED");
  }
  return entry;
}

const toBin = (shopId: string, kg: number) =>
  change((s) => ({ shops: s.shops.map((x) => (x.id === shopId ? filled(x, Number(x.bin_current_kg) + kg) : x)) }));

/** Four earlier drop-offs of today, so that the pages are not empty. */
async function seed() {
  if (now().dropoffs.length) return;
  const rows = [
    [8, "S-014", "P-0218", 95],
    [7, "S-015", "P-0220", 68],
    [9, "S-012", "P-0221", 46],
    [6, "S-014", "P-0219", 20],
  ] as const;
  const done: StoredDropoff[] = [];
  for (const [pile, shop, who, minutes] of rows) {
    const empty = new Blob();
    const kg = pile === 9 ? 5.2 : Number(SEEN[`mat-${pile}.jpg`].scale);
    const collector = now().collectors.find((c) => c.id === who)!;
    done.unshift(
      await record({
        shop: now().shops.find((s) => s.id === shop)!, collector, kg, reward: collector.reward_pref, all: false,
        mat: { blob: empty, src: "", demo: `mat-${pile}.jpg` }, scale: { blob: empty, src: "", demo: `scale-${pile}.jpg` },
        key: `seed-${pile}`, at: iso(minutes), earlier: done,
      }),
    );
  }
  change(() => ({ dropoffs: done }));
}
let ready = seed();
const rows = async () => {
  await ready;
  return now().dropoffs;
};
const one = async (id: string) => (await rows()).find((d) => d.id === id) ?? raise(refuse("NOT_FOUND", 404));
const photoKey = async (p: Photo) => p.demo ?? hashFile(p.blob);

const short = (d: StoredDropoff): DropoffSummary => ({
  id: d.id, code: d.code, status: d.status, typed_kg: d.typed_kg, reward: d.reward, payout_bdt: d.payout?.amount_bdt ?? null,
  commission_bdt: d.commission_bdt, reasons: d.decision.reasons, shop: d.shop, collector: d.collector, received_at: d.received_at,
  decided_at: d.decision.decided_at,
});

/** The steps the agent would take to this result. */
function path(status: DropoffStatus): AgentStep[] {
  if (status === "retake_requested") return ["quality_gate", "mark_retake"];
  if (status === "held") return [...MAIN_STEPS.slice(0, 6), "mark_held"];
  if (status === "blocked") return [...MAIN_STEPS.slice(0, 6), BRANCH_STEPS[4], "notify"];
  return [...MAIN_STEPS];
}

/* ---- brand pages: the sample company ---- */

const ALL: EprCategory[] = ["flexible", "rigid", "eps", "single_use", "other"];
const CATEGORY: Record<(typeof C.categories)[number]["key"], EprCategory> = { Flexible: "flexible", Rigid: "rigid", "Single-use": "single_use" };
const kilos = (tonnes: number) => (tonnes * 1000).toFixed(3);
const months = { Sep: "2026-09", Oct: "2026-10", Nov: "2026-11", "Dec*": "2026-12" };

const progress = (company: string, sample: boolean) => ({
  company_id: company,
  company_name: company,
  epr_year: 1,
  categories: sample
    ? ALL.map((category) => {
        // The sample company sells no foam and nothing in "other". The server tells those two with zeros as well.
        const { placedT, collectedT } = C.categories.find((c) => CATEGORY[c.key] === category) ?? { placedT: 0, collectedT: 0 };
        const target = (placedT * C.targetPct) / 100;
        return {
          category,
          placed_on_market_kg: kilos(placedT),
          collect_target_pct: C.targetPct.toFixed(2),
          recycle_target_pct: (C.targetPct / 2).toFixed(2),
          target_kg: kilos(target),
          collected_kg: kilos(collectedT),
          progress_pct: (target ? (collectedT / target) * 100 : 0).toFixed(2),
        };
      })
    : [],
  unattributed_kg: "0.000",
  thanas: sample ? C.thanas.map((t) => ({ thana: t.name, collected_kg: kilos(t.t), dropoffs_count: t.shops * 128 + 2 })) : [],
  updated_at: iso(),
});

const brand = () => now().brands.find((b) => b.email === me().id) ?? raise(refuse("UNAUTHORIZED", 401));
const sample = () => brand().company === C.name;

const codes = new Map<string, string>();
const signIn = (s: Session) => s;

export const localApi: PheroApi = {
  mode: "local",

  async requestOtp(phone) {
    const shop = now().shops.find((s) => s.phone === normPhone(phone)) ?? raise(refuse("INVALID_CREDENTIALS", 401));
    const code = otpCode();
    codes.set(shop.phone, code);
    return { code };
  },
  async verifyOtp(phone, code) {
    const shop = now().shops.find((s) => s.phone === normPhone(phone));
    if (!shop || codes.get(shop.phone) !== code) throw refuse("OTP_INVALID", 401);
    codes.delete(shop.phone);
    return signIn({ role: "shopkeeper", id: shop.id, name: shop.owner_name });
  },
  async login(role, email, password) {
    const mail = email.toLowerCase();
    if (role === "admin" && mail === ADMIN.email && password === ADMIN.password) return signIn({ role, id: "admin", name: ADMIN.name });
    const account = role === "brand" && now().brands.find((b) => b.email === mail && b.password === password);
    return account ? signIn({ role: "brand", id: account.email, name: account.contact }) : raise(refuse("INVALID_CREDENTIALS", 401));
  },

  async applyShop(input) {
    const phone = normPhone(input.phone);
    if (now().shops.some((s) => s.phone === phone)) throw refuse("USER_EXISTS", 409);
    const number = Math.max(...now().shops.map((s) => Number(s.code.slice(2)))) + 1;
    const shop = makeShop(`S-${String(number).padStart(3, "0")}`, { ...input, phone }, "pending", 0);
    change((s) => ({ shops: [...s.shops, shop] }));
    return shop;
  },
  myShop: async () => myShop(),
  async collectors() {
    const visited = new Set((await rows()).filter((d) => d.shop.id === me().id).map((d) => d.collector.id));
    return now().collectors.filter((c) => c.registered_shop_id === me().id || visited.has(c.id));
  },
  findCollector: async (phone) => now().collectors.find((c) => c.phone === normPhone(phone)) ?? null,
  async registerCollector(input) {
    const phone = normPhone(input.phone);
    if (now().collectors.some((c) => c.phone === phone)) throw refuse("COLLECTOR_EXISTS", 409);
    const code = `P-${String(217 + now().collectors.length).padStart(4, "0")}`;
    const who = { phone, name: input.name, payout_msisdn: normPhone(input.payout_msisdn), reward_pref: input.reward_pref };
    const c = makeCollector(code, who, myShop().id, iso());
    change((s) => ({ collectors: [c, ...s.collectors] }));
    return c;
  },
  async passport(id, days = 30) {
    const c = now().collectors.find((x) => x.id === id) ?? raise(refuse("COLLECTOR_NOT_FOUND", 404));
    const paid = (await rows()).filter((d) => d.collector.id === id && d.status === "paid");
    const pilot = c.code === DATA.picker.id;
    const day = (at: number) => new Date(at).toLocaleDateString("en-CA"); // 2026-12-19, local time
    const daily = Array.from({ length: days }, (_, i) => {
      const ago = days - 1 - i;
      const date = day(Date.now() - ago * DAY);
      const mine = paid.filter((d) => day(Date.parse(d.received_at)) === date);
      const before = pilot && ago > 0 ? (DATA.passport.dailyKg[29 - ago] ?? 0) : 0; // the sample has the last 30 days
      return {
        day: date,
        dropoffs_count: mine.length + (before ? 1 : 0),
        verified_kg: (sum(mine.map((d) => d.typed_kg)) + before).toFixed(3),
        income_bdt: (sum(mine.map((d) => d.payout?.amount_bdt ?? "0")) + Math.round(before * R.pickerPerKg)).toFixed(2),
      };
    });
    const visits = new Map<string, { shop: Shop; kg: number; n: number }>();
    const visit = (shop: Shop, n: number, kg: number) => {
      const v = visits.get(shop.id) ?? { shop, n: 0, kg: 0 };
      visits.set(shop.id, { shop, n: v.n + n, kg: v.kg + kg });
    };
    if (pilot) for (const v of DATA.passport.shops) visit(now().shops.find((s) => s.name === v.name)!, v.visits, 0);
    for (const d of paid) visit(now().shops.find((s) => s.id === d.shop.id)!, 1, Number(d.typed_kg));
    return {
      collector_id: c.id, collector_code: c.code, collector_name: c.name, msisdn_masked: c.msisdn_masked, first_seen_at: c.created_at, days,
      can_share: true, consent_at: c.consent_at, total_dropoffs: daily.reduce((s, d) => s + d.dropoffs_count, 0),
      total_verified_kg: sum(daily.map((d) => d.verified_kg)).toFixed(3), total_income_bdt: sum(daily.map((d) => d.income_bdt)).toFixed(2), daily,
      shops_used: [...visits.values()].map((v) => ({
        shop_id: v.shop.id, shop_code: v.shop.code, shop_name: v.shop.name, thana: v.shop.thana, dropoffs_count: v.n, verified_kg: v.kg.toFixed(3),
      })),
      generated_at: iso(),
    };
  },
  async stampPassport() {
    const { latest_seq, latest_hash, ok } = await localApi.verifyLedger();
    return { ok, seq: latest_seq ?? 0, hash: latest_hash ?? "" };
  },

  async submitDropoff(d) {
    const collector = (await localApi.findCollector(d.collectorPhone)) ?? raise(refuse("COLLECTOR_NOT_FOUND", 404));
    const entry = await record({
      shop: myShop(), collector, kg: Number(d.kg), reward: d.reward, all: d.allOnMat, mat: d.mat, scale: d.scale,
      key: await photoKey(d.mat), at: iso(), earlier: await rows(),
    });
    change((s) => ({ dropoffs: [entry, ...s.dropoffs] }));
    if (entry.status === "paid") toBin(entry.shop.id, Number(entry.typed_kg));
    return entry.id;
  },
  async retake(id, mat) {
    const old = await one(id);
    const scale = old.images.find((i) => i.kind === "scale")!;
    const demo = scale.url.startsWith("data:") ? undefined : scale.url.split("/").pop();
    const entry = await record(
      {
        shop: myShop(), collector: now().collectors.find((c) => c.id === old.collector.id)!, kg: Number(old.typed_kg), reward: old.reward,
        all: old.all_items_on_mat, mat, scale: { blob: new Blob(), src: scale.url, demo }, key: await photoKey(mat), at: iso(),
        earlier: (await rows()).filter((d) => d.id !== id),
      },
      old,
    );
    change((s) => ({ dropoffs: s.dropoffs.map((d) => (d.id === id ? entry : d)) }));
    if (entry.status === "paid") toBin(entry.shop.id, Number(entry.typed_kg));
  },
  async follow(id, onStep, signal) {
    const { status } = await one(id);
    for (const step of path(status)) {
      await new Promise((r) => setTimeout(r, 420));
      signal.throwIfAborted();
      onStep({ step, ok: true, ms: 420 });
    }
    return status;
  },
  async dropoffs({ since, limit = 100 } = {}) {
    const { role, id } = me();
    const mine = (await rows()).filter((d) => (role === "admin" || d.shop.id === id) && (!since || Date.parse(d.received_at) >= since.getTime()));
    return mine.slice(0, limit).map(short);
  },
  dropoff: one,

  async overview() {
    const all = await rows();
    const head = [...all].sort((a, b) => b.ledger[0]?.seq - a.ledger[0]?.seq)[0]?.ledger[0];
    return {
      pending_shops: now().shops.filter((s) => s.status === "pending").length,
      held_reviews: all.filter((d) => d.status === "held").length,
      payout_failures: 0,
      verified_kg_today: sum(all.filter((d) => d.status === "paid" && today(d.received_at)).map((d) => d.typed_kg)).toFixed(3),
      latest_ledger: head ?? null,
    };
  },
  shops: async () => now().shops,
  async decideShop(id, approve) {
    change((s) => ({ shops: s.shops.map((x) => (x.id === id ? { ...x, status: approve ? "approved" : "rejected", approved_at: approve ? iso() : null } : x)) }));
  },
  reviews: async () => (await rows()).filter((d) => d.status === "held"),
  async review(id, approve) {
    const d = await one(id);
    if (d.status !== "held") throw refuse("DROPOFF_NOT_HELD", 409);
    const kg = Number(d.typed_kg);
    const status = approve ? "paid" : "rejected";
    const decided: StoredDropoff = { ...d, status, decision: { ...d.decision, status, decided_at: iso() }, ...(approve && pay(kg)) };
    change((s) => ({ dropoffs: s.dropoffs.map((x) => (x.id === id ? decided : x)) }));
    if (approve) toBin(d.shop.id, kg);
  },
  async bins() {
    return now()
      .shops.filter((s) => s.status === "approved")
      .map((s) => {
        const daily = 4; // Sample: the server works this out from the last days.
        const next = Number(s.bin_current_kg) + daily;
        return {
          shop_id: s.id, shop_code: s.code, shop_name: s.name, thana: s.thana, lat: s.lat, lng: s.lng, bin_capacity_kg: s.bin_capacity_kg,
          bin_current_kg: s.bin_current_kg, fill_pct: s.bin_fill_pct, ewma_daily_kg: daily.toFixed(3), projected_24h_kg: next.toFixed(3),
          projected_24h_fill_pct: ((next / BIN_KG) * 100).toFixed(2), hours_to_threshold: null, due_for_pickup: next / BIN_KG > 0.85,
        };
      });
  },
  routes: async () => now().routes,
  async planRoute() {
    const started = performance.now();
    const { stops, km } = nearestFirst((await localApi.bins()).filter((b) => b.due_for_pickup));
    if (!stops.length) throw refuse("NO_SHOPS_DUE", 422);
    const route_id = newId();
    const pickups = stops.map(({ shop_id, shop_code, shop_name, thana, lat, lng, bin_current_kg }, i) => ({
      id: newId(), route_id, shop_id, shop_code, shop_name, thana, lat, lng, stop_order: i + 1, planned_kg: bin_current_kg,
    }));
    const route = {
      id: route_id, vehicle_id: "van-1", vehicle_name: DEPOT.van, status: "planned", planned_at: iso(), solver: "nearest_neighbour",
      solve_ms: Math.round(performance.now() - started), distance_km: km.toFixed(2), stream_destinations: streams(stops.at(-1)!), pickups,
    };
    change((s) => ({ routes: [route, ...s.routes] }));
  },
  async collectStop(id, kg) {
    const stop = changeStop(id, { collected_kg: kg, picked_at: iso() });
    change((s) => ({ shops: s.shops.map((x) => (x.id === stop.shop_id ? filled(x, 0) : x)) }));
  },
  async deliverStop(id, to) {
    changeStop(id, { destination_id: to.destination_id, epr_category: CATEGORY_OF[to.pack_type], delivered_at: iso() });
  },
  async createBrand(input) {
    const email = input.email.toLowerCase();
    if (now().brands.some((b) => b.email === email)) throw refuse("EMAIL_EXISTS", 409);
    const account = { ...input, email, password: randomPassword(), createdAt: iso() };
    change((s) => ({ brands: [...s.brands, account] }));
    return account;
  },
  async verifyLedger() {
    // The links between the entries we hold. The server also recomputes every hash.
    const entries = (await rows()).flatMap((d) => d.ledger).sort((a, b) => a.seq - b.seq);
    const broken = entries.find((e, i) => i > 0 && entries[i - 1].hash !== e.prev_hash);
    const last = entries.at(-1);
    return { ok: !broken, checked: entries.length, first_broken_seq: broken?.seq ?? null, latest_seq: last?.seq ?? null, latest_hash: last?.hash ?? null };
  },

  progress: async () => progress(brand().company, sample()),
  async trend() {
    const parts = sample() ? C.monthly : [];
    return parts.map((m) => ({ month: months[m.m], collected_kg: kilos(m.Flexible + m.Rigid + m["Single-use"]), dropoffs_count: 0 }));
  },
  async partnerShops() {
    if (!sample()) return [];
    return DATA.shops.map((s) => {
      const shop = now().shops.find((x) => x.name === s.name)!;
      return { id: shop.id, code: shop.code, name: s.name, thana: s.thana, lat: s.lat, lng: s.lng, collected_kg: s.kg.toFixed(3), dropoffs_count: 0 };
    });
  },
  async skus() {
    const packs = { Multilayer: "multilayer", Film: "mono_film", HDPE: "rigid_other", PP: "other" } as const;
    return (sample() ? C.skus : []).map((s) => ({
      sku_id: s.sku, brand: "Shonali", name: s.sku, pack_type: packs[s.pack], epr_category: CATEGORY[s.cat], items: Math.round((s.t * 1e6) / s.unitG),
      kg: kilos(s.t), destination_kind: s.pack === "Film" || s.pack === "HDPE" ? "recycler" : "energy_recovery",
    }));
  },
  async report() {
    const p = await localApi.progress();
    const lines = [["category", "placed_on_market_kg", "target_kg", "collected_kg", "pct_of_target"]];
    for (const c of p.categories) lines.push([c.category, c.placed_on_market_kg, c.target_kg, c.collected_kg, c.progress_pct]);
    return new File([lines.map((l) => l.join(",")).join("\n")], "phero-epr-report.csv", { type: "text/csv" });
  },
  ask: async () => raise(refuse("NEEDS_SERVER", 503)),
  shareLinks: async () =>
    now().links.filter((l) => l.email === me().id).map((l) => ({ id: l.id, token: l.token, createdAt: l.created_at, expiresAt: l.expires_at, revokedAt: l.revoked_at })),
  async createShareLink() {
    const l = { id: newId(), token: randomToken(20), email: me().id, created_at: iso(), expires_at: new Date(Date.now() + 14 * DAY).toISOString(), revoked_at: null };
    change((s) => ({ links: [l, ...s.links] }));
    return { id: l.id, token: l.token, createdAt: l.created_at, expiresAt: l.expires_at };
  },
  async revokeShareLink(id) {
    change((s) => ({ links: s.links.map((l) => (l.id === id ? { ...l, revoked_at: iso() } : l)) }));
  },

  async audit(token) {
    const l = now().links.find((x) => x.token === token && !x.revoked_at && Date.parse(x.expires_at) > Date.now());
    const account = l && now().brands.find((b) => b.email === l.email);
    if (!account) throw refuse("SHARE_LINK_INVALID", 404);
    const check = await localApi.verifyLedger();
    const p = progress(account.company, account.company === C.name);
    return {
      company_name: p.company_name, epr_year: 1, ledger_ok: check.ok, latest_seq: check.latest_seq ?? 0, latest_hash: check.latest_hash ?? "",
      categories: p.categories, batches: (await rows()).filter((d) => d.status === "paid").map(short), generated_at: iso(),
    };
  },
  async auditDropoff(token, id) {
    await localApi.audit(token);
    return one(id);
  },

  local: {
    reset() {
      reset();
      ready = seed();
    },
  },
};
