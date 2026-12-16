/* LocalApi: the PheroApi port on top of the Round-1 in-browser store (VITE_DATA_MODE=local).
   Same rules as the Round-1 mockup: the OTP is shown in an on-screen SMS, brand and admin
   accounts are checked against this device's data, and every change is saved in localStorage.
   Nothing here talks to a server, so it keeps working with no network (D-010). */
import { DATA } from "@/data/sample";
import { ADMIN } from "@/data/seed";
import { checksFor, decide } from "@/lib/dropoff";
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
      async submit(c, options) {
        const shop = db.shopById(c.shopId);
        if (!shop) throw new ApiError("NOT_FOUND", "This shop was not found.", 404);
        if (shop.status !== "approved") throw new ApiError("SHOP_NOT_APPROVED", "The shop is waiting for approval.", 403);
        const collector = db.collectorByPhone(c.collectorPhone);
        if (!collector) throw new ApiError("NOT_FOUND", "Register the collector first.", 404);
        // Round-1 rules (lib/dropoff.ts). The sample scale photo reads 2.79 kg; for a camera
        // photo the reading is taken as the typed weight.
        const kg = c.kg;
        const ocr = c.scale.sample ? DATA.dropoff.ocrKg : kg;
        const gpsM = DATA.dropoff.gpsMeters;
        const d = decide({ kg, ocr, photoKey: c.mat.key, collectorPhone: collector.phone }, db.getState().dropoffs);
        const paid = d.status === "paid";
        const rec = await db.addDropoff({
          at: c.capturedAt,
          shopId: shop.id,
          shopName: shop.name,
          collectorPhone: collector.phone,
          collectorName: collector.name,
          kg,
          ocr,
          status: d.status,
          reason: d.reason,
          dupOf: d.dupOf?.id,
          tk: paid ? Math.round(kg * DATA.rates.pickerPerKg) : 0,
          commission: paid ? kg * DATA.rates.shopPerKg : 0,
          reward: c.reward,
          payRef: paid ? `SIM-${randomToken(3).toUpperCase()}` : "—",
          photoKey: c.mat.key,
          photoVariant: c.mat.variant,
          gps: `${shop.lat.toFixed(5)}, ${shop.lng.toFixed(5)} · ${gpsM} m from shop`,
          checks: checksFor(d, kg, ocr, gpsM),
        });
        options?.onProgress?.(1);
        return { id: rec.id };
      },
      watch(id, onEvent) {
        // Replays the Round-1 steps, one every 430 ms; a held or rejected drop-off stops at the
        // fraud check, which is flagged. The outcome was already decided by submit().
        const rec = db.getState().dropoffs.find((d) => d.id === id);
        if (!rec) {
          onEvent({ type: "done", status: "rejected" });
          return () => {};
        }
        const steps = ["intake", "detect", "brands", "reconcile", "fraud", "pay", "ledger"];
        const ok = rec.status === "paid";
        const last = ok ? steps.length : steps.indexOf("fraud") + 1;
        const timers: number[] = [];
        onEvent({ type: "plan", nodes: steps });
        steps.slice(0, last).forEach((node, i) =>
          timers.push(window.setTimeout(() => onEvent({ type: "step", node, ok: ok || node !== "fraud" }), (i + 1) * 430)),
        );
        timers.push(
          window.setTimeout(() => {
            onEvent({ type: "decision", status: rec.status, reasons: [] });
            if (ok) onEvent({ type: "payout", amountBdt: rec.tk });
            onEvent({ type: "done", status: rec.status });
          }, last * 430), // right after the last step, as Round 1 (the screen then waits 600 ms)
        );
        return () => timers.forEach(clearTimeout);
      },
    },

    reviews: {
      queue: async () => db.getState().dropoffs.filter((d) => d.status === "held"),
      async decide(id, decision) {
        // The Round-1 store keeps no note; the API records it with the decision
        db.reviewDropoff(id, decision === "approve");
      },
    },

    ledger: {
      async verify() {
        // Each entry's prev_hash must equal the hash of the entry before it
        const sorted = [...db.getState().dropoffs].sort((a, b) => a.seq - b.seq);
        const broken = sorted.find((e, i) => i > 0 && sorted[i - 1].seq === e.seq - 1 && sorted[i - 1].hash !== e.prev);
        const last = sorted[sorted.length - 1];
        return { ok: !broken, checked: sorted.length, brokenAt: broken?.seq, latestSeq: last?.seq, latestHash: last?.hash };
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
