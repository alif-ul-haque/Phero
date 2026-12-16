/* Turns an ApiError into a sentence for the screen, in the current language (CLAUDE.md: errors
   show the problem code in plain words). Screens pass their own keys for the codes they expect. */
import type { TFunction } from "i18next";
import { ApiError } from "./port";

type T = TFunction;

const COMMON: Record<string, string> = {
  NETWORK_ERROR: "err.network",
  SHOP_NOT_APPROVED: "err.shopNotApproved",
  NOT_IMPLEMENTED: "err.notYet",
};

export const errorCode = (e: unknown): string => (e instanceof ApiError ? e.code : "UNKNOWN");

export function errorText(t: T, e: unknown, keys: Record<string, string> = {}): string {
  const code = errorCode(e);
  const key = keys[code] ?? COMMON[code];
  return key ? t(key) : t("err.generic", { code });
}
