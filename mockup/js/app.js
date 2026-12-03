/* Phero mockup — hash router, top navigation and language switch. */
(function (P) {
  P.addText({
    en: {
      "nav.home": "Home",
      "nav.shop": "Shop app",
      "nav.passport": "Picker Passport",
      "nav.brand": "Brand dashboard",
      "nav.report": "EPR report",
      "nav.audit": "Auditor",
      "lang.switch": "বাংলা",
      "banner": "Static Round 1 mockup · sample data only · no backend, no real payments",
      "foot": "Fictional brands, shops and people · MIT licence",
    },
    bn: {
      "nav.home": "হোম",
      "nav.shop": "দোকান অ্যাপ",
      "nav.passport": "পিকার পাসপোর্ট",
      "nav.brand": "ব্র্যান্ড ড্যাশবোর্ড",
      "nav.report": "ইপিআর রিপোর্ট",
      "nav.audit": "অডিটর",
      "lang.switch": "English",
      "banner": "রাউন্ড ১-এর স্ট্যাটিক মকআপ · শুধু নমুনা ডেটা · কোনো ব্যাকএন্ড বা আসল পেমেন্ট নেই",
      "foot": "ব্র্যান্ড, দোকান ও ব্যক্তি কাল্পনিক · এমআইটি লাইসেন্স",
    },
  });

  const NAV = ["home", "shop", "passport", "brand", "report", "audit"];
  const app = document.getElementById("app");
  const nav = document.getElementById("nav");
  const langBtn = document.getElementById("langBtn");
  let cleanup = null;

  function parse() {
    const [name, ...params] = location.hash.replace(/^#\/?/, "").split("/");
    return { name: name || "home", params };
  }

  function renderChrome(active) {
    nav.innerHTML = NAV.filter((r) => P.screens[r])
      .map((r) => `<a href="#/${r === "home" ? "" : r}" class="${r === active ? "active" : ""}">${P.t("nav." + r)}</a>`)
      .join("");
    langBtn.textContent = P.t("lang.switch");
    document.getElementById("mockBanner").textContent = P.t("banner");
    document.getElementById("footNote").textContent = P.t("foot");
  }

  function render() {
    if (cleanup) { cleanup(); cleanup = null; }
    const { name, params } = parse();
    const key = P.screens[name] ? name : "home";
    const s = P.screens[key];

    renderChrome(s.nav || key);
    app.className = "view" + (s.frame === "phone" ? " view--phone" : "") + (s.wide ? " view--wide" : "");
    app.innerHTML = s.render(params);
    const c = s.after && s.after(app, params);
    if (typeof c === "function") cleanup = c;

    document.title = (s.title && key !== "home" ? s.title + " · " : "") + "Phero mockup";
    window.scrollTo(0, 0);
  }

  langBtn.addEventListener("click", () => {
    P.setLang(P.lang === "bn" ? "en" : "bn");
    render();
  });
  window.addEventListener("hashchange", render);
  render();
})(window.Phero);
