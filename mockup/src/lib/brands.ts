/** Names and colours of the brands that the AI can name, plus the first brands of the seed. */
const BRANDS: Record<string, [en: string, bn: string, colour: string]> = {
  bombay_sweets: ["Bombay Sweets", "বোম্বে সুইটস", "#15803d"],
  detos: ["Detos", "ডেটোস", "#b91c1c"],
  kurkure: ["Kurkure", "কুরকুরে", "#c2410c"],
  kurmure: ["Kurmure", "কুড়মুড়ে", "#a21caf"],
  lays: ["Lay's", "লেইস", "#ca8a04"],
  olympic: ["Olympic", "অলিম্পিক", "#1e40af"],
  pran: ["Pran", "প্রাণ", "#ea580c"],
  ruchi: ["Ruchi", "রুচি", "#4d7c0f"],
  sunsilk: ["Sunsilk", "সানসিল্ক", "#0f766e"],
  lux: ["Lux", "লাক্স", "#be185d"],
  rin: ["Rin", "রিন", "#1d4ed8"],
  wheel: ["Wheel", "হুইল", "#047857"],
  lifebuoy: ["Lifebuoy", "লাইফবয়", "#dc2626"],
  surf_excel: ["Surf Excel", "সার্ফ এক্সেল", "#2563eb"],
  aci: ["ACI Pure", "এসিআই পিওর", "#7c3aed"],
  fresh: ["Fresh", "ফ্রেশ", "#0284c7"],
  radhuni: ["Radhuni", "রাঁধুনী", "#b45309"],
};

export const UNKNOWN_COLOUR = "#9aa5a0";

export function brandName(key: string, bn = false) {
  const b = BRANDS[key];
  return b ? b[bn ? 1 : 0] : key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}
export const brandColour = (key: string | null | undefined) => (key && BRANDS[key]?.[2]) || UNKNOWN_COLOUR;
