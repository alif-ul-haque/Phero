import { DATA } from "@/data/sample";
import { randomToken, sha256 } from "@/lib/hash";
import type { BrandAccount, Collector, Dropoff, PickupRoute, Shop } from "../port";
import seen from "@/data/demo-seen.json";

/* Pilot data for running without a server. Everything stays in this browser.
   Every shop, person and company here is fictional. */

const KEY = "phero.local.v4";

export type Seen = { status: string; scale: string | null; detections: Dropoff["detections"]; shares: Omit<Dropoff["shares"][number], "kg">[] };
export const SEEN = seen as unknown as Record<string, Seen>;

/** A drop-off plus what we need to recognise its photo later. */
export type StoredDropoff = Dropoff & { photoKey: string };
export type StoredLink = { id: string; token: string; email: string; created_at: string; expires_at: string; revoked_at: string | null };

export interface State {
  shops: Shop[];
  routes: PickupRoute[]; // newest first
  collectors: Collector[];
  dropoffs: StoredDropoff[]; // newest first
  brands: (BrandAccount & { password: string })[];
  links: StoredLink[];
}

const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();
const DAY = 1440;

const OWNERS: Record<string, [code: string, owner: string]> = {
  "Jamal Store": ["S-014", "Jamal Uddin"],
  "Bismillah Store": ["S-012", "Abdul Mannan"],
  "Ma Babar Doa Store": ["S-013", "Rashida Begum"],
  "Shapla Store": ["S-015", "Selina Akter"],
  "Rahman General Store": ["S-016", "Mizanur Rahman"],
  "New Bhai Bhai Store": ["S-017", "Faruk Hossain"],
  "Nabil Mudi Dokan": ["S-018", "Nabil Ahmed"],
  "Ruposhi Store": ["S-019", "Shirin Sultana"],
  "Al-Amin Store": ["S-020", "Al-Amin Mia"],
  "Kona Store": ["S-021", "Kamal Hossain"],
};

export const BIN_KG = 50;

export function makeShop(code: string, s: Pick<Shop, "name" | "owner_name" | "phone" | "thana" | "address" | "lat" | "lng">, status: Shop["status"], minutes: number): Shop {
  return {
    ...s, id: code, code, status, bin_capacity_kg: `${BIN_KG}.000`, bin_current_kg: "0.000", bin_fill_pct: "0.00",
    commission_bdt_per_kg: DATA.rates.shopPerKg.toFixed(2), applied_at: ago(minutes), approved_at: status === "approved" ? ago(minutes - DAY) : null,
  };
}

export const filled = (shop: Shop, kg: number): Shop => ({
  ...shop,
  bin_current_kg: kg.toFixed(3),
  bin_fill_pct: Math.min(100, (kg / BIN_KG) * 100).toFixed(2),
});

function shops(): Shop[] {
  const active = DATA.shops.map((s) => {
    const [code, owner_name] = OWNERS[s.name];
    const phone = `01711000${code.slice(2)}`;
    const shop = makeShop(code, { name: s.name, owner_name, phone, thana: s.thana, address: `${s.thana}, Dhaka`, lat: s.lat, lng: s.lng }, "approved", 60 * DAY);
    return filled(shop, (s.fill / 100) * BIN_KG);
  });
  return [
    ...active,
    makeShop("S-022", { name: "Moyna Store", owner_name: "Abul Kashem", phone: "01811220022", thana: "Mohammadpur", address: "Road 4, Shyamoli", lat: 23.7702, lng: 90.3552 }, "pending", 26 * 60),
    makeShop("S-023", { name: "Taj General Store", owner_name: "Rumana Akter", phone: "01911330023", thana: "Dhanmondi", address: "Road 9/A", lat: 23.7449, lng: 90.3725 }, "pending", 5 * 60),
  ];
}

export const mask = (phone: string) => `${phone.slice(0, 5)}-••${phone.slice(7)}`;

export function makeCollector(code: string, c: Pick<Collector, "phone" | "name" | "payout_msisdn" | "reward_pref">, shop: string, at: string): Collector {
  return {
    ...c, id: code, code, msisdn_masked: mask(c.payout_msisdn), registered_shop_id: shop,
    daily_cap_kg: DATA.rates.dailyCapKg.toFixed(3), consent_at: at, created_at: at,
  };
}

function collectors(): Collector[] {
  const rows = [
    ["P-0217", "01712344521", "Rokeya", "bkash", "S-014", 66],
    ["P-0218", "01819552310", "Shefali", "bkash", "S-014", 59],
    ["P-0219", "01923118876", "Amena", "discount", "S-014", 47],
    ["P-0220", "01556704412", "Karim", "bkash", "S-015", 62],
    ["P-0221", "01633908871", "Hasan", "bkash", "S-012", 40],
  ] as const;
  return rows.map(([code, phone, name, reward_pref, shop, days]) => makeCollector(code, { phone, name, payout_msisdn: phone, reward_pref }, shop, ago(days * DAY)));
}

export async function chain(d: Omit<StoredDropoff, "ledger">, last: StoredDropoff | undefined, event: "DROPOFF_ACCEPTED" | "DROPOFF_HELD" | "DROPOFF_BLOCKED") {
  const before = last?.ledger.at(-1);
  const prev_hash = before?.hash ?? "0".repeat(64);
  const { images, ...entry } = d;
  return [{ seq: (before?.seq ?? 0) + 1, event, prev_hash, hash: await sha256(prev_hash + JSON.stringify(entry) + images.map((i) => i.sha256).join("")) }];
}

const fresh = (): State => ({
  shops: shops(),
  routes: [],
  collectors: collectors(),
  dropoffs: [],
  brands: [{ company: DATA.company.name, contact: "Nusrat Jahan", email: "brand@shonali.example", password: "shonali2026", createdAt: ago(40 * DAY) }],
  links: [],
});

function load(): State {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return JSON.parse(raw);
  } catch {
    /* start again with the pilot data */
  }
  return fresh();
}

let state = load();

export const now = () => state;

export function change(patch: (s: State) => Partial<State>) {
  state = { ...state, ...patch(state) };
  localStorage.setItem(KEY, JSON.stringify(state));
}

export const reset = () => change(fresh);
export const newId = () => randomToken(12);

// Another tab (the admin) changed something. The pages ask again when they get the focus.
window.addEventListener("storage", (e) => {
  if (e.key === KEY) state = load();
});
