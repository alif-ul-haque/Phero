/* Shop app: new drop-off → processing → result (paid) / blocked (duplicate) / held (review).
   Everything below is a click-through mockup: the "agents" are a timed animation
   and the results are the sample drop-off from data.js. */
(function (P) {
  const D = window.PHERO_DATA;
  const A = window.PheroArt;

  P.addText({
    en: {
      "shop.shop": "Shop", "shop.online": "Online",
      "shop.title": "New drop-off",
      "shop.phone": "Picker's phone number",
      "shop.found": "Found: {name} · bKash ready",
      "shop.mat": "Photo of the items on the Phero mat",
      "shop.matHint": "Spread 30–60 items and shoot straight down",
      "shop.scale": "Photo of the scale display",
      "shop.scaleHint": "Weigh the whole bag first",
      "shop.take": "📷 Take photo", "shop.retake": "📷 Retake", "shop.sample": "Use sample photo",
      "shop.noPhoto": "No photo yet",
      "shop.kg": "Weight shown on the scale",
      "shop.kgHint": "You type the weight. The scale photo is only used to cross-check it.",
      "shop.gps": "Location OK: {m} m from the shop",
      "shop.reward": "Pay the collector by",
      "shop.bkash": "bKash", "shop.discount": "Shop discount",
      "shop.submit": "Check and pay",
      "shop.error": "Add both photos and the weight first.",
      "shop.tip": "Demo tip: type 25 to see a drop-off held for review.",

      "proc.title": "Checking the drop-off…",
      "proc.sub": "Our agents work through each step. Money moves only after the fraud check passes.",
      "proc.intake": "Photo quality and mat markers", "proc.intakeS": "Blur check, 4 corner markers found",
      "proc.detect": "Detecting plastic types", "proc.detectS": "Detector, 6 classes",
      "proc.brands": "Reading brands and the scale", "proc.brandsS": "Brand classifier + OCR fallback",
      "proc.reconcile": "Splitting the weight across brands", "proc.reconcileS": "Typed kg × brand share in the sample",
      "proc.fraud": "Fraud and integrity check", "proc.fraudS": "Duplicate photo, GPS, daily cap, anomaly score",
      "proc.pay": "Paying and sending the SMS", "proc.payS": "Payout adapter (simulated in the mockup)",
      "proc.ledger": "Writing to the ledger", "proc.ledgerS": "SHA-256, chained to the previous entry",

      "res.sent": "{amount} sent to {name}",
      "res.sentDiscount": "{amount} shop discount for {name}",
      "res.sentSub": "bKash · simulated payout (the bKash sandbox is wired in during the build) · ref {ref}",
      "res.discountSub": "Credited at {shop} · ref {ref}",
      "res.saw": "What the agents saw",
      "res.sawSub": "{n} items in the mat sample. The batch is billed by weight.",
      "res.ownPhoto": "Mockup: your photo was received; the detections shown are sample output.",
      "res.types": "Plastic types in the sample",
      "res.brands": "Brand share of this batch",
      "res.unattributed": "Unattributed (we never guess a brand)",
      "res.items": "{n} items",
      "res.weight": "Weight check",
      "res.typed": "Typed by the shop", "res.ocr": "Read from the scale photo", "res.within": "within ±5% ✓",
      "res.cats": "By EPR category",
      "res.checks": "Integrity checks",
      "res.c1": "New photo: no duplicate in the ledger",
      "res.c2": "GPS: {m} m from the shop",
      "res.c3": "Daily cap: {used} of {cap} kg used today",
      "res.c4": "Anomaly score {s}: normal for this shop",
      "res.money": "Money",
      "res.payout": "Collector ({rate}/kg)", "res.commission": "Shop commission ({rate}/kg)",
      "res.sms": "SMS sent to {name}",
      "res.smsMeta": "Bangla SMS · translation: “Phero: {kg} kg received. {amount} sent to your bKash. Income in the last 30 days: {month}.”",
      "res.ledger": "Ledger entry",
      "res.new": "New drop-off",
      "res.fraudDemo": "Fraud demo: submit the same photo again",
      "res.passport": "Open {name}'s Picker Passport",
      "res.audit": "See this batch in the auditor view",

      "blk.title": "Blocked: this photo was used before",
      "blk.sub": "It matches drop-off {id} from today at {time} (pHash distance 2 of 64). No money was sent.",
      "blk.retry": "Ask for a new photo: 1 of 2 tries left.",
      "blk.this": "This submission", "blk.prev": "{id} · {time}",
      "blk.why": "Why it was blocked",
      "blk.w1": "Perceptual hash matches an earlier mat photo",
      "blk.w2": "Same picker, same shop, 94 minutes apart",
      "blk.w3": "Auto-reject rule: duplicate photo → no payout, no ledger credit",
      "blk.new": "Take a new photo",

      "held.title": "Held for review",
      "held.sub": "No money moves until an admin checks this drop-off.",
      "held.why": "Why it was held",
      "held.w1": "Typed {typed} kg, but the scale photo reads {ocr} kg",
      "held.w2": "Above the daily cap of {cap} kg for one picker",
      "held.w3": "Anomaly score 0.91: far above this shop's normal kg per item",
      "held.next": "An admin approves or rejects it from the review queue. The picker gets an SMS either way.",
      "held.back": "Back to new drop-off",
    },
    bn: {
      "shop.shop": "দোকান", "shop.online": "অনলাইন",
      "shop.title": "নতুন জমা",
      "shop.phone": "পিকারের ফোন নম্বর",
      "shop.found": "পাওয়া গেছে: {name} · বিকাশ চালু",
      "shop.mat": "ফেরো ম্যাটে ছড়ানো জিনিসের ছবি",
      "shop.matHint": "৩০–৬০টি জিনিস ছড়িয়ে ঠিক ওপর থেকে ছবি তুলুন",
      "shop.scale": "পাল্লার ডিসপ্লের ছবি",
      "shop.scaleHint": "আগে পুরো ব্যাগটি ওজন করুন",
      "shop.take": "📷 ছবি তুলুন", "shop.retake": "📷 আবার তুলুন", "shop.sample": "নমুনা ছবি ব্যবহার করুন",
      "shop.noPhoto": "এখনো ছবি নেই",
      "shop.kg": "পাল্লায় দেখানো ওজন",
      "shop.kgHint": "ওজন আপনি লিখবেন। পাল্লার ছবি দিয়ে শুধু মিলিয়ে দেখা হয়।",
      "shop.gps": "অবস্থান ঠিক আছে: দোকান থেকে {m} মি",
      "shop.reward": "পিকারকে টাকা দেবেন",
      "shop.bkash": "বিকাশে", "shop.discount": "দোকানে ছাড়",
      "shop.submit": "যাচাই করে টাকা দিন",
      "shop.error": "আগে দুটি ছবি ও ওজন দিন।",
      "shop.tip": "ডেমো টিপ: রিভিউতে আটকে যাওয়া দেখতে ২৫ লিখুন।",

      "proc.title": "জমা যাচাই হচ্ছে…",
      "proc.sub": "এজেন্টরা ধাপে ধাপে কাজ করছে। জালিয়াতি যাচাই পাস হলেই কেবল টাকা যাবে।",
      "proc.intake": "ছবির মান ও ম্যাট মার্কার", "proc.intakeS": "ঝাপসা কিনা দেখা, ৪টি কোণের মার্কার পাওয়া গেছে",
      "proc.detect": "প্লাস্টিকের ধরন শনাক্ত", "proc.detectS": "ডিটেক্টর, ৬টি ক্লাস",
      "proc.brands": "ব্র্যান্ড ও পাল্লা পড়া", "proc.brandsS": "ব্র্যান্ড ক্লাসিফায়ার + ওসিআর",
      "proc.reconcile": "ব্র্যান্ড অনুযায়ী ওজন ভাগ", "proc.reconcileS": "লেখা ওজন × নমুনায় ব্র্যান্ডের ভাগ",
      "proc.fraud": "জালিয়াতি ও সততা যাচাই", "proc.fraudS": "একই ছবি, জিপিএস, দৈনিক সীমা, অস্বাভাবিকতা",
      "proc.pay": "টাকা পাঠানো ও এসএমএস", "proc.payS": "পেমেন্ট অ্যাডাপ্টার (মকআপে সিমুলেটেড)",
      "proc.ledger": "লেজারে লেখা", "proc.ledgerS": "SHA-256, আগের এন্ট্রির সাথে যুক্ত",

      "res.sent": "{name}-কে {amount} পাঠানো হয়েছে",
      "res.sentDiscount": "{name}-এর জন্য {amount} দোকানে ছাড়",
      "res.sentSub": "বিকাশ · সিমুলেটেড পেমেন্ট (বিল্ডের সময় বিকাশ স্যান্ডবক্স যুক্ত হবে) · রেফ {ref}",
      "res.discountSub": "{shop}-এ জমা হয়েছে · রেফ {ref}",
      "res.saw": "এজেন্টরা যা দেখেছে",
      "res.sawSub": "ম্যাটের নমুনায় {n}টি জিনিস। দাম হয় ওজন অনুযায়ী।",
      "res.ownPhoto": "মকআপ: আপনার ছবি পাওয়া গেছে; নিচের শনাক্তকরণ নমুনা ফলাফল।",
      "res.types": "নমুনায় প্লাস্টিকের ধরন",
      "res.brands": "এই ব্যাচে ব্র্যান্ডের ভাগ",
      "res.unattributed": "অচিহ্নিত (আমরা ব্র্যান্ড অনুমান করি না)",
      "res.items": "{n}টি",
      "res.weight": "ওজন যাচাই",
      "res.typed": "দোকানের লেখা ওজন", "res.ocr": "পাল্লার ছবি থেকে পড়া", "res.within": "±৫% এর মধ্যে ✓",
      "res.cats": "ইপিআর ক্যাটাগরি অনুযায়ী",
      "res.checks": "সততা যাচাই",
      "res.c1": "নতুন ছবি: লেজারে কোনো ডুপ্লিকেট নেই",
      "res.c2": "জিপিএস: দোকান থেকে {m} মি",
      "res.c3": "দৈনিক সীমা: আজ {cap} কেজির মধ্যে {used} কেজি",
      "res.c4": "অস্বাভাবিকতা স্কোর {s}: এই দোকানের জন্য স্বাভাবিক",
      "res.money": "টাকা",
      "res.payout": "পিকার (কেজি প্রতি {rate})", "res.commission": "দোকানের কমিশন (কেজি প্রতি {rate})",
      "res.sms": "{name}-কে পাঠানো এসএমএস",
      "res.smsMeta": "বাংলা এসএমএস · পিকারের ফোনে যা যায়",
      "res.ledger": "লেজার এন্ট্রি",
      "res.new": "নতুন জমা",
      "res.fraudDemo": "জালিয়াতি ডেমো: একই ছবি আবার দিন",
      "res.passport": "{name}-এর পিকার পাসপোর্ট দেখুন",
      "res.audit": "অডিটর ভিউতে এই ব্যাচ দেখুন",

      "blk.title": "আটকানো হয়েছে: এই ছবি আগে ব্যবহার হয়েছে",
      "blk.sub": "আজ {time}-এর জমা {id}-এর সাথে মিলে গেছে (pHash দূরত্ব ৬৪-এর মধ্যে ২)। কোনো টাকা পাঠানো হয়নি।",
      "blk.retry": "নতুন ছবি চান: ২ বারের মধ্যে ১ বার বাকি।",
      "blk.this": "এই জমা", "blk.prev": "{id} · {time}",
      "blk.why": "কেন আটকানো হলো",
      "blk.w1": "ছবির পারসেপচুয়াল হ্যাশ আগের একটি ম্যাটের ছবির সাথে মিলে গেছে",
      "blk.w2": "একই পিকার, একই দোকান, ৯৪ মিনিটের ব্যবধানে",
      "blk.w3": "স্বয়ংক্রিয় নিয়ম: একই ছবি → টাকা নেই, লেজারে জমা নেই",
      "blk.new": "নতুন ছবি তুলুন",

      "held.title": "রিভিউয়ের জন্য আটকে রাখা হয়েছে",
      "held.sub": "অ্যাডমিন যাচাই না করা পর্যন্ত কোনো টাকা যাবে না।",
      "held.why": "কেন আটকানো হলো",
      "held.w1": "লেখা হয়েছে {typed} কেজি, কিন্তু পাল্লার ছবিতে {ocr} কেজি",
      "held.w2": "একজন পিকারের দৈনিক সীমা {cap} কেজির বেশি",
      "held.w3": "অস্বাভাবিকতা স্কোর ০.৯১: এই দোকানের স্বাভাবিকের চেয়ে অনেক বেশি",
      "held.next": "অ্যাডমিন রিভিউ তালিকা থেকে অনুমোদন বা বাতিল করবেন। দুই ক্ষেত্রেই পিকার এসএমএস পাবেন।",
      "held.back": "নতুন জমায় ফিরুন",
    },
  });

  // Draft drop-off kept between screens
  function draft() {
    if (!P.state.drop) {
      P.state.drop = { phone: D.picker.phoneFull, mat: null, scale: null, kg: "", reward: "bkash", resubmit: false };
    }
    return P.state.drop;
  }

  function kgValue() {
    return parseFloat(draft().kg) || 0;
  }

  // What the mockup decides for the current draft
  function decision() {
    const d = draft();
    if (d.resubmit) return "blocked";
    const kg = kgValue();
    if (kg > D.rates.dailyCapKg) return "held";
    if (d.scale === "sample" && Math.abs(kg - D.dropoff.ocrKg) / D.dropoff.ocrKg > 0.05) return "held";
    return "paid";
  }

  function ocrKg() {
    return draft().scale === "sample" ? D.dropoff.ocrKg : kgValue();
  }

  function preview(kind) {
    const v = draft()[kind];
    if (!v) return `<span>${P.t("shop.noPhoto")}</span>`;
    if (v === "sample") return kind === "mat" ? A.mat() : A.scale();
    return `<img src="${v}" alt="">`;
  }

  function header() {
    return `
      <div class="phone-head">
        <div><div class="eyebrow">${P.t("shop.shop")}</div><strong>${D.shop.name}</strong> · ${P.lang === "bn" ? D.shop.thanaBn : D.shop.thana}</div>
        <span class="pill pill--ok">● ${P.t("shop.online")}</span>
      </div>`;
  }

  /* ---------------- 1. New drop-off ---------------- */
  P.screen("shop", {
    frame: "phone", nav: "shop", title: "Shop app",
    render() {
      const { t } = P;
      const d = draft();
      const capture = (kind, n) => `
        <div class="capture ${d[kind] ? "done" : ""}" id="cap-${kind}">
          <div class="capture-head">
            <span class="step-no">${P.digits(n)}</span>
            <div><strong>${t("shop." + kind)}</strong><small>${t("shop." + kind + "Hint")}</small></div>
          </div>
          <div class="capture-preview" id="prev-${kind}">${preview(kind)}</div>
          <div class="capture-actions">
            <label class="btn btn--ghost btn--sm">${d[kind] ? t("shop.retake") : t("shop.take")}
              <input type="file" accept="image/*" capture="environment" data-kind="${kind}">
            </label>
            <button type="button" class="btn btn--link btn--sm" data-sample="${kind}">${t("shop.sample")}</button>
          </div>
        </div>`;
      return `
      <div class="phone">
        ${header()}
        <h1 class="screen-title">${t("shop.title")}</h1>
        <form id="dropForm" class="stack" novalidate>
          <label class="field">
            <span>${t("shop.phone")}</span>
            <input type="tel" name="phone" value="${P.esc(d.phone)}" inputmode="tel" autocomplete="off">
            <small class="hint ok">✓ ${t("shop.found", { name: P.lang === "bn" ? D.picker.nameBn : D.picker.name })}</small>
          </label>
          ${capture("mat", 1)}
          ${capture("scale", 2)}
          <label class="field">
            <span>${P.digits(3)}. ${t("shop.kg")}</span>
            <div class="input-suffix">
              <input type="number" name="kg" step="0.01" min="0" inputmode="decimal" placeholder="0.00" value="${P.esc(d.kg)}">
              <b>kg</b>
            </div>
            <small class="hint">${t("shop.kgHint")}</small>
          </label>
          <div class="gps">📍 ${t("shop.gps", { m: P.digits(D.dropoff.gpsMeters) })}</div>
          <div class="field">
            <span>${t("shop.reward")}</span>
            <div class="segmented">
              <label><input type="radio" name="reward" value="bkash" ${d.reward === "bkash" ? "checked" : ""}><span>${t("shop.bkash")}</span></label>
              <label><input type="radio" name="reward" value="discount" ${d.reward === "discount" ? "checked" : ""}><span>${t("shop.discount")}</span></label>
            </div>
          </div>
          <p class="form-error" id="formError"></p>
          <button class="btn btn--primary btn--block" type="submit">${t("shop.submit")} →</button>
          <p class="fineprint">${t("shop.tip")}</p>
        </form>
      </div>`;
    },
    after(root) {
      const d = draft();
      const form = root.querySelector("#dropForm");

      const refresh = (kind) => {
        root.querySelector("#prev-" + kind).innerHTML = preview(kind);
        root.querySelector("#cap-" + kind).classList.add("done");
      };

      root.querySelectorAll("[data-sample]").forEach((btn) =>
        btn.addEventListener("click", () => {
          const kind = btn.dataset.sample;
          d[kind] = "sample";
          if (kind === "scale" && !form.kg.value) {
            form.kg.value = D.dropoff.sampleKg.toFixed(2);
            d.kg = form.kg.value;
          }
          refresh(kind);
        })
      );

      root.querySelectorAll('input[type="file"]').forEach((input) =>
        input.addEventListener("change", () => {
          const file = input.files && input.files[0];
          if (!file) return;
          d[input.dataset.kind] = URL.createObjectURL(file); // stays in the browser
          refresh(input.dataset.kind);
        })
      );

      form.addEventListener("input", () => {
        d.phone = form.phone.value;
        d.kg = form.kg.value;
        d.reward = form.reward.value;
      });

      form.addEventListener("submit", (e) => {
        e.preventDefault();
        d.kg = form.kg.value;
        if (!d.mat || !d.scale || !(parseFloat(d.kg) > 0)) {
          root.querySelector("#formError").textContent = P.t("shop.error");
          return;
        }
        d.resubmit = false;
        P.go("processing");
      });
    },
  });

  /* ---------------- 2. Processing ---------------- */
  const STEPS = ["intake", "detect", "brands", "reconcile", "fraud", "pay", "ledger"];

  P.screen("processing", {
    frame: "phone", nav: "shop", title: "Checking…",
    render() {
      const { t } = P;
      return `
      <div class="phone">
        ${header()}
        <h1 class="screen-title">${t("proc.title")}</h1>
        <p class="muted">${t("proc.sub")}</p>
        <ol class="steps">
          ${STEPS.map((s, i) => `
            <li id="step-${s}">
              <span class="ico">${P.digits(i + 1)}</span>
              <div><strong>${t("proc." + s)}</strong><small>${t("proc." + s + "S")}</small></div>
            </li>`).join("")}
        </ol>
      </div>`;
    },
    after(root) {
      if (!draft().mat) { P.go("shop"); return; }
      const outcome = decision();
      const timers = [];
      let i = 0;
      const tick = () => {
        const prev = STEPS[i - 1];
        if (prev) {
          const li = root.querySelector("#step-" + prev);
          li.classList.remove("run");
          const stop = prev === "fraud" && outcome !== "paid";
          li.classList.add(stop ? "warn" : "done");
          li.querySelector(".ico").textContent = stop ? "!" : "✓";
          if (stop) { timers.push(setTimeout(() => P.go(outcome), 700)); return; }
        }
        if (i === STEPS.length) { timers.push(setTimeout(() => P.go("result"), 450)); return; }
        root.querySelector("#step-" + STEPS[i]).classList.add("run");
        i++;
        timers.push(setTimeout(tick, 430));
      };
      tick();
      return () => timers.forEach(clearTimeout);
    },
  });

  /* ---------------- 3. Result (paid) ---------------- */
  P.screen("result", {
    frame: "phone", nav: "shop", title: "Paid",
    render() {
      const { t, num, taka } = P;
      const d = draft();
      if (!d.mat) return redirect();
      const kg = kgValue();
      const name = P.lang === "bn" ? D.picker.nameBn : D.picker.name;
      const payout = Math.round(kg * D.rates.pickerPerKg);
      const commission = kg * D.rates.shopPerKg;
      const items = D.dropoff.items;
      const counts = {};
      items.forEach((it) => (counts[it.cls] = (counts[it.cls] || 0) + 1));
      const monthIncome = 618 + payout; // previous 29 days in the sample passport (51.5 kg) + today

      const brandRows = D.dropoff.shares.map((s) => {
        const b = s.brand ? D.brands[s.brand] : null;
        const color = b ? b.color : "#9aa5a0";
        const label = b ? b.name : t("res.unattributed");
        return `
          <div class="share-row">
            <div class="share-name"><i style="background:${color}"></i><span>${label}</span></div>
            <div class="num muted">${num(s.pct, 1)}%</div>
            <div class="num"><b>${num((s.pct / 100) * kg, 2)}</b> kg</div>
            <div class="share-bar"><div style="width:${s.pct}%;background:${color}"></div></div>
          </div>`;
      }).join("");

      const smsBn = `ফেরো: ${toBn(kg.toFixed(2))} কেজি জমা হয়েছে। আপনার বিকাশে ৳${toBn(payout)} পাঠানো হয়েছে। গত ৩০ দিনে আপনার আয়: ৳${toBn(monthIncome)}।`;
      const smsDiscount = `ফেরো: ${toBn(kg.toFixed(2))} কেজি জমা হয়েছে। ${D.shop.name}-এ আপনার ৳${toBn(payout)} ছাড় জমা হয়েছে।`;

      return `
      <div class="stack">
        <div class="banner banner--ok">
          <div class="badge">✓</div>
          <div>
            <div class="big">${d.reward === "discount"
              ? t("res.sentDiscount", { amount: taka(payout), name })
              : t("res.sent", { amount: taka(payout), name })}</div>
            <small>${d.reward === "discount"
              ? t("res.discountSub", { shop: D.shop.name, ref: D.dropoff.payoutRef })
              : t("res.sentSub", { ref: D.dropoff.payoutRef })}</small>
          </div>
        </div>

        <div class="card">
          <div class="card-title"><h2>${t("res.saw")}</h2><span class="pill">${D.dropoff.id}</span></div>
          <div class="mat-figure">${A.mat({ boxes: true })}</div>
          <p class="muted" style="margin:8px 0 0;font-size:.85rem">${t("res.sawSub", { n: P.digits(items.length) })}</p>
          ${d.mat !== "sample" ? `<p class="muted" style="margin:4px 0 0;font-size:.8rem">${t("res.ownPhoto")}</p>` : ""}
          <h3 style="font-size:.9rem;margin:14px 0 8px">${t("res.types")}</h3>
          <div class="chips">
            ${Object.keys(counts).map((c) => `<span class="chip"><i style="background:${D.classes[c].color}"></i>${D.classes[c][P.lang]} <b>${P.digits(counts[c])}</b></span>`).join("")}
          </div>
        </div>

        <div class="card">
          <div class="card-title"><h2>${t("res.brands")}</h2><span class="muted">${num(kg, 2)} kg</span></div>
          ${brandRows}
        </div>

        <div class="card">
          <h2>${t("res.weight")}</h2>
          <dl class="kv">
            <dt>${t("res.typed")}</dt><dd>${num(kg, 2)} kg</dd>
            <dt>${t("res.ocr")}</dt><dd>${num(ocrKg(), 2)} kg · <span style="color:var(--green-dark)">${t("res.within")}</span></dd>
          </dl>
          <h3 style="font-size:.9rem;margin:14px 0 6px">${t("res.cats")}</h3>
          <div class="chips">
            ${D.dropoff.byCategory.map((c) => `<span class="chip">${c.cat} <b>${num((c.pct / 100) * kg, 2)} kg</b></span>`).join("")}
          </div>
        </div>

        <div class="card">
          <h2>${t("res.checks")}</h2>
          <ul class="checks">
            <li>${t("res.c1")}</li>
            <li>${t("res.c2", { m: P.digits(D.dropoff.gpsMeters) })}</li>
            <li>${t("res.c3", { used: num(D.dropoff.usedTodayKg + kg, 2), cap: P.digits(D.rates.dailyCapKg) })}</li>
            <li>${t("res.c4", { s: num(D.dropoff.anomalyScore, 2) })}</li>
          </ul>
        </div>

        <div class="card">
          <h2>${t("res.money")}</h2>
          <dl class="kv">
            <dt>${t("res.payout", { rate: taka(D.rates.pickerPerKg) })}</dt><dd>${taka(payout)}</dd>
            <dt>${t("res.commission", { rate: taka(D.rates.shopPerKg) })}</dt><dd>${taka(commission, 2)}</dd>
          </dl>
        </div>

        <div class="card">
          <h2>${t("res.sms", { name })}</h2>
          <div class="sms">${d.reward === "discount" ? smsDiscount : smsBn}</div>
          <div class="sms-meta">${t("res.smsMeta", { kg: kg.toFixed(2), amount: "Tk " + payout, month: "Tk " + monthIncome })}</div>
        </div>

        <div class="card">
          <div class="card-title"><h2>${t("res.ledger")}</h2><span class="pill pill--ok">seq ${num(D.dropoff.ledger.seq)}</span></div>
          <div class="hash">prev_hash ${D.dropoff.ledger.prevHash}</div>
          <div class="hash" style="margin-top:6px;color:var(--ink)">hash ${D.dropoff.ledger.hash}</div>
        </div>

        <div class="actions">
          <button class="btn btn--primary" type="button" id="btnNew">${t("res.new")}</button>
          ${P.screens.passport ? `<a class="btn btn--ghost" href="#/passport">${t("res.passport", { name })}</a>` : ""}
          ${P.screens.audit ? `<a class="btn btn--ghost" href="#/audit">${t("res.audit")}</a>` : ""}
          <button class="btn btn--danger" type="button" id="btnFraud">⚠ ${t("res.fraudDemo")}</button>
        </div>
      </div>`;
    },
    after(root) {
      const newBtn = root.querySelector("#btnNew");
      if (!newBtn) return;
      newBtn.addEventListener("click", () => {
        P.state.drop = null;
        P.go("shop");
      });
      root.querySelector("#btnFraud").addEventListener("click", () => {
        draft().resubmit = true;
        P.go("processing");
      });
    },
  });

  /* ---------------- 4. Blocked (duplicate photo) ---------------- */
  P.screen("blocked", {
    frame: "phone", nav: "shop", title: "Blocked",
    render() {
      const { t } = P;
      if (!draft().mat) return redirect();
      const time = P.digits(D.dropoff.time);
      return `
      <div class="stack">
        <div class="banner banner--bad">
          <div class="badge">✕</div>
          <div>
            <div class="big" style="font-size:1.2rem">${t("blk.title")}</div>
            <small>${t("blk.sub", { id: D.dropoff.id, time })}</small>
          </div>
        </div>
        <div class="card">
          <div class="thumbs">
            <figure><div class="mat-figure">${A.mat()}</div><figcaption>${t("blk.this")}</figcaption></figure>
            <figure><div class="mat-figure">${A.mat()}</div><figcaption>${t("blk.prev", { id: D.dropoff.id, time })}</figcaption></figure>
          </div>
        </div>
        <div class="card">
          <h2>${t("blk.why")}</h2>
          <ul class="checks">
            <li class="bad">${t("blk.w1")}</li>
            <li class="bad">${t("blk.w2")}</li>
            <li class="warn">${t("blk.w3")}</li>
          </ul>
          <p class="muted" style="margin:10px 0 0">${t("blk.retry")}</p>
        </div>
        <div class="actions">
          <button class="btn btn--primary" type="button" id="btnRetake">${t("blk.new")}</button>
        </div>
      </div>`;
    },
    after(root) {
      const btn = root.querySelector("#btnRetake");
      if (!btn) return;
      btn.addEventListener("click", () => {
        const d = draft();
        d.mat = null;
        d.resubmit = false;
        P.go("shop");
      });
    },
  });

  /* ---------------- 5. Held for review ---------------- */
  P.screen("held", {
    frame: "phone", nav: "shop", title: "Held for review",
    render() {
      const { t, num } = P;
      if (!draft().mat) return redirect();
      const kg = kgValue();
      const mismatch = Math.abs(kg - ocrKg()) / ocrKg() > 0.05;
      return `
      <div class="stack">
        <div class="banner banner--warn">
          <div class="badge">!</div>
          <div>
            <div class="big" style="font-size:1.2rem">${t("held.title")}</div>
            <small>${t("held.sub")}</small>
          </div>
        </div>
        <div class="card">
          <div class="thumbs">
            <figure><div class="mat-figure">${A.mat()}</div><figcaption>${t("shop.mat")}</figcaption></figure>
            <figure><div class="mat-figure">${draft().scale === "sample" ? A.scale() : A.scale(kg)}</div><figcaption>${t("shop.scale")}</figcaption></figure>
          </div>
        </div>
        <div class="card">
          <h2>${t("held.why")}</h2>
          <ul class="checks">
            ${mismatch ? `<li class="bad">${t("held.w1", { typed: num(kg, 2), ocr: num(ocrKg(), 2) })}</li>` : ""}
            ${kg > D.rates.dailyCapKg ? `<li class="bad">${t("held.w2", { cap: P.digits(D.rates.dailyCapKg) })}</li>` : ""}
            <li class="warn">${t("held.w3")}</li>
          </ul>
          <p class="muted" style="margin:10px 0 0">${t("held.next")}</p>
        </div>
        <div class="actions">
          <button class="btn btn--primary" type="button" id="btnBack">${t("held.back")}</button>
        </div>
      </div>`;
    },
    after(root) {
      const btn = root.querySelector("#btnBack");
      if (!btn) return;
      btn.addEventListener("click", () => {
        draft().kg = "";
        P.go("shop");
      });
    },
  });

  function redirect() {
    setTimeout(() => P.go("shop"), 0);
    return "";
  }

  function toBn(v) {
    return String(v).replace(/[0-9]/g, (c) => "০১২৩৪৫৬৭৮৯"[c]);
  }
})(window.Phero);
