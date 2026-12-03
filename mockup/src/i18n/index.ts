import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./en.json";
import bn from "./bn.json";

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
