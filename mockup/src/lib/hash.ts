/* SHA-256 helpers. crypto.subtle only exists on https and localhost, so there is a
   small non-cryptographic fallback for plain-http LAN testing on a phone. */

const hex = (buf: ArrayBuffer) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");

function fallback(bytes: Uint8Array): string {
  // 8 rounds of FNV-1a with different seeds, giving 64 hex characters
  let out = "";
  for (let round = 0; round < 8; round++) {
    let h = (0x811c9dc5 ^ (round * 0x9e3779b1)) >>> 0;
    for (const b of bytes) {
      h ^= b;
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    out += h.toString(16).padStart(8, "0");
  }
  return out;
}

export async function sha256(data: string | ArrayBuffer): Promise<string> {
  const bytes = typeof data === "string" ? new TextEncoder().encode(data) : new Uint8Array(data);
  if (globalThis.crypto?.subtle) return hex(await crypto.subtle.digest("SHA-256", bytes));
  return fallback(bytes);
}

export const hashFile = async (file: Blob) => sha256(await file.arrayBuffer());

/** Random token for share links and one-time codes. */
export function randomToken(len = 16) {
  const a = new Uint8Array(len);
  crypto.getRandomValues(a);
  return [...a].map((b) => (b % 36).toString(36)).join("");
}

export function otpCode() {
  const a = new Uint32Array(1);
  crypto.getRandomValues(a);
  return String(100000 + (a[0] % 900000));
}

/** Keep digits only, so "01712-344521" and "01712344521" match. */
export const normPhone = (p: string) => p.replace(/\D/g, "");

/** A first password that is easy to read out: no 0/O or 1/l. */
export function randomPassword(len = 12) {
  const letters = "abcdefghijkmnpqrstuvwxyz23456789"; // 32 signs, so every one is equally likely
  const a = new Uint8Array(len);
  crypto.getRandomValues(a);
  return [...a].map((b) => letters[b % letters.length]).join("");
}

/** A random UUID. crypto.randomUUID only exists on https and localhost. */
export function uuid() {
  const a = crypto.getRandomValues(new Uint8Array(16));
  a[6] = (a[6] & 0x0f) | 0x40;
  a[8] = (a[8] & 0x3f) | 0x80;
  return hex(a.buffer).replace(/(.{8})(.{4})(.{4})(.{4})(.{12})/, "$1-$2-$3-$4-$5");
}
