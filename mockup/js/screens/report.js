/* EPR report preview: the document a brand or PRO files. Printable (Save as PDF). */
(function (P) {
  const D = window.PHERO_DATA;
  const C = D.company;

  P.screen("report", {
    nav: "report", title: "EPR report",
    render() {
      const { fmt, targetT, total, YEAR_ELAPSED } = P.brandHelpers;
      const recycled = C.destinations.find((d) => d.kind === "Recycling").t;
      const energy = C.destinations.find((d) => d.kind === "Energy recovery").t;
      const flex = C.categories[0];
      const ev = C.evidence;

      return `
      <div class="report-tools no-print">
        <a class="btn btn--ghost btn--sm" href="#/brand">← Dashboard</a>
        <span class="grow"></span>
        <button class="btn btn--primary btn--sm" type="button" id="btnPrint">⬇ Save as PDF</button>
      </div>

      <article class="doc">
        <div class="doc-stamp">SAMPLE · fictional data</div>
        <header class="doc-head">
          <div>
            <div class="eyebrow">Extended Producer Responsibility · plastic packaging</div>
            <h1>Collection and recycling report</h1>
            <p class="muted">Prepared by Phero for ${C.name}, through ${C.pro}</p>
          </div>
          <img src="assets/favicon.svg" alt="Phero" width="48" height="48">
        </header>

        <dl class="doc-meta">
          <div><dt>Producer</dt><dd>${C.name}</dd></div>
          <div><dt>EPR year</dt><dd>${C.year} (to ${C.asOf})</dd></div>
          <div><dt>Collection area</dt><dd>${C.thanas.map((t) => t.name).join(", ")}, Dhaka</dd></div>
          <div><dt>Report ID</dt><dd class="mono">EPR-SCP-2026-12-03</dd></div>
        </dl>

        <h2>1. Summary</h2>
        <p>
          From the start of the EPR year to ${C.asOf}, Phero collected <b>${fmt(total(), 2)} t</b> of ${C.name}'s plastic packaging through
          <b>${ev.shops}</b> partner shops and <b>${fmt(ev.dropoffs)}</b> verified drop-offs by <b>${ev.pickers}</b> paid collectors.
          Flexible packaging, the hardest category to collect, reached <b>${fmt((flex.collectedT / targetT(flex)) * 100, 1)}%</b> of its
          ${C.targetPct}% collection target <span class="cite">[G-1]</span>, while ${YEAR_ELAPSED}% of the year has passed.
          None of this material came from city-corporation collection, which does not count toward the target <span class="cite">[G-2]</span>.
        </p>
        <p class="doc-note">In the build, the EPR agent writes this paragraph. Every number in it is computed by SQL from the ledger and checked before the report is issued.</p>

        <h2>2. Collection against target, by EPR category</h2>
        <table class="tbl">
          <thead><tr><th>Category</th><th class="num">Placed on market</th><th class="num">Target (${C.targetPct}%)</th><th class="num">Collected</th><th class="num">% of target</th></tr></thead>
          <tbody>
            ${C.categories.map((c) => `
              <tr><td>${c.key}<br><small>${c.desc}</small></td><td class="num">${fmt(c.placedT)} t</td><td class="num">${fmt(targetT(c), 1)} t</td>
              <td class="num">${fmt(c.collectedT, 2)} t</td><td class="num"><b>${fmt((c.collectedT / targetT(c)) * 100, 1)}%</b></td></tr>`).join("")}
          </tbody>
          <tfoot><tr><td>Total</td><td class="num">${fmt(C.categories.reduce((s, c) => s + c.placedT, 0))} t</td>
            <td class="num">${fmt(C.categories.reduce((s, c) => s + targetT(c), 0), 1)} t</td><td class="num">${fmt(total(), 2)} t</td><td></td></tr></tfoot>
        </table>
        <p class="muted" style="font-size:.85rem">The producer enters its placed-on-market tonnage. Phero supplies the collected tonnage.</p>

        <h2>3. Where the material went</h2>
        <table class="tbl">
          <thead><tr><th>Destination</th><th>Route</th><th class="num">Tonnes</th></tr></thead>
          <tbody>${C.destinations.map((d) => `<tr><td>${d.name}</td><td>${d.kind}</td><td class="num">${fmt(d.t, 2)} t</td></tr>`).join("")}</tbody>
        </table>
        <p>${fmt(recycled, 2)} t went to recycling. Multilayer sachets that cannot be recycled (${fmt(energy, 2)} t) went to energy recovery, which the guidelines accept as an end-of-life route <span class="cite">[G-3]</span>.</p>

        <h2>4. Collected by SKU</h2>
        <table class="tbl">
          <thead><tr><th>SKU</th><th>Pack</th><th>Category</th><th class="num">Collected</th></tr></thead>
          <tbody>${C.skus.map((s) => `<tr><td>${s.sku}</td><td>${s.pack}</td><td>${s.cat}</td><td class="num">${fmt(s.t, 2)} t</td></tr>`).join("")}</tbody>
        </table>
        <p class="muted" style="font-size:.85rem">How we attribute weight: each batch is billed by its weight on the scale, and its kg is split across brands by their weight share in the mat sample (item count × unit weight per SKU). Items we cannot attribute are reported as unattributed. We never assign them to a brand by guessing.</p>

        <h2>5. Evidence and audit trail</h2>
        <dl class="doc-meta">
          <div><dt>Verified drop-offs</dt><dd>${fmt(ev.dropoffs)}</dd></div>
          <div><dt>Ledger entries</dt><dd class="mono">seq ${fmt(ev.firstSeq)} – ${fmt(ev.lastSeq)}</dd></div>
          <div><dt>Last entry hash</dt><dd class="mono hash">${ev.lastHash}</dd></div>
          <div><dt>Published daily root</dt><dd class="mono hash">${ev.dailyRoot}</dd></div>
        </dl>
        <p>Every drop-off links to its photos, GPS position, typed weight and scale-photo reading, the fraud checks it passed and its payout. Anyone can recompute the hash chain with <span class="mono">GET /ledger/verify</span> and check it against the daily root we publish.</p>

        <h2>Sources</h2>
        <ol class="doc-refs">
          <li><b>[G-1]</b> EPR Guidelines for Plastic Waste Management, 2026 (gazetted 13 Aug 2026): collection and recycling targets.</li>
          <li><b>[G-2]</b> Same guidelines: waste collected by local authorities is excluded from producer targets.</li>
          <li><b>[G-3]</b> Same guidelines: reuse, recycling, reprocessing and energy recovery as accepted routes.</li>
        </ol>
        <p class="doc-note">In the build, each citation links to the exact clause, which the EPR agent retrieves from the official text.</p>
      </article>`;
    },
    after(root) {
      root.querySelector("#btnPrint").addEventListener("click", () => window.print());
    },
  });
})(window.Phero);
