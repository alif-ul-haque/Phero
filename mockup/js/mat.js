/* Drawn illustrations for the mockup: the Phero mat sample photo (with
   optional detection boxes) and the scale-display photo. Plain SVG strings,
   no images needed, so the mockup works offline. */
window.PheroArt = (function () {
  const D = window.PHERO_DATA;
  let uid = 0;

  function sachet(it, label, color) {
    const x = it.cx - it.w / 2, y = it.cy - it.h / 2;
    return `
      <rect x="${x}" y="${y}" width="${it.w}" height="${it.h}" rx="3" fill="${color}"/>
      <rect x="${x}" y="${y}" width="${it.w}" height="5" fill="rgba(255,255,255,.35)"/>
      <rect x="${x}" y="${y + it.h - 5}" width="${it.w}" height="5" fill="rgba(255,255,255,.35)"/>
      <rect x="${x + 4}" y="${it.cy - 8}" width="${it.w - 8}" height="16" rx="2" fill="rgba(255,255,255,.88)"/>
      <text x="${it.cx}" y="${it.cy + 3.5}" font-size="8" font-weight="700" text-anchor="middle"
            font-family="Inter, Arial, sans-serif" fill="${color}">${label}</text>
      <path d="M${x + 3} ${y + 11} L${x + it.w - 4} ${y + it.h * 0.36}" stroke="rgba(0,0,0,.14)" stroke-width="1.6"/>
      <path d="M${x + 6} ${y + it.h - 12} L${x + it.w - 3} ${y + it.h - 20}" stroke="rgba(255,255,255,.3)" stroke-width="1.6"/>`;
  }

  function film(it) {
    const rx = it.w / 2, ry = it.h / 2;
    return `
      <ellipse cx="${it.cx}" cy="${it.cy}" rx="${rx}" ry="${ry}" fill="rgba(214,224,240,.85)" stroke="rgba(120,140,170,.7)" stroke-width="1.2"/>
      <path d="M${it.cx - rx + 8} ${it.cy - 4} q${rx * 0.5} -12 ${rx} 0 t${rx - 10} 2" fill="none" stroke="rgba(110,130,160,.55)" stroke-width="1.2"/>
      <path d="M${it.cx - rx + 14} ${it.cy + 9} q${rx * 0.6} 9 ${rx * 1.3} -2" fill="none" stroke="rgba(255,255,255,.8)" stroke-width="1.6"/>`;
  }

  function bottle(it, color) {
    const x = it.cx - it.w / 2, y = it.cy - it.h / 2;
    const nw = it.w * 0.45;
    return `
      <rect x="${x}" y="${y + 14}" width="${it.w}" height="${it.h - 14}" rx="8" fill="#cfeaf7" stroke="#7fb8d6" stroke-width="1.2"/>
      <rect x="${it.cx - nw / 2}" y="${y + 4}" width="${nw}" height="12" fill="#cfeaf7" stroke="#7fb8d6" stroke-width="1.2"/>
      <rect x="${it.cx - nw / 2 - 1}" y="${y}" width="${nw + 2}" height="6" rx="1.5" fill="#2f7fd8"/>
      <rect x="${x}" y="${it.cy + 2}" width="${it.w}" height="18" fill="${color}" opacity=".9"/>
      <path d="M${x + 5} ${y + 22} V${y + it.h - 8}" stroke="rgba(255,255,255,.9)" stroke-width="2.4"/>`;
  }

  function cup(it) {
    const x = it.cx - it.w / 2, y = it.cy - it.h / 2;
    return `
      <path d="M${x} ${y + 4} L${x + it.w} ${y + 4} L${x + it.w - 8} ${y + it.h} L${x + 8} ${y + it.h} Z" fill="#fbe3c8" stroke="#c26a1b" stroke-width="1.2"/>
      <ellipse cx="${it.cx}" cy="${y + 4}" rx="${it.w / 2}" ry="4" fill="#fff6ea" stroke="#c26a1b" stroke-width="1.2"/>`;
  }

  function straw(it) {
    const x = it.cx - it.w / 2, y = it.cy - it.h / 2;
    let stripes = "";
    for (let i = 6; i < it.h; i += 10) stripes += `<rect x="${x}" y="${y + i}" width="${it.w}" height="4" fill="#fff" opacity=".8"/>`;
    return `<rect x="${x}" y="${y}" width="${it.w}" height="${it.h}" rx="${it.w / 2}" fill="#f08cb8"/>${stripes}`;
  }

  function drawItem(it) {
    const b = it.brand ? D.brands[it.brand] : null;
    let body;
    if (it.cls === "sachet_packet") {
      const label = b && it.brand !== "unknown" ? b.name.toUpperCase().slice(0, 7) : "· · ·";
      body = sachet(it, label, b ? b.color : "#9aa5a0");
    } else if (it.cls === "polythene_film") body = film(it);
    else if (it.cls === "pet_bottle") body = bottle(it, b ? b.color : "#7fc4e8");
    else if (it.cls === "cup_container") body = cup(it);
    else body = straw(it);
    return `<g transform="rotate(${it.r} ${it.cx} ${it.cy})">${body}</g>`;
  }

  function drawBox(it) {
    const a = (Math.abs(it.r) * Math.PI) / 180;
    const hw = (it.w * Math.cos(a) + it.h * Math.sin(a)) / 2 + 3;
    const hh = (it.w * Math.sin(a) + it.h * Math.cos(a)) / 2 + 3;
    const x = it.cx - hw, y = it.cy - hh;
    const cls = D.classes[it.cls];
    const unknown = it.brand === "unknown";
    const color = unknown ? "#d64545" : cls.color;
    const name = it.brand && !unknown ? D.brands[it.brand].name : unknown ? "unknown" : cls.en.split(" ")[0].toLowerCase();
    const score = it.brand ? it.bconf : it.conf;
    const text = `${name} ${score.toFixed(2)}`;
    const tw = text.length * 5.3 + 8;
    const ty = Math.max(y - 13, 1);
    return `
      <rect x="${x}" y="${y}" width="${hw * 2}" height="${hh * 2}" rx="3" fill="none" stroke="${color}" stroke-width="2"
            ${unknown ? 'stroke-dasharray="5 3"' : ""}/>
      <rect x="${x - 1}" y="${ty}" width="${tw}" height="13" rx="2" fill="${color}"/>
      <text x="${x + 3}" y="${ty + 9.5}" font-size="9" font-weight="600" fill="#fff" font-family="Inter, Arial, sans-serif">${text}</text>`;
  }

  function marker(x, y) {
    return `
      <rect x="${x}" y="${y}" width="34" height="34" fill="#111"/>
      <rect x="${x + 6}" y="${y + 6}" width="22" height="22" fill="#fff"/>
      <rect x="${x + 10}" y="${y + 10}" width="7" height="7" fill="#111"/>
      <rect x="${x + 17}" y="${y + 17}" width="7" height="7" fill="#111"/>`;
  }

  // Mat sample photo. opts.boxes draws the detector output on top.
  function mat(opts = {}) {
    const id = "m" + ++uid;
    const items = D.dropoff.items;
    let scaleBar = "";
    for (let i = 0; i < 10; i++) {
      scaleBar += `<rect x="${250 + i * 10}" y="396" width="10" height="7" fill="${i % 2 ? "#fff" : "#111"}" stroke="#111" stroke-width=".6"/>`;
    }
    return `
    <svg viewBox="0 0 600 420" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Plastic items spread on the Phero mat">
      <defs>
        <pattern id="${id}g" width="30" height="30" patternUnits="userSpaceOnUse">
          <path d="M30 0H0V30" fill="none" stroke="rgba(15,123,95,.13)" stroke-width="1"/>
        </pattern>
        <radialGradient id="${id}v" cx="50%" cy="45%" r="75%">
          <stop offset="60%" stop-color="#000" stop-opacity="0"/>
          <stop offset="100%" stop-color="#000" stop-opacity=".22"/>
        </radialGradient>
      </defs>
      <rect width="600" height="420" fill="#e3ece6"/>
      <rect width="600" height="420" fill="url(#${id}g)"/>
      <rect x="6" y="6" width="588" height="408" fill="none" stroke="rgba(15,123,95,.35)" stroke-width="2"/>
      ${marker(12, 12)}${marker(554, 12)}${marker(12, 374)}${marker(554, 374)}
      ${scaleBar}
      <text x="300" y="416" font-size="8" text-anchor="middle" fill="#334" font-family="Inter, Arial, sans-serif">10 cm</text>
      <text x="58" y="404" font-size="10" font-weight="700" fill="rgba(15,123,95,.5)" font-family="Inter, Arial, sans-serif">PHERO MAT · A2</text>
      ${items.map(drawItem).join("")}
      ${opts.boxes ? items.map(drawBox).join("") : ""}
      <rect width="600" height="420" fill="url(#${id}v)"/>
    </svg>`;
  }

  // Scale-display photo showing a weight in kg.
  function scale(kg = D.dropoff.sampleKg) {
    const id = "s" + ++uid;
    return `
    <svg viewBox="0 0 600 420" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Digital scale display">
      <defs>
        <linearGradient id="${id}w" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#b98a5e"/><stop offset="1" stop-color="#8f6640"/>
        </linearGradient>
      </defs>
      <rect width="600" height="420" fill="url(#${id}w)"/>
      <rect x="100" y="70" width="400" height="290" rx="26" fill="#e9ecef" stroke="#c3c9ce" stroke-width="2"/>
      <rect x="125" y="88" width="350" height="150" rx="16" fill="#cfd5da"/>
      <ellipse cx="300" cy="160" rx="120" ry="58" fill="rgba(214,224,240,.95)" stroke="rgba(110,130,160,.7)" stroke-width="2"/>
      <path d="M215 150 q40 -30 90 -8 t80 4" fill="none" stroke="rgba(110,130,160,.6)" stroke-width="2"/>
      <path d="M240 186 q50 18 110 -2" fill="none" stroke="#fff" stroke-width="3"/>
      <rect x="200" y="258" width="200" height="70" rx="10" fill="#18231f"/>
      <text x="372" y="310" font-size="46" font-weight="700" text-anchor="end" fill="#7dffb4"
            font-family="Consolas, 'Courier New', monospace" letter-spacing="3">${Number(kg).toFixed(2)}</text>
      <text x="380" y="310" font-size="16" fill="#7dffb4" font-family="Inter, Arial, sans-serif">kg</text>
      <circle cx="150" cy="300" r="12" fill="#d64545"/>
      <circle cx="450" cy="300" r="12" fill="#9aa5a0"/>
      <text x="300" y="350" font-size="11" text-anchor="middle" fill="#7b858c" font-family="Inter, Arial, sans-serif">DIGITAL SCALE · 30 kg</text>
    </svg>`;
  }

  return { mat, scale };
})();
