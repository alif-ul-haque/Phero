import { useId } from "react";
import { useTranslation } from "react-i18next";
import { DATA, type MatItem } from "@/data/sample";

/* Hand-drawn SVG stand-in for the shop's mat photo, with the detector's
   boxes optionally drawn on top. No real images are needed. */

const FONT = "Inter, Arial, sans-serif";

function Sachet({ it, label, color }: { it: MatItem; label: string; color: string }) {
  const x = it.cx - it.w / 2;
  const y = it.cy - it.h / 2;
  return (
    <>
      <rect x={x} y={y} width={it.w} height={it.h} rx={3} fill={color} />
      <rect x={x} y={y} width={it.w} height={5} fill="rgba(255,255,255,.35)" />
      <rect x={x} y={y + it.h - 5} width={it.w} height={5} fill="rgba(255,255,255,.35)" />
      <rect x={x + 4} y={it.cy - 8} width={it.w - 8} height={16} rx={2} fill="rgba(255,255,255,.88)" />
      <text x={it.cx} y={it.cy + 3.5} fontSize={8} fontWeight={700} textAnchor="middle" fontFamily={FONT} fill={color}>
        {label}
      </text>
      <path d={`M${x + 3} ${y + 11} L${x + it.w - 4} ${y + it.h * 0.36}`} stroke="rgba(0,0,0,.14)" strokeWidth={1.6} />
      <path d={`M${x + 6} ${y + it.h - 12} L${x + it.w - 3} ${y + it.h - 20}`} stroke="rgba(255,255,255,.3)" strokeWidth={1.6} />
    </>
  );
}

function Film({ it }: { it: MatItem }) {
  const rx = it.w / 2;
  const ry = it.h / 2;
  return (
    <>
      <ellipse cx={it.cx} cy={it.cy} rx={rx} ry={ry} fill="rgba(214,224,240,.85)" stroke="rgba(120,140,170,.7)" strokeWidth={1.2} />
      <path d={`M${it.cx - rx + 8} ${it.cy - 4} q${rx * 0.5} -12 ${rx} 0 t${rx - 10} 2`} fill="none" stroke="rgba(110,130,160,.55)" strokeWidth={1.2} />
      <path d={`M${it.cx - rx + 14} ${it.cy + 9} q${rx * 0.6} 9 ${rx * 1.3} -2`} fill="none" stroke="rgba(255,255,255,.8)" strokeWidth={1.6} />
    </>
  );
}

function Bottle({ it, color }: { it: MatItem; color: string }) {
  const x = it.cx - it.w / 2;
  const y = it.cy - it.h / 2;
  const nw = it.w * 0.45;
  return (
    <>
      <rect x={x} y={y + 14} width={it.w} height={it.h - 14} rx={8} fill="#cfeaf7" stroke="#7fb8d6" strokeWidth={1.2} />
      <rect x={it.cx - nw / 2} y={y + 4} width={nw} height={12} fill="#cfeaf7" stroke="#7fb8d6" strokeWidth={1.2} />
      <rect x={it.cx - nw / 2 - 1} y={y} width={nw + 2} height={6} rx={1.5} fill="#2f7fd8" />
      <rect x={x} y={it.cy + 2} width={it.w} height={18} fill={color} opacity={0.9} />
      <path d={`M${x + 5} ${y + 22} V${y + it.h - 8}`} stroke="rgba(255,255,255,.9)" strokeWidth={2.4} />
    </>
  );
}

function Cup({ it }: { it: MatItem }) {
  const x = it.cx - it.w / 2;
  const y = it.cy - it.h / 2;
  return (
    <>
      <path d={`M${x} ${y + 4} L${x + it.w} ${y + 4} L${x + it.w - 8} ${y + it.h} L${x + 8} ${y + it.h} Z`} fill="#fbe3c8" stroke="#c26a1b" strokeWidth={1.2} />
      <ellipse cx={it.cx} cy={y + 4} rx={it.w / 2} ry={4} fill="#fff6ea" stroke="#c26a1b" strokeWidth={1.2} />
    </>
  );
}

function Straw({ it }: { it: MatItem }) {
  const x = it.cx - it.w / 2;
  const y = it.cy - it.h / 2;
  const stripes = [];
  for (let i = 6; i < it.h; i += 10) stripes.push(<rect key={i} x={x} y={y + i} width={it.w} height={4} fill="#fff" opacity={0.8} />);
  return (
    <>
      <rect x={x} y={y} width={it.w} height={it.h} rx={it.w / 2} fill="#f08cb8" />
      {stripes}
    </>
  );
}

function Item({ it }: { it: MatItem }) {
  const b = it.brand ? DATA.brands[it.brand] : null;
  let body;
  if (it.cls === "sachet_packet") {
    const label = b && it.brand !== "unknown" ? b.name.toUpperCase().slice(0, 7) : "· · ·";
    body = <Sachet it={it} label={label} color={b ? b.color : "#9aa5a0"} />;
  } else if (it.cls === "polythene_film") body = <Film it={it} />;
  else if (it.cls === "pet_bottle") body = <Bottle it={it} color={b ? b.color : "#7fc4e8"} />;
  else if (it.cls === "cup_container") body = <Cup it={it} />;
  else body = <Straw it={it} />;
  return <g transform={`rotate(${it.r} ${it.cx} ${it.cy})`}>{body}</g>;
}

