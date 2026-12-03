/* Phero mockup — shared helpers: translations, number formatting, screen registry.
   Static mockup only: no network calls, all data is sample data from data.js. */
window.Phero = (function () {
  const dict = { en: {}, bn: {} };
  const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
  let lang = localStorage.getItem("phero.lang") === "bn" ? "bn" : "en";

  function addText(obj) {
    Object.assign(dict.en, obj.en || {});
    Object.assign(dict.bn, obj.bn || {});
  }

  // t("key", { name: "Rokeya" }) -> translated string with {name} filled in
  function t(key, vars) {
    let s = dict[lang][key] ?? dict.en[key] ?? key;
    if (vars) s = s.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? ""));
    return s;
  }

  function digits(v) {
    const s = String(v);
    return lang === "bn" ? s.replace(/[0-9]/g, (d) => BN_DIGITS[d]) : s;
  }

  function num(v, dp = 0) {
    return digits(Number(v).toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp }));
  }

  function taka(v, dp = 0) {
    return (lang === "bn" ? "৳" : "Tk ") + num(v, dp);
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  const screens = {};
  function screen(name, def) {
    screens[name] = def;
  }

  function setLang(l) {
    lang = l === "bn" ? "bn" : "en";
    localStorage.setItem("phero.lang", lang);
    document.documentElement.lang = lang;
  }
  document.documentElement.lang = lang;

  function go(route) {
    location.hash = "#/" + route;
  }

  return {
    t, digits, num, taka, esc, addText, screens, screen, setLang, go,
    state: {},
    get lang() { return lang; },
  };
})();
