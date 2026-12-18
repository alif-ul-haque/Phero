// Records what the real models see on the demo pictures, so that the app can also show them
// without a server (VITE_DATA_MODE=local). Run from mockup/ against a freshly seeded backend:
//   npm run record:demo
import { readFileSync, writeFileSync } from "node:fs";
import { randomUUID } from "node:crypto";

const API = `${process.env.VITE_API_URL ?? "http://localhost:8000"}/api/v1`;
const folder = new URL("../public/demo/", import.meta.url);
const sets = JSON.parse(readFileSync(new URL("sets.json", folder), "utf8"));
const phone = "01711000014";

async function call(path, body, token) {
  const json = body && !(body instanceof FormData);
  const answer = await fetch(API + path, {
    method: body ? "POST" : "GET",
    headers: { ...(json && { "Content-Type": "application/json" }), ...(token && { Authorization: `Bearer ${token}` }) },
    body: json ? JSON.stringify(body) : body,
  });
  if (!answer.ok) throw new Error(`${path}: ${answer.status} ${await answer.text()}`);
  return answer;
}

const otp = await (await call("/auth/otp/request", { phone })).json();
const { access_token: token } = await (await call("/auth/otp/verify", { phone, code: otp.simulated_code })).json();
const shop = await (await call("/shops/me", null, token)).json();
const collectors = (await (await call("/collectors", null, token)).json()).items;
const photo = (name) => new Blob([readFileSync(new URL(name, folder))], { type: "image/jpeg" });

const seen = {};
async function remember(name, id) {
  await (await call(`/dropoffs/${id}/events`, null, token)).text(); // ends when there is a result
  const d = await (await call(`/dropoffs/${id}`, null, token)).json();
  const scale = d.checks.find((c) => c.code === "SCALE_MISMATCH")?.value ?? null;
  seen[name] = {
    status: d.status,
    reasons: d.decision.reasons,
    scale,
    detections: d.detections.map((x) => ({ ...x, conf: +x.conf.toFixed(2), box: x.box.map((v) => +v.toFixed(4)), brand_conf: x.brand_conf && +x.brand_conf.toFixed(2) })),
    shares: d.shares.map(({ kg, ...rest }) => rest),
  };
  console.log(name, d.status, d.detections.length, "items");
}

for (const [n, set] of sets.entries()) {
  const form = new FormData();
  form.append("mat_photo", photo(set.mat), "mat.jpg");
  form.append("scale_photo", photo(set.scale), "scale.jpg");
  const fields = { collector_phone: collectors[n].phone, typed_kg: set.kg, reward: "bkash", idempotency_key: randomUUID(), gps_lat: shop.lat, gps_lng: shop.lng };
  for (const [k, v] of Object.entries(fields)) form.append(k, String(v));
  const { id } = await (await call("/dropoffs", form, token)).json();
  await remember(set.mat, id);
  if (set.retake) {
    const again = new FormData();
    again.append("mat_photo", photo(set.retake), "mat.jpg");
    await call(`/dropoffs/${id}/retake`, again, token);
    await remember(set.retake, id);
  }
}
writeFileSync(new URL("../src/data/demo-seen.json", import.meta.url), JSON.stringify(seen) + "\n");
