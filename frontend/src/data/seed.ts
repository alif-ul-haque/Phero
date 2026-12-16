/* First-run data for the app store. Every shop, person and company here is fictional. */
import { DATA } from "@/data/sample";
import { BATCHES } from "@/data/audit";
import type { BrandAccount, Collector, DropoffRec, ShopRec } from "@/state/types";
import { custodyFor, timeOf } from "@/lib/dropoff";

const OWNERS: Record<string, [string, string, string]> = {
  "Jamal Store": ["S-014", "Jamal Uddin", "01711-000014"],
  "Bismillah Store": ["S-012", "Abdul Mannan", "01711-000012"],
  "Ma Babar Doa Store": ["S-013", "Rashida Begum", "01711-000013"],
  "Shapla Store": ["S-015", "Selina Akter", "01711-000015"],
  "Rahman General Store": ["S-016", "Mizanur Rahman", "01711-000016"],
  "New Bhai Bhai Store": ["S-017", "Faruk Hossain", "01711-000017"],
  "Nabil Mudi Dokan": ["S-018", "Nabil Ahmed", "01711-000018"],
  "Ruposhi Store": ["S-019", "Shirin Sultana", "01711-000019"],
  "Al-Amin Store": ["S-020", "Al-Amin Mia", "01711-000020"],
  "Kona Store": ["S-021", "Kamal Hossain", "01711-000021"],
};

const ago = (min: number) => new Date(Date.now() - min * 60_000).toISOString();
const daysAgo = (d: number) => new Date(Date.now() - d * 86_400_000).toISOString();

export function seedShops(): ShopRec[] {
  const active: ShopRec[] = DATA.shops.map((s) => {
    const [id, owner, phone] = OWNERS[s.name];
    return {
      id, name: s.name, owner, phone, thana: s.thana, address: `${s.thana}, Dhaka`,
      status: "approved", appliedAt: daysAgo(60), lat: s.lat, lng: s.lng,
      binFill: s.fill, pickupBooked: s.name === "Jamal Store",
    };
  });
  const pending: ShopRec[] = [
    {
      id: "S-022", name: "Moyna Store", owner: "Abul Kashem", phone: "01811-220022", thana: "Mohammadpur",
      address: "Road 4, Shyamoli, Mohammadpur", status: "pending", appliedAt: ago(26 * 60),
      lat: 23.7702, lng: 90.3552, binFill: 0, pickupBooked: false,
    },
    {
      id: "S-023", name: "Taj General Store", owner: "Rumana Akter", phone: "01911-330023", thana: "Dhanmondi",
      address: "Road 9/A, Dhanmondi", status: "pending", appliedAt: ago(5 * 60),
      lat: 23.7449, lng: 90.3725, binFill: 0, pickupBooked: false,
    },
  ];
  return [...active, ...pending];
}

export function seedCollectors(): Collector[] {
  return [
    { phone: DATA.picker.phoneFull, name: "Rokeya", bkash: DATA.picker.phoneFull, reward: "bkash", shopId: "S-014", since: "2026-10-14T10:00:00.000Z" },
    { phone: "01819-552310", name: "Shefali", bkash: "01819-552310", reward: "bkash", shopId: "S-014", since: "2026-10-21T10:00:00.000Z" },
    { phone: "01923-118876", name: "Amena", bkash: "01923-118876", reward: "discount", shopId: "S-014", since: "2026-11-02T10:00:00.000Z" },
    { phone: "01556-704412", name: "Karim", bkash: "01556-704412", reward: "bkash", shopId: "S-015", since: "2026-10-18T10:00:00.000Z" },
    { phone: "01633-908871", name: "Hasan", bkash: "01633-908871", reward: "bkash", shopId: "S-012", since: "2026-11-09T10:00:00.000Z" },
  ];
}

const PHONES: Record<string, string> = { Rokeya: DATA.picker.phoneFull, Karim: "01556-704412", Shefali: "01819-552310", Hasan: "01633-908871" };
const MINUTES_AGO: Record<string, number> = { "D-1043": 20, "D-1042": 46, "D-1041": 68, "D-1040": 95 };

export function seedDropoffs(): DropoffRec[] {
  return BATCHES.map((b) => {
    const [shopId] = OWNERS[b.shop];
    const at = ago(MINUTES_AGO[b.id]);
    const rec: DropoffRec = {
      id: b.id, at, shopId, shopName: b.shop, collectorPhone: PHONES[b.picker], collectorName: b.picker,
      kg: b.kg, ocr: b.ocr, status: b.status, reason: b.status === "held" ? "review" : b.status === "rejected" ? "duplicate" : undefined,
      dupOf: b.status === "rejected" ? "D-0987" : undefined,
      tk: b.tk, commission: b.status === "paid" ? b.kg * DATA.rates.shopPerKg : 0, reward: "bkash",
      payRef: b.ref, photoKey: `seed-${b.id}`, photoVariant: "A", gps: b.gps,
      seq: b.seq, prev: b.prev, hash: b.hash, checks: b.checks, custody: [],
    };
    rec.custody = custodyFor(rec, timeOf(at));
    return rec;
  });
}

export function seedBrands(): BrandAccount[] {
  return [
    {
      id: "B-01", company: DATA.company.name, contact: "Nusrat Jahan", email: "brand@shonali.example",
      password: "shonali2026", createdAt: daysAgo(40),
    },
  ];
}

export const ADMIN = { id: "A-01", name: "Phero operations", email: "admin@phero.example", password: "phero-admin" };
