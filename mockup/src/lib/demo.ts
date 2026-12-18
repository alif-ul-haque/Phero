import type { Photo } from "@/api/port";

/* The drawn demo pictures in public/demo (made by ml/src/phero_ml/demo_photos.py). */

export interface DemoSet {
  id: string;
  kind: "clean" | "again" | "weight" | "blurred";
  mat: string;
  scale: string;
  kg: string;
  retake?: string;
}

export const demoUrl = (name: string) => `${import.meta.env.BASE_URL}demo/${name}`;

export const demoSets = async (): Promise<DemoSet[]> => (await fetch(demoUrl("sets.json"))).json();

export async function demoPhoto(name: string): Promise<Photo> {
  const blob = await (await fetch(demoUrl(name))).blob();
  return { blob, src: demoUrl(name), demo: name };
}
