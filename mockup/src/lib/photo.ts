import type { Photo } from "@/api/port";

/* Gets a camera photo ready to send (buildplan §8.2): read the capture time, then make it smaller. */

const LONG_SIDE = 1600;
const QUALITY = 0.8;

/** DateTimeOriginal from the EXIF data of a JPEG, or undefined. Looks at the first 128 KB only. */
export async function takenAt(file: Blob): Promise<string | undefined> {
  const view = new DataView(await file.slice(0, 131072).arrayBuffer());
  try {
    if (view.getUint16(0) !== 0xffd8) return undefined;
    let at = 2;
    while (view.getUint8(at) === 0xff) {
      const size = view.getUint16(at + 2);
      if (view.getUint16(at) === 0xffe1 && view.getUint32(at + 4) === 0x45786966) return readExif(view, at + 10);
      at += 2 + size;
    }
  } catch {
    /* cut off or damaged: the photo has no readable time */
  }
  return undefined;
}

function readExif(view: DataView, start: number): string | undefined {
  const little = view.getUint16(start) === 0x4949;
  const u16 = (at: number) => view.getUint16(start + at, little);
  const u32 = (at: number) => view.getUint32(start + at, little);
  const find = (folder: number, tag: number) => {
    for (let i = 0; i < u16(folder); i++) if (u16(folder + 2 + i * 12) === tag) return folder + 2 + i * 12;
    return undefined;
  };
  const text = (entry: number) => {
    const from = u32(entry + 8);
    return Array.from({ length: u32(entry + 4) - 1 }, (_, i) => String.fromCharCode(view.getUint8(start + from + i))).join("");
  };
  const pointer = find(u32(4), 0x8769);
  const exif = pointer && u32(pointer + 8);
  const when = exif && find(exif, 0x9003);
  const m = when && /^(\d{4}):(\d\d):(\d\d) (\d\d:\d\d:\d\d)$/.exec(text(when));
  // The camera writes local time without a zone. The phone that sends it is in the same zone.
  return m ? new Date(`${m[1]}-${m[2]}-${m[3]}T${m[4]}`).toISOString() : undefined;
}

async function draw(file: Blob, side: number, quality: number): Promise<Blob> {
  const picture = await createImageBitmap(file, { imageOrientation: "from-image" });
  const scale = Math.min(1, side / Math.max(picture.width, picture.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(picture.width * scale);
  canvas.height = Math.round(picture.height * scale);
  canvas.getContext("2d")!.drawImage(picture, 0, 0, canvas.width, canvas.height);
  picture.close();
  return new Promise((ok, no) => canvas.toBlob((b) => (b ? ok(b) : no(new Error("no picture"))), "image/jpeg", quality));
}

/** A photo from the camera or the gallery. */
export async function fromCamera(file: File): Promise<Photo> {
  const time = await takenAt(file);
  const blob = await draw(file, LONG_SIDE, QUALITY);
  return { blob, src: URL.createObjectURL(blob), takenAt: time };
}

/** A small copy that fits in the browser's storage. */
export async function thumbnail(blob: Blob): Promise<string> {
  const small = await draw(blob, 640, 0.6);
  return new Promise((ok) => {
    const reader = new FileReader();
    reader.onload = () => ok(String(reader.result));
    reader.readAsDataURL(small);
  });
}
