/* Home: what Phero is, the 5-step flow, and links into each role's screens. */
(function (P) {
  P.addText({
    en: {
      "home.eyebrow": "Aethermind 2026 · FMCG & Retail · SDG 12.5",
      "home.title": "Turn the corner shop into a plastic-collection point that brands pay for.",
      "home.lead": "Pickers and households bring sachets and polythene to a mudi shop. AI agents check the photo, recognise the brands, pay the collector by bKash and log every kilogram as audit-ready EPR evidence.",
      "home.ctaShop": "Try a drop-off",
      "home.ctaArch": "See the architecture",
      "home.s1": "Since 13 Aug 2026, brands must collect", "home.s1b": "15%",
      "home.s2": "of Dhaka's plastic is recycled", "home.s2b": "37.2%",
      "home.s3": "a picker earns per day today", "home.s3b": "Tk 300–800",
      "home.flowTitle": "How it works",
      "home.f1": "Drop-off", "home.f1s": "Mat photo, scale photo, typed weight",
      "home.f2": "Verify", "home.f2s": "Type, count and brand from the photo",
      "home.f3": "Pay", "home.f3s": "bKash payout + Bangla SMS",
      "home.f4": "Move", "home.f4s": "Pickup van to recycler or energy recovery",
      "home.f5": "Prove", "home.f5s": "Hash-chained ledger → EPR report",
      "home.rolesTitle": "Open a screen",
      "role.shop": "Shop app", "role.shopP": "Jamal records Rokeya's drop-off and pays her in under a minute.",
      "role.passport": "Picker Passport", "role.passportP": "Rokeya's verified 30-day income record.",
      "role.brand": "Brand dashboard", "role.brandP": "kg collected per EPR category against the 15% target.",
      "role.report": "EPR report", "role.reportP": "The auditor-ready report a brand or PRO files.",
      "role.audit": "Auditor view", "role.auditP": "Any batch: photos, GPS, hashes and chain of custody.",
    },
    bn: {
      "home.eyebrow": "এথারমাইন্ড ২০২৬ · এফএমসিজি ও খুচরা · এসডিজি ১২.৫",
      "home.title": "পাড়ার মুদি দোকানকে বানান প্লাস্টিক সংগ্রহ কেন্দ্র — খরচ দেবে ব্র্যান্ড।",
      "home.lead": "পিকার ও পরিবারগুলো স্যাশে আর পলিথিন মুদি দোকানে নিয়ে আসে। এআই এজেন্টরা ছবি যাচাই করে, ব্র্যান্ড চেনে, বিকাশে টাকা পাঠায় এবং প্রতিটি কেজি ইপিআর প্রমাণ হিসেবে লিখে রাখে।",
      "home.ctaShop": "একটি জমা করে দেখুন",
      "home.ctaArch": "আর্কিটেকচার দেখুন",
      "home.s1": "১৩ আগস্ট ২০২৬ থেকে ব্র্যান্ডকে সংগ্রহ করতে হবে", "home.s1b": "১৫%",
      "home.s2": "ঢাকার প্লাস্টিক রিসাইকেল হয়", "home.s2b": "৩৭.২%",
      "home.s3": "একজন পিকারের এখনকার দৈনিক আয়", "home.s3b": "৳৩০০–৮০০",
      "home.flowTitle": "যেভাবে কাজ করে",
      "home.f1": "জমা", "home.f1s": "ম্যাটের ছবি, পাল্লার ছবি, ওজন",
      "home.f2": "যাচাই", "home.f2s": "ছবি থেকে ধরন, সংখ্যা ও ব্র্যান্ড",
      "home.f3": "পেমেন্ট", "home.f3s": "বিকাশে টাকা + বাংলা এসএমএস",
      "home.f4": "পরিবহন", "home.f4s": "ভ্যানে রিসাইকেলার বা এনার্জি রিকভারিতে",
      "home.f5": "প্রমাণ", "home.f5s": "হ্যাশ-চেইন লেজার → ইপিআর রিপোর্ট",
      "home.rolesTitle": "একটি স্ক্রিন খুলুন",
      "role.shop": "দোকান অ্যাপ", "role.shopP": "জামাল রোকেয়ার জমা নেন, এক মিনিটের মধ্যে টাকা পৌঁছে যায়।",
      "role.passport": "পিকার পাসপোর্ট", "role.passportP": "রোকেয়ার যাচাইকৃত ৩০ দিনের আয়ের রেকর্ড।",
      "role.brand": "ব্র্যান্ড ড্যাশবোর্ড", "role.brandP": "ইপিআর ক্যাটাগরি অনুযায়ী ১৫% লক্ষ্যের বিপরীতে সংগ্রহ।",
      "role.report": "ইপিআর রিপোর্ট", "role.reportP": "ব্র্যান্ড বা পিআরও যে রিপোর্ট জমা দেয়।",
      "role.audit": "অডিটর ভিউ", "role.auditP": "যেকোনো ব্যাচ: ছবি, জিপিএস, হ্যাশ ও হস্তান্তরের রেকর্ড।",
    },
  });

  const ROLES = [
    { route: "shop", icon: "🏪" },
    { route: "passport", icon: "🪪" },
    { route: "brand", icon: "📊" },
    { route: "report", icon: "📄" },
    { route: "audit", icon: "🔍" },
  ];

  P.screen("home", {
    title: "Phero",
    render() {
      const { t } = P;
      const roles = ROLES.filter((r) => P.screens[r.route]);
      return `
      <section class="hero">
        <div>
          <div class="eyebrow">${t("home.eyebrow")}</div>
          <h1>${t("home.title")}</h1>
          <p class="lead">${t("home.lead")}</p>
          <div class="cta">
            <a class="btn btn--primary" href="#/shop">${t("home.ctaShop")} →</a>
            <a class="btn btn--ghost" href="https://github.com/alif-ul-haque/Phero/blob/main/docs/architecture.svg" target="_blank" rel="noopener">${t("home.ctaArch")}</a>
          </div>
        </div>
        <div class="stat-strip">
          <div><b>${t("home.s1b")}</b><small>${t("home.s1")}</small></div>
          <div><b>${t("home.s2b")}</b><small>${t("home.s2")}</small></div>
          <div><b>${t("home.s3b")}</b><small>${t("home.s3")}</small></div>
        </div>
      </section>

      <h2 class="section-title">${t("home.flowTitle")}</h2>
      <div class="flow">
        ${[1, 2, 3, 4, 5].map((i) => `<div><b>${P.digits(i)}. ${t("home.f" + i)}</b><small>${t("home.f" + i + "s")}</small></div>`).join("")}
      </div>

      <h2 class="section-title">${t("home.rolesTitle")}</h2>
      <div class="roles">
        ${roles.map((r) => `
          <a class="card role" href="#/${r.route}">
            <div class="ico">${r.icon}</div>
            <h3>${t("role." + r.route)}</h3>
            <p>${t("role." + r.route + "P")}</p>
          </a>`).join("")}
      </div>`;
    },
  });
})(window.Phero);
