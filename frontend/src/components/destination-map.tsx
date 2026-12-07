"use client";

import "leaflet/dist/leaflet.css";
import { MapContainer, Marker, TileLayer, Popup } from "react-leaflet";
import L from "leaflet";
import Link from "next/link";
import type { Destination } from "@/lib/data";

const markerIcon = L.divIcon({
  className: "",
  html: '<div style="width:22px;height:22px;border-radius:50% 50% 50% 0;background:#203D32;border:3px solid #F8F7F2;transform:rotate(-45deg);box-shadow:0 3px 12px rgba(32,61,50,.25)"><div style="width:6px;height:6px;border-radius:50%;background:#C4A47C;position:absolute;left:5px;top:5px"></div></div>',
  iconSize: [22, 22],
  iconAnchor: [11, 22],
});

export default function DestinationMap({ destinations }: { destinations: Destination[] }) {
  return (
    <MapContainer center={[14.8, 75.8]} zoom={7} scrollWheelZoom={false} className="h-[560px] w-full rounded-sm bg-[#DADBCF]" aria-label="Map of Karnataka destinations">
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {destinations.map((destination) => (
        <Marker key={destination.id} position={[destination.coordinates.lat, destination.coordinates.lng]} icon={markerIcon}>
          <Popup>
            <div className="min-w-36 font-sans">
              <p className="font-heading text-xl text-[#203D32]">{destination.name}</p>
              <p className="mt-1 text-xs text-[#242722]/65">{destination.district} · {destination.category}</p>
              <Link href={`/destinations/${destination.slug}`} className="mt-3 inline-block border-b border-[#203D32] text-xs font-semibold">View destination</Link>
            </div>
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}
