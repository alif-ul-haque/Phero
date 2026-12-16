import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./en.json";
import bn from "./bn.json";
import type { AgentLabelKey } from "@/lib/agent";

// Compile-time check: every agent step and reason code has an English and a Bangla label.
// A missing key makes `npm run typecheck` fail and names the key.
type Labels = Record<AgentLabelKey, string>;
export const agentLabels: { en: Labels; bn: Labels } = { en, bn };

const saved = typeof localStorage !== "undefined" ? localStorage.getItem("phero.lang") : null;

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, bn: { translation: bn } },
  lng: saved === "bn" ? "bn" : "en",
  fallbackLng: "en",
  keySeparator: false, // keys are flat, e.g. "shop.title"
  interpolation: { escapeValue: false }, // React already escapes
});

function syncHtmlLang(lng: string) {
  document.documentElement.lang = lng;
  document.title = i18n.t("app.title", { lng });
  localStorage.setItem("phero.lang", lng);
}
syncHtmlLang(i18n.language);
i18n.on("languageChanged", syncHtmlLang);

export default i18n;
