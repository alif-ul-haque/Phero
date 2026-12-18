import type { DetectorClass, EprCategory, PackType } from "@/api/port";

export const CLASSES: Record<DetectorClass, { en: string; bn: string; colour: string }> = {
  sachet_packet: { en: "Sachet / packet", bn: "স্যাশে / প্যাকেট", colour: "#0f7b5f" },
  polythene_film: { en: "Polythene film", bn: "পলিথিন", colour: "#6a5acd" },
  pet_bottle: { en: "PET bottle", bn: "পেট বোতল", colour: "#2f7fd8" },
  cup_container: { en: "Cup / container", bn: "কাপ / কন্টেইনার", colour: "#c26a1b" },
  straw_cutlery: { en: "Straw / cutlery", bn: "স্ট্র / চামচ", colour: "#b0367a" },
  other_hard: { en: "Other hard plastic", bn: "অন্যান্য শক্ত প্লাস্টিক", colour: "#64748b" },
};

export const CATEGORIES: Record<EprCategory, { en: string; bn: string; desc: string; colour: string }> = {
  flexible: { en: "Flexible", bn: "নমনীয়", desc: "Sachets, laminates, multilayer, film", colour: "#0f7b5f" },
  rigid: { en: "Rigid", bn: "শক্ত", desc: "Bottles, caps, tubs", colour: "#2f7fd8" },
  eps: { en: "EPS foam", bn: "ফোম", desc: "Expanded polystyrene", colour: "#c26a1b" },
  single_use: { en: "Single-use", bn: "একবার ব্যবহারের", desc: "Non-banned single-use items", colour: "#b0367a" },
  other: { en: "Other", bn: "অন্যান্য", desc: "Everything else", colour: "#64748b" },
};

export const PACKS: Record<PackType, string> = {
  mono_film: "Film",
  multilayer: "Multilayer",
  pet: "PET",
  rigid_other: "Hard plastic",
  other: "Other",
};

/** The EPR category of a bag that is mostly one kind of pack. */
export const CATEGORY_OF: Record<PackType, EprCategory> = { mono_film: "flexible", multilayer: "flexible", pet: "rigid", rigid_other: "rigid", other: "other" };

const START = Date.UTC(2026, 7, 13); // The guideline was gazetted on 13 Aug 2026.
const YEAR = 365.25 * 86_400_000;

/** Percent of the first EPR year that has passed. */
export const yearElapsed = (now = Date.now()) => Math.min(100, Math.max(0, ((now - START) / YEAR) * 100));
/** EPR year 1 is 2026–27. */
export const yearName = (n: number) => `${2025 + n}–${26 + n}`;
