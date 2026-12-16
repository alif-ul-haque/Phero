/* Photo capture helpers for the shop app (build plan §8.2, FR-DROP-02/03).
   - readExifTime: the time the camera wrote into the JPEG, read BEFORE compressing (compressing
     drops EXIF). Sent as exif_taken_at so the server can spot an old photo (EXIF_TIME_SKEW).
   - compressImage: long side at most 1600 px, JPEG quality 0.8 (about 300 to 500 KB).
   - getPosition: GPS with a 10 s timeout; missing GPS is allowed (the server warns, GPS_MISSING).
   - newIdempotencyKey: a UUID made when the form opens and reused on a resubmit, so a retried
     upload never records the drop-off twice. */

/** "2026:12:16 14:03:22" in the photo's EXIF → "2026-12-16T14:03:22+06:00" (the phone's own zone). */
export async function readExifTime(file: Blob): Promise<string | undefined> {
  const v = new DataView(await file.slice(0, 256 * 1024).arrayBuffer());
  if (v.byteLength < 4 || v.getUint16(0) !== 0xffd8) return undefined; // not a JPEG
  let off = 2;
  while (off + 4 <= v.byteLength) {
    const marker = v.getUint16(off);
    if ((marker & 0xff00) !== 0xff00 || marker === 0xffda) return undefined; // bad data, or image data starts
    const size = v.getUint16(off + 2);
    if (marker === 0xffe1 && off + 10 <= v.byteLength && v.getUint32(off + 4) === 0x45786966 /* "Exif" */) return exifTime(v, off + 10);
    off += 2 + size;
  }
  return undefined;
}

function exifTime(v: DataView, tiff: number): string | undefined {
  if (tiff + 8 > v.byteLength) return undefined;
  const little = v.getUint16(tiff) === 0x4949; // "II" = little-endian, "MM" = big-endian
  const fits = (o: number, n: number) => tiff + o + n <= v.byteLength;
  const u16 = (o: number) => v.getUint16(tiff + o, little);
  const u32 = (o: number) => v.getUint32(tiff + o, little);

  /** tag → offset of its 12-byte entry */
  const entries = (ifd: number) => {
    const map = new Map<number, number>();
    if (!fits(ifd, 2)) return map;
    const n = u16(ifd);
    for (let i = 0; i < n && fits(ifd + 2 + i * 12, 12); i++) map.set(u16(ifd + 2 + i * 12), ifd + 2 + i * 12);
    return map;
  };
  const text = (entry: number) => {
    const count = u32(entry + 4);
    const at = count > 4 ? u32(entry + 8) : entry + 8;
    if (!fits(at, count)) return undefined;
    let s = "";
    for (let i = 0; i < count; i++) {
      const c = v.getUint8(tiff + at + i);
      if (!c) break;
      s += String.fromCharCode(c);
    }
    return s;
  };

  const ifd0 = entries(u32(4));
  let raw: string | undefined;
  const exifIfd = ifd0.get(0x8769);
  if (exifIfd !== undefined) {
    const exif = entries(u32(exifIfd + 8));
    const e = exif.get(0x9003) ?? exif.get(0x9004); // DateTimeOriginal, else DateTimeDigitized
    if (e !== undefined) raw = text(e);
  }
  if (!raw && ifd0.has(0x0132)) raw = text(ifd0.get(0x0132)!); // DateTime
  const m = raw?.match(/^(\d{4}):(\d{2}):(\d{2}) (\d{2}):(\d{2}):(\d{2})/);
  if (!m || m[1] === "0000") return undefined;
  const zone = -new Date().getTimezoneOffset();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}:${m[6]}${zone >= 0 ? "+" : "-"}${pad(Math.floor(Math.abs(zone) / 60))}:${pad(Math.abs(zone) % 60)}`;
}

/** Resize so the long side is at most `maxSide` px and re-encode as JPEG. Keeps the file as is if
    this browser cannot decode it (the server still checks type and size). */
export async function compressImage(file: Blob, maxSide = 1600, quality = 0.8): Promise<Blob> {
  const bmp = await createImageBitmap(file, { imageOrientation: "from-image" }).catch(() => null);
  if (!bmp) return file;
  const scale = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bmp.width * scale);
  canvas.height = Math.round(bmp.height * scale);
  canvas.getContext("2d")!.drawImage(bmp, 0, 0, canvas.width, canvas.height);
  bmp.close();
  return new Promise((resolve) => canvas.toBlob((b) => resolve(b ?? file), "image/jpeg", quality));
}

export interface Position {
  lat: number;
  lng: number;
  accuracyM: number;
}

/** The phone's position, or undefined if GPS is off, refused, or takes longer than `timeoutMs`. */
export function getPosition(timeoutMs = 10_000): Promise<Position | undefined> {
  return new Promise((resolve) => {
    if (!("geolocation" in navigator)) return resolve(undefined);
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude, accuracyM: p.coords.accuracy }),
      () => resolve(undefined),
      { enableHighAccuracy: true, timeout: timeoutMs, maximumAge: 60_000 },
    );
  });
}

/** A random UUID (version 4). Built from getRandomValues, which also works on a plain-http LAN
    address where crypto.randomUUID is missing (testing on a phone with `vite --host`). */
export function newIdempotencyKey(): string {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}
