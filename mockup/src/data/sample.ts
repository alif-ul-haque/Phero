/* Sample data for the static mockup.
   Every brand, company, shop and person here is a fictional placeholder,
   and every number is made up for illustration. */

export type ClassKey = 'sachet_packet' | 'polythene_film' | 'pet_bottle' | 'cup_container' | 'straw_cutlery';
export type BrandKey = 'shonali' | 'mukta' | 'crispo' | 'chaghor' | 'noodlo' | 'moshla' | 'jhorna' | 'unknown';
export type EprCategory = 'Flexible' | 'Rigid' | 'Single-use';

export interface MatItem {
  cls: ClassKey;
  brand: BrandKey | null;
  cx: number; cy: number; w: number; h: number; r: number;
  conf: number;
  bconf?: number;
}

export interface Share { brand: BrandKey | null; items: number; pct: number }

export const DATA = {
  rates: { pickerPerKg: 12, shopPerKg: 3, dailyCapKg: 15 },

  shop: {
    id: "S-014", name: "Jamal Store", owner: "Jamal Uddin",
    thana: "Mohammadpur", thanaBn: "মোহাম্মদপুর", lat: 23.7662, lng: 90.3571,
  },

  picker: {
    id: "P-0217", name: "Rokeya", nameBn: "রোকেয়া",
    phone: "01712-••4521", phoneFull: "01712-344521", reward: "bkash",
  },

  // Detector classes (unified label map) and their EPR category
  classes: {
    sachet_packet:  { en: "Sachet / packet",  bn: "স্যাশে / প্যাকেট", cat: "Flexible",   color: "#0f7b5f" },
    polythene_film: { en: "Polythene film",   bn: "পলিথিন",          cat: "Flexible",   color: "#6a5acd" },
    pet_bottle:     { en: "PET bottle",       bn: "পেট বোতল",        cat: "Rigid",      color: "#2f7fd8" },
    cup_container:  { en: "Cup / container",  bn: "কাপ / কন্টেইনার", cat: "Rigid",      color: "#c26a1b" },
    straw_cutlery:  { en: "Straw / cutlery",  bn: "স্ট্র / চামচ",     cat: "Single-use", color: "#b0367a" },
  },

  // Fictional brands with unit weight (g) from the weighing table
  brands: {
    shonali: { name: "Shonali",     product: "Shampoo sachet 6 ml",   unitG: 2.1, color: "#e0559a" },
    mukta:   { name: "Mukta",       product: "Detergent sachet 20 g", unitG: 4.5, color: "#2f7fd8" },
    crispo:  { name: "Crispo",      product: "Chips packet 25 g",     unitG: 3.2, color: "#f2a516" },
    chaghor: { name: "Cha-Ghor",    product: "Tea sachet",            unitG: 2.0, color: "#2e8b57" },
    noodlo:  { name: "Noodlo",      product: "Noodles packet",        unitG: 4.0, color: "#d64545" },
    moshla:  { name: "Moshla Bari", product: "Spice sachet",          unitG: 2.4, color: "#8b5a2b" },
    jhorna:  { name: "Jhorna",      product: "Water bottle 500 ml",   unitG: 18,  color: "#7fc4e8" },
    unknown: { name: "Unknown",     product: "No confident match",    unitG: 3.0, color: "#9aa5a0" },
  },

  // The sample drop-off shown in the shop flow
  dropoff: {
    id: "D-1043",
    previousId: "D-1029",
    previousTime: "10:12",
    time: "11:46",
    date: "3 Dec 2026",
    sampleKg: 2.80,       // what the sample scale photo shows
    ocrKg: 2.79,          // what scale-display OCR reads from the sample photo
    gpsMeters: 12,
    anomalyScore: 0.12,
    usedTodayKg: 0,       // picker's kg before this drop-off
    payoutRef: "SIM-8F3A21",
    ledger: {
      seq: 24881,
      prevHash: "a195aee89619080097c92570d9f20057900d6fe648052a7b8b2940d01eaa7160",
      hash: "10d3985d60cdf11077d240d08bc514e576de02c51948eedc8c15c8e340e9fd3a",
    },

    // Items on the Phero mat (one sample handful). cx/cy/w/h in mat units (600 x 420), r = rotation.
    items: <MatItem[]>[
      { cls: "sachet_packet",  brand: "shonali", cx: 90,  cy: 85,  w: 38, h: 56, r: -12, conf: 0.94, bconf: 0.93 },
      { cls: "sachet_packet",  brand: "mukta",   cx: 174, cy: 82,  w: 46, h: 62, r: 8,   conf: 0.95, bconf: 0.96 },
      { cls: "polythene_film", brand: null,      cx: 262, cy: 90,  w: 64, h: 50, r: 20,  conf: 0.88 },
      { cls: "sachet_packet",  brand: "crispo",  cx: 340, cy: 84,  w: 44, h: 58, r: -6,  conf: 0.93, bconf: 0.91 },
      { cls: "sachet_packet",  brand: "shonali", cx: 428, cy: 88,  w: 38, h: 56, r: 15,  conf: 0.92, bconf: 0.89 },
      { cls: "sachet_packet",  brand: "chaghor", cx: 506, cy: 84,  w: 36, h: 50, r: -20, conf: 0.90, bconf: 0.87 },
      { cls: "sachet_packet",  brand: "noodlo",  cx: 94,  cy: 172, w: 46, h: 60, r: 5,   conf: 0.94, bconf: 0.95 },
      { cls: "pet_bottle",     brand: "jhorna",  cx: 176, cy: 176, w: 26, h: 78, r: 70,  conf: 0.97, bconf: 0.90 },
      { cls: "sachet_packet",  brand: "shonali", cx: 256, cy: 168, w: 38, h: 56, r: -4,  conf: 0.95, bconf: 0.94 },
      { cls: "sachet_packet",  brand: "mukta",   cx: 344, cy: 174, w: 46, h: 62, r: -15, conf: 0.93, bconf: 0.92 },
      { cls: "polythene_film", brand: null,      cx: 424, cy: 170, w: 62, h: 48, r: -10, conf: 0.86 },
      { cls: "sachet_packet",  brand: "crispo",  cx: 512, cy: 172, w: 44, h: 58, r: 12,  conf: 0.91, bconf: 0.90 },
      { cls: "sachet_packet",  brand: "moshla",  cx: 88,  cy: 258, w: 36, h: 50, r: 25,  conf: 0.89, bconf: 0.82 },
      { cls: "sachet_packet",  brand: "shonali", cx: 172, cy: 254, w: 38, h: 56, r: -18, conf: 0.93, bconf: 0.91 },
      { cls: "cup_container",  brand: null,      cx: 260, cy: 258, w: 44, h: 50, r: 0,   conf: 0.90 },
      { cls: "sachet_packet",  brand: "unknown", cx: 338, cy: 256, w: 42, h: 56, r: 10,  conf: 0.87, bconf: 0.41 },
      { cls: "sachet_packet",  brand: "noodlo",  cx: 428, cy: 252, w: 46, h: 60, r: -8,  conf: 0.92, bconf: 0.93 },
      { cls: "polythene_film", brand: null,      cx: 508, cy: 260, w: 60, h: 50, r: 35,  conf: 0.84 },
      { cls: "sachet_packet",  brand: "crispo",  cx: 92,  cy: 340, w: 44, h: 58, r: -25, conf: 0.90, bconf: 0.88 },
      { cls: "sachet_packet",  brand: "mukta",   cx: 176, cy: 338, w: 46, h: 62, r: 6,   conf: 0.94, bconf: 0.95 },
      { cls: "straw_cutlery",  brand: null,      cx: 258, cy: 342, w: 8,  h: 70, r: 40,  conf: 0.81 },
      { cls: "sachet_packet",  brand: "chaghor", cx: 342, cy: 336, w: 36, h: 50, r: 14,  conf: 0.91, bconf: 0.90 },
      { cls: "polythene_film", brand: null,      cx: 426, cy: 342, w: 62, h: 46, r: -30, conf: 0.85 },
      { cls: "sachet_packet",  brand: "shonali", cx: 510, cy: 338, w: 38, h: 56, r: 3,   conf: 0.94, bconf: 0.92 },
    ],

    // Share of the batch weight per brand: kg_b = W * n_b*g_b / sum(n_k*g_k)
    // (pre-computed for the sample; sum of n*g on the mat = 95.5 g)
    shares: <Share[]>[
      { brand: "jhorna",  items: 1, pct: 18.8 },
      { brand: "mukta",   items: 3, pct: 14.1 },
      { brand: "shonali", items: 5, pct: 11.0 },
      { brand: "crispo",  items: 3, pct: 10.1 },
      { brand: "noodlo",  items: 2, pct: 8.4 },
      { brand: "chaghor", items: 2, pct: 4.2 },
      { brand: "moshla",  items: 1, pct: 2.5 },
      { brand: null,      items: 7, pct: 30.9 }, // unknown sachet + polythene + cup + straw
    ],
    byCategory: <{ cat: EprCategory; pct: number }[]>[
      { cat: "Flexible",   pct: 74.3 },
      { cat: "Rigid",      pct: 25.1 },
      { cat: "Single-use", pct: 0.5 },
    ],
  },

  // Picker Passport: kg per day for the last 30 days (4 Nov → 3 Dec 2026, today last)
  passport: {
    since: "14 Oct 2026",
    startDate: "2026-11-04",
    dailyKg: [2.1, 1.8, 0, 2.6, 3.0, 2.2, 1.9, 0, 2.8, 2.4, 2.0, 1.5, 0, 2.7, 3.1,
              2.3, 1.6, 2.0, 0, 2.5, 2.9, 1.7, 2.2, 0, 2.4, 1.9, 2.6, 1.3, 0, 2.8],
    shops: [
      { name: "Jamal Store", visits: 17 },
      { name: "Shapla Store", visits: 7 },
    ],
    recent: [
      { date: "3 Dec", shop: "Jamal Store", kg: 2.8, tk: 34, status: "paid" },
      { date: "1 Dec", shop: "Shapla Store", kg: 1.3, tk: 16, status: "paid" },
      { date: "30 Nov", shop: "Jamal Store", kg: 2.6, tk: 31, status: "paid" },
      { date: "29 Nov", shop: "Jamal Store", kg: 1.9, tk: 23, status: "paid" },
      { date: "28 Nov", shop: "Shapla Store", kg: 2.4, tk: 29, status: "paid" },
    ],
  },

  // Brand / PRO view for one fictional producer
  company: {
    name: "Shonali Consumer Products Ltd.",
    pro: "GreenLoop PRO",
    year: "2026–27",
    asOf: "3 Dec 2026",
    targetPct: 15,
    categories: [
      { key: "Flexible",   desc: "Sachets, laminates, multilayer, film", placedT: 480, collectedT: 7.52 },
      { key: "Rigid",      desc: "Bottles, caps, tubs",                  placedT: 140, collectedT: 2.10 },
      { key: "Single-use", desc: "Non-banned single-use items",          placedT: 20,  collectedT: 0.12 },
    ],
    monthly: [
      { m: "Sep",  Flexible: 1.42, Rigid: 0.41, "Single-use": 0.03 },
      { m: "Oct",  Flexible: 2.18, Rigid: 0.62, "Single-use": 0.04 },
      { m: "Nov",  Flexible: 3.61, Rigid: 0.98, "Single-use": 0.04 },
      { m: "Dec*", Flexible: 0.31, Rigid: 0.09, "Single-use": 0.01 },
    ],
    skus: [
      { sku: "Shampoo sachet 6 ml",      pack: "Multilayer", cat: "Flexible",   unitG: 2.1, t: 4.88 },
      { sku: "Conditioner sachet 6 ml",  pack: "Multilayer", cat: "Flexible",   unitG: 2.3, t: 1.37 },
      { sku: "Soap wrapper",             pack: "Film",       cat: "Flexible",   unitG: 1.6, t: 1.27 },
      { sku: "Shampoo bottle 180 ml",    pack: "HDPE",       cat: "Rigid",      unitG: 21,  t: 2.10 },
      { sku: "Sample-pack spatula",      pack: "PP",         cat: "Single-use", unitG: 0.8, t: 0.12 },
    ],
    destinations: [
      { name: "Recycler A — film and HDPE to pellets, Narayanganj", kind: "Recycling", t: 6.92 },
      { name: "Partner B — multilayer co-processing (energy recovery)", kind: "Energy recovery", t: 2.82 },
    ],
    thanas: [
      { name: "Mohammadpur", t: 6.03, shops: 5 },
      { name: "Dhanmondi", t: 3.71, shops: 5 },
    ],
    evidence: {
      dropoffs: 1284, shops: 10, pickers: 96, firstSeq: 10214, lastSeq: 24881,
      lastHash: "10d3985d60cdf11077d240d08bc514e576de02c51948eedc8c15c8e340e9fd3a",
      dailyRoot: "e69ba0ae132466af7a0cd42d48db075b8d66bfade01c78d308d81dab802c3b47",
    },
  },

  // Partner shops on the map (kg = all brands, this month)
  shops: [
    { name: "Jamal Store",          thana: "Mohammadpur", lat: 23.7662, lng: 90.3571, fill: 80, kg: 96 },
    { name: "Bismillah Store",      thana: "Mohammadpur", lat: 23.7631, lng: 90.3602, fill: 45, kg: 71 },
    { name: "Ma Babar Doa Store",   thana: "Mohammadpur", lat: 23.7598, lng: 90.3589, fill: 62, kg: 84 },
    { name: "Rahman General Store", thana: "Mohammadpur", lat: 23.7685, lng: 90.3628, fill: 30, kg: 52 },
    { name: "Shapla Store",         thana: "Mohammadpur", lat: 23.7617, lng: 90.3544, fill: 91, kg: 118 },
    { name: "New Bhai Bhai Store",  thana: "Dhanmondi",   lat: 23.7469, lng: 90.3738, fill: 55, kg: 66 },
    { name: "Nabil Mudi Dokan",     thana: "Dhanmondi",   lat: 23.7438, lng: 90.3771, fill: 20, kg: 41 },
    { name: "Ruposhi Store",        thana: "Dhanmondi",   lat: 23.7502, lng: 90.3795, fill: 74, kg: 88 },
    { name: "Al-Amin Store",        thana: "Dhanmondi",   lat: 23.7451, lng: 90.3812, fill: 38, kg: 57 },
    { name: "Kona Store",           thana: "Dhanmondi",   lat: 23.7487, lng: 90.3702, fill: 66, kg: 79 },
  ],
} as const;
