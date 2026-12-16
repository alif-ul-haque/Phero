/* Sample batches for the auditor view. The hashes chain: each prev = the hash before it. */
import type { CheckState } from "@/components/Checks";

export type BatchStatus = "paid" | "held" | "rejected";
export type CustodyState = "done" | "now" | "next";

export interface Batch {
  id: string;
  time: string;
  shop: string;
  picker: string;
  kg: number;
  ocr: number;
  status: BatchStatus;
  gps: string;
  tk: number;
  ref: string;
  seq: number;
  prev: string;
  hash: string;
  checks: [CheckState, string][];
  custody: [CustodyState, string, string][];
}

export const BATCHES: Batch[] = [
  {
    id: "D-1043", time: "3 Dec 11:46", shop: "Jamal Store", picker: "Rokeya", kg: 2.8, ocr: 2.79, status: "paid",
    gps: "23.76626, 90.35702 · 12 m from shop", tk: 34, ref: "SIM-8F3A21", seq: 24881,
    prev: "a195aee89619080097c92570d9f20057900d6fe648052a7b8b2940d01eaa7160",
    hash: "10d3985d60cdf11077d240d08bc514e576de02c51948eedc8c15c8e340e9fd3a",
    checks: [
      ["ok", "New photo: nearest pHash distance 31 of 64"],
      ["ok", "GPS 12 m from the shop (limit 100 m)"],
      ["ok", "Scale photo 2.79 kg vs typed 2.80 kg (±5%)"],
      ["ok", "Daily cap 2.80 of 15 kg"],
      ["ok", "Anomaly score 0.12 (hold above 0.70)"],
    ],
    custody: [
      ["done", "3 Dec 11:46", "Dropped at Jamal Store, weighed and photographed"],
      ["done", "3 Dec 11:47", "Collector paid · ledger seq 24,881"],
      ["now", "In shop bin", "Bin S-014 is 80% full: pickup booked"],
      ["next", "4 Dec", "Van route R-07 → Recycler A (film) · Partner B (multilayer)"],
    ],
  },
  {
    id: "D-1042", time: "3 Dec 11:20", shop: "Shapla Store", picker: "Karim", kg: 1.95, ocr: 1.94, status: "paid",
    gps: "23.76168, 90.35447 · 8 m from shop", tk: 23, ref: "SIM-7C19E0", seq: 24880,
    prev: "2d829a6efa62b8d3ec6e3c6341184550ca361abee280b95a7a0732c01d25785d",
    hash: "a195aee89619080097c92570d9f20057900d6fe648052a7b8b2940d01eaa7160",
    checks: [
      ["ok", "New photo: nearest pHash distance 27 of 64"],
      ["ok", "GPS 8 m from the shop"],
      ["ok", "Scale photo 1.94 kg vs typed 1.95 kg"],
      ["ok", "Daily cap 1.95 of 15 kg"],
      ["ok", "Anomaly score 0.09"],
    ],
    custody: [
      ["done", "3 Dec 11:20", "Dropped at Shapla Store"],
      ["done", "3 Dec 11:21", "Collector paid · ledger seq 24,880"],
      ["now", "In shop bin", "Bin is 91% full: pickup due"],
    ],
  },
  {
    id: "D-1041", time: "3 Dec 10:58", shop: "Jamal Store", picker: "Shefali", kg: 25.0, ocr: 2.31, status: "held",
    gps: "23.76619, 90.35711 · 10 m from shop", tk: 0, ref: "—", seq: 24879,
    prev: "a407a3de6b86468269f69832fb7fe9be7458145d6ed5ae0ad6af1ed46a2e4bd0",
    hash: "2d829a6efa62b8d3ec6e3c6341184550ca361abee280b95a7a0732c01d25785d",
    checks: [
      ["ok", "New photo"],
      ["ok", "GPS 10 m from the shop"],
      ["bad", "Scale photo 2.31 kg vs typed 25.00 kg"],
      ["bad", "Over the daily cap of 15 kg"],
      ["warn", "Anomaly score 0.91"],
    ],
    custody: [
      ["done", "3 Dec 10:58", "Held for review: no payout, no EPR credit"],
      ["now", "Review queue", "Waiting for an admin decision"],
    ],
  },
  {
    id: "D-1040", time: "3 Dec 10:31", shop: "Bismillah Store", picker: "Hasan", kg: 2.1, ocr: 2.1, status: "rejected",
    gps: "23.76305, 90.36018 · 15 m from shop", tk: 0, ref: "—", seq: 24878,
    prev: "917fe806ac3f35077a613f345cbecb9af5b8ad455b25ef77d0c2f11b0c83c479",
    hash: "a407a3de6b86468269f69832fb7fe9be7458145d6ed5ae0ad6af1ed46a2e4bd0",
    checks: [
      ["bad", "Duplicate photo: pHash distance 2 to D-0987"],
      ["ok", "GPS 15 m from the shop"],
      ["ok", "Scale photo matches typed weight"],
    ],
    custody: [["done", "3 Dec 10:31", "Auto-rejected: duplicate photo. Shop asked for a new photo."]],
  },
];
