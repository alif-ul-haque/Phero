/* LocalApi: the PheroApi port on top of the Round-1 in-browser store (VITE_DATA_MODE=local).
   Same rules as the Round-1 mockup: the OTP is shown in an on-screen SMS, brand and admin
   accounts are checked against this device's data, and every change is saved in localStorage.
   Nothing here talks to a server, so it keeps working with no network (D-010). */
import { ADMIN } from "@/data/seed";
import { otpCode, randomToken } from "@/lib/hash";
import { ApiError, type PheroApi } from "../port";
import * as db from "./db";

export function createLocalApi(): PheroApi {
  db.getState(); // load (and on a first visit save) the pilot data at startup, as Round 1 did
  return {
    mode: "local",
    subscribe: db.subscribe,

    auth: {
      async requestOtp(phone) {
        const shop = db.shopByPhone(phone);
        if (!shop) throw new ApiError("SHOP_NOT_FOUND", "No shop is registered with this phone number.", 404);
        if (shop.status === "rejected") throw new ApiError("SHOP_REJECTED", "This shop's application was rejected.", 403);
        return { challengeId: randomToken(12), expiresInS: 300, simulatedCode: otpCode() };
      },
      async verifyOtp(phone, code, challenge) {
        if (code.trim() !== challenge.simulatedCode) throw new ApiError("OTP_INVALID", "The code is not correct.", 401);
        const shop = db.shopByPhone(phone);
        if (!shop) throw new ApiError("SHOP_NOT_FOUND", "No shop is registered with this phone number.", 404);
        return { role: "shopkeeper", id: shop.id, name: shop.name };
      },
      async login(email, password) {
        const em = email.trim().toLowerCase();
        if (em === ADMIN.email && password === ADMIN.password) return { role: "admin", id: ADMIN.id, name: ADMIN.name };
        const b = db.getState().brands.find((x) => x.email.toLowerCase() === em && x.password === password);
        if (b) return { role: "brand", id: b.id, name: b.company };
        throw new ApiError("INVALID_CREDENTIALS", "Email or password is not correct.", 401);
      },
    },

    shops: {
      async register(input) {
        if (db.shopByPhone(input.phone)) throw new ApiError("CONFLICT", "A shop with this phone number already exists.", 409);
        return db.registerShop(input);
      },
      get: async (id) => db.shopById(id),
      findByPhone: async (phone) => db.shopByPhone(phone),
      list: async () => db.getState().shops,
      async decide(id, decision) {
        db.setShopStatus(id, decision === "approve" ? "approved" : "rejected");
      },
    },

    collectors: {
      list: async () => db.getState().collectors,
      findByPhone: async (phone) => db.collectorByPhone(phone),
      async register(input) {
        const c = { ...input, since: db.collectorByPhone(input.phone)?.since ?? new Date().toISOString() };
        db.addCollector(c);
        return c;
      },
    },

    dropoffs: {
      list: async () => db.getState().dropoffs,
      get: async (id) => db.getState().dropoffs.find((d) => d.id === id),
      submit: (input) => db.addDropoff(input),
    },

    reviews: {
      queue: async () => db.getState().dropoffs.filter((d) => d.status === "held"),
      async decide(id, decision) {
        db.reviewDropoff(id, decision === "approve");
      },
    },

    brands: {
      list: async () => db.getState().brands,
      async create(input) {
        const email = input.email.trim().toLowerCase();
        if (db.getState().brands.some((b) => b.email.toLowerCase() === email))
          throw new ApiError("CONFLICT", "An account with this email already exists.", 409);
        return db.createBrand({ ...input, email });
      },
    },

    shareLinks: {
      list: async (brandId) => db.getState().shareLinks.filter((l) => l.brandId === brandId),
      get: async (token) => db.getState().shareLinks.find((l) => l.token === token),
      create: async (brandId) => db.createShareLink(brandId),
      async revoke(token) {
        db.revokeShareLink(token);
      },
    },

    pickups: {
      async book(shopId) {
        db.bookPickup(shopId);
      },
      async complete(shopId) {
        db.markPickupDone(shopId);
      },
    },

    async resetDemoData() {
      db.resetData();
    },
  };
}
