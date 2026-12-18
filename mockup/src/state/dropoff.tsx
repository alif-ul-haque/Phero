import { createContext, useContext, useState } from "react";
import type { Photo, Reward } from "@/api";
import { uuid } from "@/lib/hash";

/* The drop-off the shopkeeper is recording right now. It stays when they look at another page. */

export interface Draft {
  key: string; // sent with the drop-off, so that a double tap does not pay twice
  phone: string;
  name: string; // only for a collector we have not seen before
  bkash: string;
  mat: Photo | null;
  scale: Photo | null;
  allOnMat: boolean;
  kg: string;
  reward: Reward;
}

const empty = (): Draft => ({ key: uuid(), phone: "", name: "", bkash: "", mat: null, scale: null, allOnMat: false, kg: "", reward: "bkash" });

interface DropoffCtx {
  draft: Draft;
  update: (patch: Partial<Draft>) => void;
  reset: () => void;
}

const Ctx = createContext<DropoffCtx | null>(null);

export function DropoffProvider({ children }: { children: React.ReactNode }) {
  const [draft, setDraft] = useState<Draft>(empty);
  const value: DropoffCtx = {
    draft,
    update: (patch) => setDraft((d) => ({ ...d, ...patch })),
    reset: () => setDraft(empty()),
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useDropoff() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useDropoff must be used inside <DropoffProvider>");
  return ctx;
}
