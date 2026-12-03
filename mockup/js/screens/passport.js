/* Picker Passport: a picker's verified income record (sample data). */
(function (P) {
  const D = window.PHERO_DATA;

  P.addText({
    en: {
      "pp.eyebrow": "Picker Passport",
      "pp.verified": "Verified collector since {date}",
      "pp.last30": "Last 30 days",
      "pp.earned": "Earned", "pp.collected": "Collected", "pp.days": "Active days",
      "pp.chart": "Income per day",
      "pp.today": "Today", "pp.max": "max",
      "pp.before": "Before Phero, sachets and polythene earned her Tk 0. This is new income on top of her usual Tk 300–800 a day.",
      "pp.recent": "Recent drop-offs",
      "pp.paid": "Paid",
      "pp.shops": "Shops she uses",
      "pp.visits": "{n} drop-offs",
      "pp.proof": "Every entry is backed by photos, GPS and a hash in the Phero ledger, so an NGO or a microfinance lender can trust it.",
      "pp.share": "Share with an NGO (with her consent)",
      "pp.shared": "✓ Share link created (mockup): valid for 7 days, read-only",
      "pp.privacy": "Privacy: we keep her phone number and payouts only. Never her NID, never her face.",
    },
    bn: {
      "pp.eyebrow": "পিকার পাসপোর্ট",
      "pp.verified": "{date} থেকে যাচাইকৃত সংগ্রাহক",
      "pp.last30": "গত ৩০ দিন",
      "pp.earned": "আয়", "pp.collected": "সংগ্রহ", "pp.days": "সক্রিয় দিন",
      "pp.chart": "দৈনিক আয়",
      "pp.today": "আজ", "pp.max": "সর্বোচ্চ",
      "pp.before": "ফেরোর আগে স্যাশে আর পলিথিন থেকে তাঁর আয় ছিল ৳০। এটি তাঁর দৈনিক ৳৩০০–৮০০ আয়ের বাইরে নতুন আয়।",
      "pp.recent": "সাম্প্রতিক জমা",
      "pp.paid": "পরিশোধিত",
      "pp.shops": "যেসব দোকানে জমা দেন",
      "pp.visits": "{n}টি জমা",
      "pp.proof": "প্রতিটি এন্ট্রির পেছনে আছে ছবি, জিপিএস ও ফেরো লেজারের হ্যাশ, তাই এনজিও বা ক্ষুদ্রঋণ প্রতিষ্ঠান এটি বিশ্বাস করতে পারে।",
      "pp.share": "এনজিওর সাথে শেয়ার করুন (তাঁর সম্মতিতে)",
      "pp.shared": "✓ শেয়ার লিংক তৈরি হয়েছে (মকআপ): ৭ দিন বৈধ, শুধু দেখা যাবে",
      "pp.privacy": "গোপনীয়তা: শুধু ফোন নম্বর ও পেমেন্ট রাখা হয়। কখনো এনআইডি নয়, কখনো মুখের ছবি নয়।",
    },
  });

  P.screen("passport", {
    frame: "phone", nav: "passport", title: "Picker Passport",
    render() {
      const { t, num, taka } = P;
      const pp = D.passport;
      const name = P.lang === "bn" ? D.picker.nameBn : D.picker.name;
      const income = pp.dailyKg.map((kg) => Math.round(kg * D.rates.pickerPerKg));
      const totalTk = income.reduce((s, x) => s + x, 0);
      const totalKg = pp.dailyKg.reduce((s, x) => s + x, 0);
      const active = pp.dailyKg.filter((x) => x > 0).length;
      const max = Math.max(...income);
      const start = new Date(pp.startDate);
      const day = (i) => {
        const d = new Date(start);
        d.setDate(d.getDate() + i);
        return d.toLocaleDateString(P.lang === "bn" ? "bn-BD" : "en-GB", { day: "numeric", month: "short" });
      };

      return `
      <div class="phone">
        <div class="pp-head">
          <div class="avatar">${name.slice(0, 1)}</div>
          <div class="grow">
            <div class="eyebrow">${t("pp.eyebrow")}</div>
            <h1 class="pp-name">${name}</h1>
            <small>${D.picker.phone} · ${t("pp.verified", { date: P.lang === "bn" ? "১৪ অক্টোবর ২০২৬" : pp.since })}</small>
          </div>
          <span class="pill pill--ok">✓</span>
        </div>

        <div class="pp-stats">
          <div><small>${t("pp.earned")}</small><b>${taka(totalTk)}</b></div>
          <div><small>${t("pp.collected")}</small><b>${num(totalKg, 1)} kg</b></div>
          <div><small>${t("pp.days")}</small><b>${P.digits(active)}/${P.digits(30)}</b></div>
        </div>
        <p class="muted" style="font-size:.8rem;margin:6px 0 0">${t("pp.last30")}</p>

        <div class="pp-chart-wrap">
          <div class="card-title" style="margin-bottom:6px"><h2 style="font-size:.95rem">${t("pp.chart")}</h2><small>${t("pp.max")} ${taka(max)}</small></div>
          <div class="pp-chart" role="img" aria-label="${t("pp.chart")}">
            ${income.map((v, i) => `<div class="pp-bar ${i === income.length - 1 ? "today" : ""} ${v === 0 ? "zero" : ""}"
              style="height:${v ? Math.max(6, (v / max) * 100) : 2}%" title="${day(i)}: ${taka(v)}"></div>`).join("")}
          </div>
          <div class="row between" style="font-size:.74rem;color:var(--muted);margin-top:4px">
            <span>${day(0)}</span><span>${t("pp.today")} · ${day(29)}</span>
          </div>
        </div>
        <p class="pp-note">${t("pp.before")}</p>

        <h2 class="pp-h">${t("pp.recent")}</h2>
        <ul class="pp-list">
          ${pp.recent.map((r) => `
            <li>
              <div><strong>${r.shop}</strong><small>${r.date} · ${num(r.kg, 1)} kg</small></div>
              <div class="num"><b>${taka(r.tk)}</b><small class="pill pill--ok">${t("pp.paid")}</small></div>
            </li>`).join("")}
        </ul>

        <h2 class="pp-h">${t("pp.shops")}</h2>
        <div class="chips">
          ${pp.shops.map((s) => `<span class="chip">🏪 ${s.name} <b>${t("pp.visits", { n: P.digits(s.visits) })}</b></span>`).join("")}
        </div>

        <div class="pp-proof">
          <p>${t("pp.proof")}</p>
          <button class="btn btn--primary btn--block" type="button" id="btnShare">${t("pp.share")}</button>
          <p class="hint ok" id="shareMsg" hidden>${t("pp.shared")}</p>
        </div>
        <p class="fineprint">${t("pp.privacy")}</p>
      </div>`;
    },
    after(root) {
      root.querySelector("#btnShare").addEventListener("click", () => {
        root.querySelector("#shareMsg").hidden = false;
      });
    },
  });
})(window.Phero);
