import type { ReactNode } from "react";
import { MapContainer, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";

/** A map of Dhaka that shows all the given points. Load it only on pages that need it: Leaflet is big. */
export const CityMap = ({ points, children }: { points: { lat: number; lng: number }[]; children: ReactNode }) => (
  <MapContainer
    bounds={points.map((p) => [p.lat, p.lng] as [number, number])}
    boundsOptions={{ padding: [30, 30], maxZoom: 14 }}
    scrollWheelZoom={false}
    className="z-0 h-80 overflow-hidden rounded-[10px] border"
  >
    <TileLayer
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
    />
    {children}
  </MapContainer>
);
