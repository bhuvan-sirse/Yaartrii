"use client";
import { useState } from "react";
export type StayImageData = {
  id: string; name: string; image_url: string; fallback_image_url: string;
  image_kind: string; image_source?: string | null; image_attribution?: string | null;
  image_license?: string | null; image_license_url?: string | null;
};
export default function YatriiStayImage({ stay }: { stay: StayImageData }) {
  return <StayImage key={`${stay.id}:${stay.image_url}`} stay={stay} />;
}
function StayImage({ stay }: { stay: StayImageData }) {
  const [failed, setFailed] = useState(false);
  const isPhoto = !failed && stay.image_kind === "property_photo_source_matched";
  const src = failed ? stay.fallback_image_url : stay.image_url || stay.fallback_image_url;
  return <figure className="overflow-hidden rounded-xl bg-stone-100">
    {/* Native img supports external URLs and local SVG without Next image config changes. */}
    {/* eslint-disable-next-line @next/next/no-img-element */}
    <img src={src} alt={isPhoto ? stay.name : "Representative accommodation illustration"} loading="lazy" width={1200} height={800} className="aspect-[3/2] w-full object-cover" onError={() => setFailed(true)} />
    <figcaption className="px-3 py-2 text-xs text-stone-700">
      {isPhoto ? <>Property photo (source matched) · <a href={stay.image_source || undefined} target="_blank" rel="noreferrer">{stay.image_attribution}</a> · <a href={stay.image_license_url || undefined} target="_blank" rel="noreferrer">{stay.image_license}</a></> : "Representative illustration — not a property photograph"}
    </figcaption>
  </figure>;
}
