/* Brand / PRO dashboard (English, B2B). Sample data for a fictional producer. */
(function (P) {
  const D = window.PHERO_DATA;
  const C = D.company;
  const CAT_COLORS = { Flexible: "#0f7b5f", Rigid: "#2f7fd8", "Single-use": "#b0367a" };
  // Share of the EPR year gone by: 13 Aug 2026 → 3 Dec 2026
  const YEAR_ELAPSED = 30.7;

  const fmt = (v, dp = 0) => Number(v).toLocaleString("en-IN", { minimumFractionDigits: dp, maximumFractionDigits: dp });
  const targetT = (c) => (c.placedT * C.targetPct) / 100;
  const total = () => C.categories.reduce((s, c) => s + c.collectedT, 0);

  P.brandHelpers = { fmt, targetT, total, CAT_COLORS, YEAR_ELAPSED };

  function csv() {
    const rows = [["category", "placed_on_market_t", "target_pct", "target_t", "collected_t", "pct_of_target"]];
    C.categories.forEach((c) => rows.push([c.key, c.placedT, C.targetPct, targetT(c).toFixed(2), c.collectedT.toFixed(2), ((c.collectedT / targetT(c)) * 100).toFixed(1)]));
    rows.push([]);
    rows.push(["sku", "pack", "category", "unit_g", "collected_t"]);
    C.skus.forEach((s) => rows.push([s.sku, s.pack, s.cat, s.unitG, s.t.toFixed(2)]));
    return rows.map((r) => r.join(",")).join("\n");
  }

  P.screen("brand", {
    nav: "brand", title: "Brand dashboard",
    render() {
      const flex = C.categories[0];
      const maxMonth = Math.max(...C.monthly.map((m) => C.categories.reduce((s, c) => s + m[c.key], 0)));

      const progress = C.categories.map((c) => {
        const tgt = targetT(c);
        const pct = (c.collectedT / tgt) * 100;
        const behind = pct < YEAR_ELAPSED;
        return `
          <div class="prog">
            <div class="row between">
              <div><strong>${c.key}</strong> <small>${c.desc}</small></div>
              <div class="num"><b>${fmt(c.collectedT, 2)} t</b> <small>of ${fmt(tgt, 1)} t</small></div>
            </div>
            <div class="prog-track">
              <div class="prog-fill" style="width:${Math.min(pct, 100)}%;background:${CAT_COLORS[c.key]}"></div>
              <div class="prog-pace" style="left:${YEAR_ELAPSED}%"></div>
            </div>
            <div class="row between" style="font-size:.78rem">
              <span class="muted">${fmt(pct, 1)}% of the ${C.targetPct}% collection target · placed on market ${fmt(c.placedT)} t</span>
              <span class="pill ${behind ? "pill--warn" : "pill--ok"}">${behind ? "Behind pace" : "On pace"}</span>
            </div>
          </div>`;
      }).join("");

      const bars = C.monthly.map((m) => {
        const sum = C.categories.reduce((s, c) => s + m[c.key], 0);
        return `
          <div class="mbar">
            <div class="mbar-stack" style="height:${(sum / maxMonth) * 100}%" title="${m.m}: ${fmt(sum, 2)} t">
              ${C.categories.map((c) => `<div style="flex:${m[c.key]};background:${CAT_COLORS[c.key]}"></div>`).join("")}
            </div>
            <b>${fmt(sum, 2)}</b>
            <small>${m.m}</small>
          </div>`;
      }).join("");

      return `
      <div class="dash-head">
        <div>
          <div class="eyebrow">Brand / PRO dashboard · ${C.pro}</div>
          <h1>${C.name}</h1>
          <p class="muted" style="margin:0">EPR year ${C.year} · as of ${C.asOf} · sample data, fictional company</p>
        </div>
        <div class="row" style="flex-wrap:wrap">
          <button class="btn btn--ghost" type="button" id="btnCsv">⬇ Export CSV</button>
          ${P.screens.report ? `<a class="btn btn--primary" href="#/report">📄 Open EPR report</a>` : ""}
        </div>
      </div>

      <div class="kpis">
        <div class="kpi"><small>Collected this EPR year</small><b>${fmt(total(), 2)} t</b><span>all categories, verified</span></div>
        <div class="kpi"><small>Flexible packaging</small><b>${fmt((flex.collectedT / targetT(flex)) * 100, 1)}%</b><span>of the ${C.targetPct}% target (${fmt(flex.collectedT, 2)} of ${fmt(targetT(flex), 1)} t)</span></div>
        <div class="kpi"><small>Verified drop-offs</small><b>${fmt(C.evidence.dropoffs)}</b><span>${C.evidence.pickers} pickers paid</span></div>
        <div class="kpi"><small>Partner shops</small><b>${C.evidence.shops}</b><span>${C.thanas.length} thanas in Dhaka</span></div>
      </div>

      <div class="dash-grid">
        <div class="card span-2">
          <div class="card-title"><h2>Collection vs target, by EPR category</h2><small>Dashed line = ${YEAR_ELAPSED}% of the EPR year gone</small></div>
          ${progress}
        </div>

        <div class="card">
          <div class="card-title"><h2>Collected per month (t)</h2><small>*Dec to date</small></div>
          <div class="mbars">${bars}</div>
          <div class="legend">${C.categories.map((c) => `<span><i style="background:${CAT_COLORS[c.key]}"></i>${c.key}</span>`).join("")}</div>
        </div>

        <div class="card span-2">
          <div class="card-title"><h2>Partner shops</h2><small>Circle size = kg this month · colour = bin fill</small></div>
          <div id="shopMap" class="map"></div>
          <div class="legend">
            <span><i style="background:#0f7b5f"></i>Bin &lt; 60%</span>
            <span><i style="background:#f2a516"></i>60–85%</span>
            <span><i style="background:#d64545"></i>&gt; 85%: pickup due</span>
          </div>
        </div>

        <div class="card">
          <div class="card-title"><h2>By thana</h2></div>
          <table class="tbl">
            <thead><tr><th>Thana</th><th class="num">Shops</th><th class="num">Collected</th></tr></thead>
            <tbody>${C.thanas.map((th) => `<tr><td>${th.name}</td><td class="num">${th.shops}</td><td class="num">${fmt(th.t, 2)} t</td></tr>`).join("")}</tbody>
          </table>
          <div class="card-title" style="margin-top:18px"><h2>End of life</h2></div>
          <table class="tbl">
            <tbody>${C.destinations.map((d) => `<tr><td>${d.name}<br><small>${d.kind}</small></td><td class="num">${fmt(d.t, 2)} t</td></tr>`).join("")}</tbody>
          </table>
        </div>

        <div class="card span-2">
          <div class="card-title"><h2>Collected by SKU</h2><small>Brand split uses each SKU's unit weight from our weighing table</small></div>
          <table class="tbl">
            <thead><tr><th>SKU</th><th>Pack</th><th>EPR category</th><th class="num">Unit (g)</th><th class="num">Collected</th></tr></thead>
            <tbody>${C.skus.map((s) => `<tr><td>${s.sku}</td><td>${s.pack}</td><td><span class="dot" style="background:${CAT_COLORS[s.cat]}"></span>${s.cat}</td><td class="num">${s.unitG}</td><td class="num">${fmt(s.t, 2)} t</td></tr>`).join("")}</tbody>
          </table>
        </div>

        <div class="card">
          <div class="card-title"><h2>Ask the EPR agent</h2><span class="pill">P1 · sample</span></div>
          <div class="qa-q">Do city-corporation collections count toward our target?</div>
          <div class="qa-a">
            No. Under the 2026 guidelines, plastic collected by city authorities does not count toward a producer's collection target <a href="#/report" class="cite">[G-2]</a>.
            Your ${fmt(total(), 2)} t this year come from Phero shop drop-offs, so they are eligible.
          </div>
          <small>In the build, answers come from retrieval over the guideline text, with the clause cited. Every number is checked against the ledger.</small>
        </div>
      </div>`;
    },
    after(root) {
      root.querySelector("#btnCsv").addEventListener("click", () => {
        const blob = new Blob([csv()], { type: "text/csv" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "phero-epr-progress-sample.csv";
        a.click();
        URL.revokeObjectURL(a.href);
      });

      const el = root.querySelector("#shopMap");
      const color = (f) => (f > 85 ? "#d64545" : f >= 60 ? "#f2a516" : "#0f7b5f");
      if (!window.L) {
        // Offline fallback: a plain list instead of the map
        el.classList.add("map--list");
        el.innerHTML = D.shops.map((s) => `<div><i style="background:${color(s.fill)}"></i>${s.name} · ${s.thana} · bin ${s.fill}% · ${s.kg} kg</div>`).join("");
        return;
      }
      const map = L.map(el, { scrollWheelZoom: false }).setView([23.756, 90.367], 14);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(map);
      const pts = D.shops.map((s) => {
        L.circleMarker([s.lat, s.lng], {
          radius: 6 + s.kg / 12, color: "#fff", weight: 2, fillColor: color(s.fill), fillOpacity: 0.9,
        })
          .bindPopup(`<strong>${s.name}</strong><br>${s.thana}<br>Bin ${s.fill}% full · ${s.kg} kg this month${s.fill > 85 ? "<br><b style='color:#d64545'>Pickup due</b>" : ""}`)
          .addTo(map);
        return [s.lat, s.lng];
      });
      map.fitBounds(pts, { padding: [30, 30] });
      return () => map.remove();
    },
  });
})(window.Phero);
