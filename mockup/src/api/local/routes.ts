import type { Bin, PackType, StreamDestination } from "../port";

/* A simple van route for the demo without a server: always go to the nearest shop next.
   The server plans with a better method (OR-Tools). The depot and the partners are made up,
   the same as in the sample data of the server. */

type Point = { lat: number; lng: number };

export const DEPOT = { van: "Phero Pickup Van 01", lat: 23.8103, lng: 90.4125 };

const PARTNERS: (Point & { id: string; name: string; kind: StreamDestination["destination_kind"]; pack: PackType; price: string })[] = [
  { id: "recycler-c", name: "Recycler C (PET)", kind: "recycler", lat: 23.8901, lng: 90.4012, pack: "pet", price: "35.00" },
  { id: "recycler-a", name: "Recycler A (Mono-Film)", kind: "recycler", lat: 23.7812, lng: 90.349, pack: "mono_film", price: "22.00" },
  { id: "partner-b", name: "Partner B (Cement Kiln Energy Recovery)", kind: "energy_recovery", lat: 23.921, lng: 90.312, pack: "multilayer", price: "14.00" },
];

function km(a: Point, b: Point) {
  const rad = Math.PI / 180;
  const h = Math.sin(((b.lat - a.lat) * rad) / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(((b.lng - a.lng) * rad) / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

export function nearestFirst(bins: Bin[]): { stops: Bin[]; km: number } {
  const left = [...bins];
  const stops: Bin[] = [];
  let here: Point = DEPOT;
  let total = 0;
  while (left.length) {
    const next = left.reduce((best, b) => (km(here, b) < km(here, best) ? b : best));
    left.splice(left.indexOf(next), 1);
    stops.push(next);
    total += km(here, next);
    here = next;
  }
  return { stops, km: total + km(here, DEPOT) };
}

export const streams = (last: Point): StreamDestination[] =>
  PARTNERS.map((p) => ({
    pack_type: p.pack, destination_id: p.id, destination_name: p.name, destination_kind: p.kind, distance_km: km(last, p).toFixed(2), price_bdt_per_kg: p.price,
  }));
