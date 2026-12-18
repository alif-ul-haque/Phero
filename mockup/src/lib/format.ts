import { useTranslation } from "react-i18next";

const BN_DIGITS = "০১২৩৪৫৬৭৮৯";

export function toBanglaDigits(v: string | number) {
  return String(v).replace(/[0-9]/g, (d) => BN_DIGITS[Number(d)]);
}

/** Plain English number formatting (B2B screens are English only). */
export function fmt(v: number, dp = 0) {
  return v.toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp });
}

/** Number helpers that follow the current language (Bangla digits and ৳ in bn). */
export function useFormat() {
  const { i18n } = useTranslation();
  const bn = i18n.language === "bn";
  const digits = (v: string | number) => (bn ? toBanglaDigits(v) : String(v));
  const num = (v: number, dp = 0) => digits(fmt(v, dp));
  const taka = (v: number, dp = 0) => (bn ? "৳" : "Tk ") + num(v, dp);
  return { bn, digits, num, taka };
}

/** A weight for the brand pages: kilograms, or tonnes from 1,000 kg. */
export function weight(kg: number | string) {
  const v = Number(kg);
  return v >= 1000 ? `${fmt(v / 1000, 2)} t` : `${fmt(v, 1)} kg`;
}
