import { useSyncExternalStore } from "react";
import * as db from "@/api/local/db";

/* The Round-1 store hook. Since FE-01 the data and its rules live in src/api/local/db.ts, the
   same module that LocalApi (the PheroApi port's local adapter) uses, so both always agree.
   Screens move from useStore() to the port one area at a time (shop → admin → brand); when the
   last one has moved, this file goes. */

export type { NewDropoff, NewShop } from "@/api/port";
export type { StoreState } from "@/api/local/db";

const actions = {
  shopById: db.shopById,
  shopByPhone: db.shopByPhone,
  collectorByPhone: db.collectorByPhone,
  registerShop: db.registerShop,
  setShopStatus: db.setShopStatus,
  addCollector: db.addCollector,
  addDropoff: db.addDropoff,
  reviewDropoff: db.reviewDropoff,
  bookPickup: db.bookPickup,
  markPickupDone: db.markPickupDone,
  createBrand: db.createBrand,
  createShareLink: db.createShareLink,
  revokeShareLink: db.revokeShareLink,
  resetData: db.resetData,
};

/** Kept so App.tsx does not change; the store no longer needs a React context. */
export function StoreProvider({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}

export function useStore() {
  const state = useSyncExternalStore(db.subscribe, db.getState);
  return { ...state, ...actions };
}
