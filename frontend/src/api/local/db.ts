/* The Round-1 data store, unchanged in behaviour: everything lives in this browser's localStorage
   under "phero.store.v2", so every role sees the same records on this device and other tabs stay
   in sync. It moved here from state/store.tsx (FE-01) so that LocalApi can use it outside React.
   The functions are synchronous; LocalApi wraps them in Promises to fit the PheroApi port. */
import { DATA } from "@/data/sample";
import { seedBrands, seedCollectors, seedDropoffs, seedShops } from "@/data/seed";
import { custodyFor, dateTimeOf, timeOf } from "@/lib/dropoff";
import { normPhone, randomToken, sha256 } from "@/lib/hash";
import type { BrandAccount, Collector, DropoffRec, ShareLink, ShopRec } from "@/state/types";
import type { NewBrandAccount, NewDropoff, NewShop } from "../port";

const KEY = "phero.store.v2";

export interface StoreState {
  shops: ShopRec[];
  collectors: Collector[];
  dropoffs: DropoffRec[]; // newest first
  brands: BrandAccount[];
  shareLinks: ShareLink[];
}

const fresh = (): StoreState => ({
  shops: seedShops(),
  collectors: seedCollectors(),
  dropoffs: seedDropoffs(),
  brands: seedBrands(),
  shareLinks: [],
});

function load(): StoreState {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return JSON.parse(raw) as StoreState;
  } catch {
    /* ignore and start fresh */
  }
  return fresh();
}

let state: StoreState | null = null;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());

/** The current data. Loaded on first use, so API mode never touches localStorage. */
export function getState(): StoreState {
  if (!state) {
    state = load();
    localStorage.setItem(KEY, JSON.stringify(state)); // Round 1 saved the pilot data on first visit
    // Keep tabs in sync (e.g. the admin approves a shop in another tab)
    window.addEventListener("storage", (e) => {
      if (e.key === KEY && e.newValue) {
        state = JSON.parse(e.newValue) as StoreState;
        emit();
      }
    });
  }
  return state;
}

function set(update: (s: StoreState) => StoreState) {
  state = update(getState());
  localStorage.setItem(KEY, JSON.stringify(state));
  emit();
}

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const shopById = (id: string) => getState().shops.find((s) => s.id === id);
export const shopByPhone = (phone: string) => getState().shops.find((s) => normPhone(s.phone) === normPhone(phone));
export const collectorByPhone = (phone: string) => getState().collectors.find((c) => normPhone(c.phone) === normPhone(phone));

export function registerShop(input: NewShop): ShopRec {
  const nums = getState().shops.map((s) => Number(s.id.slice(2)));
  const shop: ShopRec = {
    ...input,
    id: `S-${String(Math.max(...nums) + 1).padStart(3, "0")}`,
    status: "pending",
    appliedAt: new Date().toISOString(),
    binFill: 0,
    pickupBooked: false,
  };
  set((s) => ({ ...s, shops: [...s.shops, shop] }));
  return shop;
}

export function setShopStatus(id: string, status: ShopRec["status"]) {
  set((s) => ({ ...s, shops: s.shops.map((x) => (x.id === id ? { ...x, status } : x)) }));
}

export function addCollector(c: Collector) {
  set((s) => ({ ...s, collectors: [c, ...s.collectors.filter((x) => normPhone(x.phone) !== normPhone(c.phone))] }));
}

/** Append a drop-off to the hash-chained ledger and return the stored record. */
export async function addDropoff(input: NewDropoff): Promise<DropoffRec> {
  const last = getState().dropoffs.reduce((a, b) => (b.seq > a.seq ? b : a));
  const seq = last.seq + 1;
  const id = `D-${Number(last.id.slice(2)) + 1}`;
  const prev = last.hash;
  const hash = await sha256(prev + JSON.stringify({ ...input, id, seq }));
  const rec: DropoffRec = { ...input, id, seq, prev, hash, custody: [] };
  rec.custody = custodyFor(rec, timeOf(rec.at));
  set((s) => ({
    ...s,
    dropoffs: [rec, ...s.dropoffs],
    shops:
      rec.status === "paid"
        ? s.shops.map((x) => (x.id === rec.shopId ? { ...x, binFill: Math.min(100, Math.round(x.binFill + rec.kg * 2)) } : x))
        : s.shops,
  }));
  return rec;
}

/** Human-in-the-loop decision on a held drop-off. */
export function reviewDropoff(id: string, approve: boolean) {
  const now = new Date().toISOString();
  set((s) => ({
    ...s,
    dropoffs: s.dropoffs.map((d) => {
      if (d.id !== id) return d;
      const done = d.custody.filter(([k]) => k === "done");
      if (!approve)
        return { ...d, status: "rejected", reason: "admin", custody: [...done, ["done", dateTimeOf(now), "Rejected by admin · collector notified by SMS"]] };
      const tk = Math.round(d.ocr * DATA.rates.pickerPerKg);
      return {
        ...d,
        status: "paid",
        reason: "admin",
        tk,
        commission: d.ocr * DATA.rates.shopPerKg,
        payRef: `SIM-${randomToken(3).toUpperCase()}`,
        custody: [
          ...done,
          ["done", dateTimeOf(now), `Approved by admin at the scale reading (${d.ocr.toFixed(2)} kg) · Tk ${tk} paid`],
          ["now", "In shop bin", "Waiting for the next pickup van"],
        ],
      };
    }),
  }));
}

export function bookPickup(shopId: string) {
  set((s) => ({ ...s, shops: s.shops.map((x) => (x.id === shopId ? { ...x, pickupBooked: true } : x)) }));
}

export function markPickupDone(shopId: string) {
  set((s) => ({ ...s, shops: s.shops.map((x) => (x.id === shopId ? { ...x, binFill: 0, pickupBooked: false } : x)) }));
}

export function createBrand(input: NewBrandAccount): BrandAccount {
  const acc: BrandAccount = {
    ...input,
    id: `B-${String(getState().brands.length + 1).padStart(2, "0")}`,
    password: randomToken(10),
    createdAt: new Date().toISOString(),
  };
  set((s) => ({ ...s, brands: [...s.brands, acc] }));
  return acc;
}

export function createShareLink(brandId: string): ShareLink {
  const link: ShareLink = { token: randomToken(20), brandId, createdAt: new Date().toISOString(), revoked: false };
  set((s) => ({ ...s, shareLinks: [link, ...s.shareLinks] }));
  return link;
}

export function revokeShareLink(token: string) {
  set((s) => ({ ...s, shareLinks: s.shareLinks.map((l) => (l.token === token ? { ...l, revoked: true } : l)) }));
}

export function resetData() {
  set(() => fresh());
}
