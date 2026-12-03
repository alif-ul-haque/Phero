/* Auditor view: open any batch to see its photos, GPS, checks, payout, ledger
   entry and chain of custody, and re-verify the hash chain. Sample data only. */
(function (P) {
  const D = window.PHERO_DATA;
  const A = window.PheroArt;

  const BATCHES = [
    {
      id: "D-1043", time: "3 Dec 11:46", shop: "Jamal Store", picker: "Rokeya", kg: 2.80, ocr: 2.79, status: "paid",
      gps: "23.76626, 90.35702 · 12 m from shop", tk: 34, ref: "SIM-8F3A21", seq: 24881,
      prev: "a195aee89619080097c92570d9f20057900d6fe648052a7b8b2940d01eaa7160",
      hash: "10d3985d60cdf11077d240d08bc514e576de02c51948eedc8c15c8e340e9fd3a",
      checks: [["ok", "New photo: nearest pHash distance 31 of 64"], ["ok", "GPS 12 m from the shop (limit 100 m)"], ["ok", "Scale photo 2.79 kg vs typed 2.80 kg (±5%)"], ["ok", "Daily cap 2.80 of 15 kg"], ["ok", "Anomaly score 0.12 (hold above 0.70)"]],
      custody: [["done", "3 Dec 11:46", "Dropped at Jamal Store, weighed and photographed"], ["done", "3 Dec 11:47", "Collector paid · ledger seq 24,881"], ["now", "In shop bin", "Bin S-014 is 80% full: pickup booked"], ["next", "4 Dec", "Van route R-07 → Recycler A (film) · Partner B (multilayer)"]],
    },
    {
      id: "D-1042", time: "3 Dec 11:20", shop: "Shapla Store", picker: "Karim", kg: 1.95, ocr: 1.94, status: "paid",
      gps: "23.76168, 90.35447 · 8 m from shop", tk: 23, ref: "SIM-7C19E0", seq: 24880,
      prev: "2d829a6efa62b8d3ec6e3c6341184550ca361abee280b95a7a0732c01d25785d",
      hash: "a195aee89619080097c92570d9f20057900d6fe648052a7b8b2940d01eaa7160",
      checks: [["ok", "New photo: nearest pHash distance 27 of 64"], ["ok", "GPS 8 m from the shop"], ["ok", "Scale photo 1.94 kg vs typed 1.95 kg"], ["ok", "Daily cap 1.95 of 15 kg"], ["ok", "Anomaly score 0.09"]],
      custody: [["done", "3 Dec 11:20", "Dropped at Shapla Store"], ["done", "3 Dec 11:21", "Collector paid · ledger seq 24,880"], ["now", "In shop bin", "Bin is 91% full: pickup due"]],
    },
    {
      id: "D-1041", time: "3 Dec 10:58", shop: "Jamal Store", picker: "Shefali", kg: 25.0, ocr: 2.31, status: "held",
      gps: "23.76619, 90.35711 · 10 m from shop", tk: 0, ref: "—", seq: 24879,
      prev: "a407a3de6b86468269f69832fb7fe9be7458145d6ed5ae0ad6af1ed46a2e4bd0",
      hash: "2d829a6efa62b8d3ec6e3c6341184550ca361abee280b95a7a0732c01d25785d",
      checks: [["ok", "New photo"], ["ok", "GPS 10 m from the shop"], ["bad", "Scale photo 2.31 kg vs typed 25.00 kg"], ["bad", "Over the daily cap of 15 kg"], ["warn", "Anomaly score 0.91"]],
      custody: [["done", "3 Dec 10:58", "Held for review: no payout, no EPR credit"], ["now", "Review queue", "Waiting for an admin decision"]],
    },
    {
      id: "D-1040", time: "3 Dec 10:31", shop: "Bismillah Store", picker: "Hasan", kg: 2.10, ocr: 2.10, status: "rejected",
      gps: "23.76305, 90.36018 · 15 m from shop", tk: 0, ref: "—", seq: 24878,
      prev: "917fe806ac3f35077a613f345cbecb9af5b8ad455b25ef77d0c2f11b0c83c479",
      hash: "a407a3de6b86468269f69832fb7fe9be7458145d6ed5ae0ad6af1ed46a2e4bd0",
      checks: [["bad", "Duplicate photo: pHash distance 2 to D-0987"], ["ok", "GPS 15 m from the shop"], ["ok", "Scale photo matches typed weight"]],
      custody: [["done", "3 Dec 10:31", "Auto-rejected: duplicate photo. Shop asked for a new photo."]],
    },
  ];

  const STATUS = { paid: "pill--ok", held: "pill--warn", rejected: "pill--bad" };
  const fmt = (v, dp = 0) => Number(v).toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  let selected = "D-1043";

  function detail(b) {
    return `
      <div class="card-title">
        <h2>Batch ${b.id}</h2>
        <span class="pill ${STATUS[b.status]}">${b.status}</span>
      </div>
      <div class="thumbs">
        <figure><div class="mat-figure">${A.mat({ boxes: b.status !== "rejected" })}</div><figcaption>Mat photo · sha256 ${b.hash.slice(8, 16)}…</figcaption></figure>
        <figure><div class="mat-figure">${A.scale(b.ocr)}</div><figcaption>Scale photo · OCR ${fmt(b.ocr, 2)} kg</figcaption></figure>
      </div>
      <dl class="kv" style="margin-top:14px">
        <dt>Shop · picker</dt><dd>${b.shop} · ${b.picker}</dd>
        <dt>Time</dt><dd>${b.time} 2026</dd>
        <dt>GPS</dt><dd>${b.gps}</dd>
        <dt>Typed weight</dt><dd>${fmt(b.kg, 2)} kg</dd>
        <dt>Payout</dt><dd>${b.tk ? `Tk ${b.tk} · ${b.ref} (simulated)` : "none"}</dd>
      </dl>

      <h3 class="audit-h">Checks</h3>
      <ul class="checks">${b.checks.map(([k, txt]) => `<li class="${k === "ok" ? "" : k}">${txt}</li>`).join("")}</ul>

      <h3 class="audit-h">Ledger entry · seq ${fmt(b.seq)}</h3>
      <div class="hash">prev_hash ${b.prev}</div>
      <div class="hash" style="color:var(--ink);margin-top:4px">hash&nbsp;&nbsp;&nbsp;&nbsp; ${b.hash}</div>
      <p class="muted" style="font-size:.78rem;margin:6px 0 0">hash = SHA-256(prev_hash + entry JSON + SHA-256 of each photo)</p>

      <h3 class="audit-h">Chain of custody</h3>
      <ol class="custody">${b.custody.map(([k, when, what]) => `<li class="${k}"><b>${when}</b><span>${what}</span></li>`).join("")}</ol>`;
  }

  P.screen("audit", {
    nav: "audit", title: "Auditor view",
    render() {
      const b = BATCHES.find((x) => x.id === selected);
      return `
      <div class="dash-head">
        <div>
          <div class="eyebrow">Auditor / DoE view</div>
          <h1>Drop-off batches and ledger</h1>
          <p class="muted" style="margin:0">Open any batch to see its evidence. Anyone can re-check the hash chain. Sample data.</p>
        </div>
      </div>

      <div class="audit-grid">
        <div class="stack" style="margin:0">
          <div class="card">
            <div class="card-title"><h2>Recent batches</h2><small>Click a row</small></div>
            <table class="tbl tbl--click">
              <thead><tr><th>Batch</th><th>Shop</th><th class="num">kg</th><th>Status</th></tr></thead>
              <tbody>
                ${BATCHES.map((x) => `
                  <tr data-id="${x.id}" class="${x.id === selected ? "sel" : ""}">
                    <td><b>${x.id}</b><br><small>${x.time}</small></td>
                    <td>${x.shop}<br><small>${x.picker}</small></td>
                    <td class="num">${fmt(x.kg, 2)}</td>
                    <td><span class="pill ${STATUS[x.status]}">${x.status}</span></td>
                  </tr>`).join("")}
              </tbody>
            </table>
          </div>

          <div class="card">
            <div class="card-title"><h2>Verify the ledger</h2><span class="mono muted">GET /ledger/verify</span></div>
            <p class="muted" style="font-size:.88rem">Recomputes every hash from seq 1 and compares the last one with the root we publish each night.</p>
            <div class="verify-bar"><div id="vbar"></div></div>
            <p id="vmsg" class="verify-msg">Not run yet.</p>
            <div class="row" style="flex-wrap:wrap">
              <button class="btn btn--primary btn--sm" type="button" id="btnVerify">Verify hash chain</button>
              <button class="btn btn--danger btn--sm" type="button" id="btnTamper">Tamper demo: edit one old row</button>
            </div>
          </div>
        </div>

        <div class="card" id="detail">${detail(b)}</div>
      </div>`;
    },
    after(root) {
      const timers = [];
      root.querySelectorAll("tr[data-id]").forEach((tr) =>
        tr.addEventListener("click", () => {
          selected = tr.dataset.id;
          root.querySelectorAll("tr[data-id]").forEach((r) => r.classList.toggle("sel", r === tr));
          root.querySelector("#detail").innerHTML = detail(BATCHES.find((x) => x.id === selected));
        })
      );

      const bar = root.querySelector("#vbar");
      const msg = root.querySelector("#vmsg");
      const last = D.company.evidence.lastSeq;
      const run = (breakAt) => {
        timers.forEach(clearTimeout);
        msg.className = "verify-msg";
        let n = 0;
        const step = () => {
          n = Math.min(n + 1650, breakAt || last);
          bar.style.width = (n / last) * 100 + "%";
          bar.className = "";
          msg.textContent = `Recomputing… seq ${fmt(n)} of ${fmt(last)}`;
          if (n < (breakAt || last)) { timers.push(setTimeout(step, 60)); return; }
          if (breakAt) {
            bar.className = "bad";
            msg.className = "verify-msg bad";
            msg.textContent = `✕ Chain broken at seq ${fmt(breakAt)}: the stored hash does not match the recomputed one. Entries from here on cannot be trusted.`;
          } else {
            bar.className = "ok";
            msg.className = "verify-msg ok";
            msg.textContent = `✓ Chain intact: ${fmt(last)} entries recomputed. The last hash matches the published daily root.`;
          }
        };
        step();
      };
      root.querySelector("#btnVerify").addEventListener("click", () => run(0));
      root.querySelector("#btnTamper").addEventListener("click", () => run(24602));
      return () => timers.forEach(clearTimeout);
    },
  });
})(window.Phero);
