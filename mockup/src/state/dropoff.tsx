import { createContext, useContext, useState } from "react";
import { DATA } from "@/data/sample";

/* The drop-off the shopkeeper is recording, shared by the shop screens.
   "sample" means the built-in illustration; otherwise it is a local object URL
   for a photo the user picked (it never leaves the browser). */

export type Photo = null | "sample" | string;
export type Reward = "bkash" | "discount";
export type Outcome = "paid" | "held" | "blocked";

export interface Draft {
  phone: string;
  mat: Photo;
  scale: Photo;
  kg: string;
  reward: Reward;
  resubmit: boolean; // fraud demo: the same photo is sent again
}

const emptyDraft = (): Draft => ({
  phone: DATA.picker.phoneFull,
  mat: null,
  scale: null,
  kg: "",
  reward: "bkash",
  resubmit: false,
});

interface DropoffCtx {
  draft: Draft;
  update: (patch: Partial<Draft>) => void;
  reset: () => void;
  kg: number;
  ocrKg: number;
  outcome: Outcome;
}

const Ctx = createContext<DropoffCtx | null>(null);

export function DropoffProvider({ children }: { children: React.ReactNode }) {
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const kg = parseFloat(draft.kg) || 0;
  // The sample scale photo reads 2.79 kg; for a user's own photo the mockup assumes it matches.
  const ocrKg = draft.scale === "sample" ? DATA.dropoff.ocrKg : kg;

  let outcome: Outcome = "paid";
  if (draft.resubmit) outcome = "blocked";
  else if (kg > DATA.rates.dailyCapKg) outcome = "held";
  else if (ocrKg > 0 && Math.abs(kg - ocrKg) / ocrKg > 0.05) outcome = "held";

  const value: DropoffCtx = {
    draft,
    update: (patch) => setDraft((d) => ({ ...d, ...patch })),
    reset: () => setDraft(emptyDraft()),
    kg,
    ocrKg,
    outcome,
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useDropoff() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useDropoff must be used inside <DropoffProvider>");
  return ctx;
}
