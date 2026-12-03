import { DATA, type EprCategory } from "@/data/sample";

const C = DATA.company;

export const CAT_COLORS: Record<EprCategory, string> = {
  Flexible: "#0f7b5f",
  Rigid: "#2f7fd8",
  "Single-use": "#b0367a",
};

/** Share of the EPR year gone by: 13 Aug 2026 → 3 Dec 2026. */
export const YEAR_ELAPSED = 30.7;

export const targetT = (c: { placedT: number }) => (c.placedT * C.targetPct) / 100;
export const pctOfTarget = (c: { placedT: number; collectedT: number }) => (c.collectedT / targetT(c)) * 100;
export const totalCollected = () => C.categories.reduce((s, c) => s + c.collectedT, 0);