function DetectionBox({ it }: { it: MatItem }) {
  const a = (Math.abs(it.r) * Math.PI) / 180;
  const hw = (it.w * Math.cos(a) + it.h * Math.sin(a)) / 2 + 3;
  const hh = (it.w * Math.sin(a) + it.h * Math.cos(a)) / 2 + 3;
  const x = it.cx - hw;
  const y = it.cy - hh;
  const cls = DATA.classes[it.cls];
  const unknown = it.brand === "unknown";
  const color = unknown ? "#d64545" : cls.color;
  const name = it.brand && !unknown ? DATA.brands[it.brand].name : unknown ? "unknown" : cls.en.split(" ")[0].toLowerCase();
  const score = it.brand ? (it.bconf ?? it.conf) : it.conf;
  const text = `${name} ${score.toFixed(2)}`;
  const tw = text.length * 5.3 + 8;
  const ty = Math.max(y - 13, 1);
  return (
    <>
      <rect x={x} y={y} width={hw * 2} height={hh * 2} rx={3} fill="none" stroke={color} strokeWidth={2} strokeDasharray={unknown ? "5 3" : undefined} />
      <rect x={x - 1} y={ty} width={tw} height={13} rx={2} fill={color} />
      <text x={x + 3} y={ty + 9.5} fontSize={9} fontWeight={600} fill="#fff" fontFamily={FONT}>
        {text}
      </text>
    </>
  );
}

function Marker({ x, y }: { x: number; y: number }) {
  return (
    <>
      <rect x={x} y={y} width={34} height={34} fill="#111" />
      <rect x={x + 6} y={y + 6} width={22} height={22} fill="#fff" />
      <rect x={x + 10} y={y + 10} width={7} height={7} fill="#111" />
      <rect x={x + 17} y={y + 17} width={7} height={7} fill="#111" />
    </>
  );
}

/** variant B is the same batch laid out differently (mirrored), i.e. a second, distinct photo. */
export function MatPhoto({ boxes = false, variant = "A", className }: { boxes?: boolean; variant?: "A" | "B"; className?: string }) {
  const { t } = useTranslation();
  const id = useId().replace(/:/g, "");
  const items: MatItem[] = variant === "A" ? [...DATA.dropoff.items] : DATA.dropoff.items.map((it) => ({ ...it, cx: 600 - it.cx, r: -it.r }));
  return (
    <svg viewBox="0 0 600 420" className={className} role="img" aria-label={t("app.matAlt")}>
      <defs>
        <pattern id={`${id}g`} width={30} height={30} patternUnits="userSpaceOnUse">
          <path d="M30 0H0V30" fill="none" stroke="rgba(15,123,95,.13)" strokeWidth={1} />
        </pattern>
        <radialGradient id={`${id}v`} cx="50%" cy="45%" r="75%">
          <stop offset="60%" stopColor="#000" stopOpacity={0} />
          <stop offset="100%" stopColor="#000" stopOpacity={0.22} />
        </radialGradient>
      </defs>
      <rect width={600} height={420} fill="#e3ece6" />
      <rect width={600} height={420} fill={`url(#${id}g)`} />
      <rect x={6} y={6} width={588} height={408} fill="none" stroke="rgba(15,123,95,.35)" strokeWidth={2} />
      <Marker x={12} y={12} />
      <Marker x={554} y={12} />
      <Marker x={12} y={374} />
      <Marker x={554} y={374} />
      {Array.from({ length: 10 }, (_, i) => (
        <rect key={i} x={250 + i * 10} y={396} width={10} height={7} fill={i % 2 ? "#fff" : "#111"} stroke="#111" strokeWidth={0.6} />
      ))}
      <text x={300} y={416} fontSize={8} textAnchor="middle" fill="#334" fontFamily={FONT}>
        10 cm
      </text>
      <text x={58} y={404} fontSize={10} fontWeight={700} fill="rgba(15,123,95,.5)" fontFamily={FONT}>
        PHERO MAT · A2
      </text>
      {items.map((it, i) => (
        <Item key={i} it={it} />
      ))}
      {boxes && items.map((it, i) => <DetectionBox key={i} it={it} />)}
      <rect width={600} height={420} fill={`url(#${id}v)`} />
    </svg>
  );
}

export function ScalePhoto({ kg = DATA.dropoff.sampleKg, className }: { kg?: number; className?: string }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 600 420" className={className} role="img" aria-label="Digital scale display">
      <defs>
        <linearGradient id={`${id}w`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#b98a5e" />
          <stop offset="1" stopColor="#8f6640" />
        </linearGradient>
      </defs>
      <rect width={600} height={420} fill={`url(#${id}w)`} />
      <rect x={100} y={70} width={400} height={290} rx={26} fill="#e9ecef" stroke="#c3c9ce" strokeWidth={2} />
      <rect x={125} y={88} width={350} height={150} rx={16} fill="#cfd5da" />
      <ellipse cx={300} cy={160} rx={120} ry={58} fill="rgba(214,224,240,.95)" stroke="rgba(110,130,160,.7)" strokeWidth={2} />
      <path d="M215 150 q40 -30 90 -8 t80 4" fill="none" stroke="rgba(110,130,160,.6)" strokeWidth={2} />
      <path d="M240 186 q50 18 110 -2" fill="none" stroke="#fff" strokeWidth={3} />
      <rect x={200} y={258} width={200} height={70} rx={10} fill="#18231f" />
      <text x={372} y={310} fontSize={46} fontWeight={700} textAnchor="end" fill="#7dffb4" fontFamily="Consolas, 'Courier New', monospace" letterSpacing={3}>
        {kg.toFixed(2)}
      </text>
      <text x={380} y={310} fontSize={16} fill="#7dffb4" fontFamily={FONT}>
        kg
      </text>
      <circle cx={150} cy={300} r={12} fill="#d64545" />
      <circle cx={450} cy={300} r={12} fill="#9aa5a0" />
      <text x={300} y={350} fontSize={11} textAnchor="middle" fill="#7b858c" fontFamily={FONT}>
        DIGITAL SCALE · 30 kg
      </text>
    </svg>
  );
}
