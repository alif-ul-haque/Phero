import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { DATA } from "@/data/sample";
import { seedBrands, seedCollectors, seedDropoffs, seedShops } from "@/data/seed";
import { custodyFor, dateTimeOf, timeOf } from "@/lib/dropoff";
import { normPhone, randomToken, sha256 } from "@/lib/hash";
import type { BrandAccount, Collector, DropoffRec, ShareLink, ShopRec } from "./types";

/* The app's data. Until the FastAPI backend exists (build window, from 11 Dec) it lives in
   the browser's localStorage, so every role sees the same records on this device. */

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

export type NewShop = Pick<ShopRec, "name" | "owner" | "phone" | "thana" | "address" | "lat" | "lng">;
export type NewDropoff = Omit<DropoffRec, "id" | "seq" | "prev" | "hash" | "custody">;

function useStoreValue() {
  const [state, setState] = useState<StoreState>(load);

  useEffect(() => {
    localStorage.setItem(KEY, JSON.stringify(state));
  }, [state]);

  // Keep tabs in sync (e.g. the admin approves a shop in another tab)
  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === KEY && e.newValue) setState(JSON.parse(e.newValue));
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const shopById = useCallback((id: string) => state.shops.find((s) => s.id === id), [state.shops]);
  const shopByPhone = useCallback((phone: string) => state.shops.find((s) => normPhone(s.phone) === normPhone(phone)), [state.shops]);
  const collectorByPhone = useCallback(
    (phone: string) => state.collectors.find((c) => normPhone(c.phone) === normPhone(phone)),
    [state.collectors],
  );

  const actions = useMemo(
    () => ({
      registerShop(input: NewShop): ShopRec {
        const nums = state.shops.map((s) => Number(s.id.slice(2)));
        const shop: ShopRec = {
          ...input,
          id: `S-${String(Math.max(...nums) + 1).padStart(3, "0")}`,
          status: "pending",
          appliedAt: new Date().toISOString(),
          binFill: 0,
          pickupBooked: false,
        };
        setState((s) => ({ ...s, shops: [...s.shops, shop] }));
        return shop;
      },

      setShopStatus(id: string, status: ShopRec["status"]) {
        setState((s) => ({ ...s, shops: s.shops.map((x) => (x.id === id ? { ...x, status } : x)) }));
      },

      addCollector(c: Collector) {
        setState((s) => ({ ...s, collectors: [c, ...s.collectors.filter((x) => normPhone(x.phone) !== normPhone(c.phone))] }));
      },

      /** Append a drop-off to the hash-chained ledger and return the stored record. */
      async addDropoff(input: NewDropoff): Promise<DropoffRec> {
        const last = state.dropoffs.reduce((a, b) => (b.seq > a.seq ? b : a));
        const seq = last.seq + 1;
        const id = `D-${Number(last.id.slice(2)) + 1}`;
        const prev = last.hash;
        const hash = await sha256(prev + JSON.stringify({ ...input, id, seq }));
        const rec: DropoffRec = { ...input, id, seq, prev, hash, custody: [] };
        rec.custody = custodyFor(rec, timeOf(rec.at));
        setState((s) => ({
          ...s,
          dropoffs: [rec, ...s.dropoffs],
          shops:
            rec.status === "paid"
              ? s.shops.map((x) => (x.id === rec.shopId ? { ...x, binFill: Math.min(100, Math.round(x.binFill + rec.kg * 2)) } : x))
              : s.shops,
        }));
        return rec;
      },

      /** Human-in-the-loop decision on a held drop-off. */
      reviewDropoff(id: string, approve: boolean) {
        const now = new Date().toISOString();
        setState((s) => ({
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
      },

      bookPickup(shopId: string) {
        setState((s) => ({ ...s, shops: s.shops.map((x) => (x.id === shopId ? { ...x, pickupBooked: true } : x)) }));
      },

      markPickupDone(shopId: string) {
        setState((s) => ({ ...s, shops: s.shops.map((x) => (x.id === shopId ? { ...x, binFill: 0, pickupBooked: false } : x)) }));
      },

      createBrand(input: Pick<BrandAccount, "company" | "contact" | "email">): BrandAccount {
        const acc: BrandAccount = {
          ...input,
          id: `B-${String(state.brands.length + 1).padStart(2, "0")}`,
          password: randomToken(10),
          createdAt: new Date().toISOString(),
        };
        setState((s) => ({ ...s, brands: [...s.brands, acc] }));
        return acc;
      },

      createShareLink(brandId: string): ShareLink {
        const link: ShareLink = { token: randomToken(20), brandId, createdAt: new Date().toISOString(), revoked: false };
        setState((s) => ({ ...s, shareLinks: [link, ...s.shareLinks] }));
        return link;
      },

      revokeShareLink(token: string) {
        setState((s) => ({ ...s, shareLinks: s.shareLinks.map((l) => (l.token === token ? { ...l, revoked: true } : l)) }));
      },

      resetData() {
        setState(fresh());
      },
    }),
    [state.shops, state.dropoffs, state.brands],
  );

  return { ...state, shopById, shopByPhone, collectorByPhone, ...actions };
}

type Store = ReturnType<typeof useStoreValue>;
const Ctx = createContext<Store | null>(null);

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const value = useStoreValue();
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useStore() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useStore must be used inside <StoreProvider>");
  return ctx;
}
