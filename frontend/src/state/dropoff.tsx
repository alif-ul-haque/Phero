import { createContext, useContext, useState } from "react";
import { newIdempotencyKey } from "@/lib/capture";
import type { Reward } from "./types";

/* The drop-off the shopkeeper is recording right now. A photo is either one of the two
   built-in sample photos or a file from the camera; `key` identifies the image (its SHA-256
   for a real file), which is how a reused photo is caught. Files never leave the browser. */

export interface PhotoSel {
  src: string; // object URL, or "sample"
  key: string;
  variant: "A" | "B";
  /** The compressed camera photo that is uploaded in api mode */
  file?: Blob;
  exifTakenAt?: string;
}

export interface Draft {
  phone: string;
  name: string; // only for a collector we have not seen before
  bkash: string;
  mat: PhotoSel | null;
  scale: PhotoSel | null;
  kg: string;
  reward: Reward;
  /** Made when the form opens; the same key on a resubmit (FR-DROP-05) */
  key: string;
}

const empty = (): Draft => ({ phone: "", name: "", bkash: "", mat: null, scale: null, kg: "", reward: "bkash", key: newIdempotencyKey() });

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
