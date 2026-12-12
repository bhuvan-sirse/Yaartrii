"use client";
import Link from "next/link";
import {useEffect, useState} from "react";
import {destinations} from "@/lib/data";

type Trip = {itinerary_id:string; trip_title:string; start_date:string; num_days:number};
export default function SavedPage() {
  const [guides,setGuides]=useState<{id:string;title:string;date:string;plan:{overview:string;days:{day_number:number;theme_title:string;morning_activities:{title:string}[];afternoon_activities:{title:string}[];evening_activities:{title:string}[]}[]}}[]>([]);
  const [slugs,setSlugs] = useState<string[]>([]);
  const [trips,setTrips] = useState<Trip[]>([]);
  const [status,setStatus] = useState("Loading trips…");
  const [detail,setDetail] = useState("");
  useEffect(() => {
    try {
      setGuides(JSON.parse(localStorage.getItem("yatrii-guide-plans")||"[]"));
      const stored = JSON.parse(localStorage.getItem("yatrii-saved-destinations") || "[]");
      if (Array.isArray(stored)) setSlugs(stored);
    } catch { setSlugs([]); }
    const owner = localStorage.getItem("yatrii_owner_token");
    if (!owner) {setStatus("No saved Gemini trips yet."); return;}
    fetch("/ai-api/itinerary", {headers: {"X-Owner-Token":owner}}).then(async r => {
      if (!r.ok) throw Error();
      const data = await r.json();
      setTrips(data.itineraries);
      setStatus(data.itineraries.length ? "" : "No saved Gemini trips yet.");
    }).catch(()=>setStatus("Unable to load your saved trips."));
  }, []);
  async function showTrip(id:string) {
    setDetail("Loading itinerary…");
    try {
      const r = await fetch("/ai-api/itinerary/" + encodeURIComponent(id), {headers: {"X-Owner-Token": localStorage.getItem("yatrii_owner_token") || ""}});
      if (!r.ok) throw Error();
      const {itinerary} = await r.json();
      setDetail([itinerary.overview, ...itinerary.days.map((d:{day_number:number; theme_title:string})=>"Day " + d.day_number + " · " + d.theme_title)].join("\n"));
    } catch { setDetail("Unable to load itinerary."); }
  }
  return <main className="min-h-dvh bg-[#F8F7F2] px-6 py-24 md:ml-[68px] md:px-12">
    <h1 className="font-heading text-5xl">Saved trips</h1><p className="my-4">{status}</p>
    {guides.map(g=><details className="my-4" key={g.id}><summary>{g.title} · {g.date}</summary><p>{g.plan.overview}</p>{g.plan.days.map(d=><p key={d.day_number}>Day {d.day_number} · {d.theme_title} · {[...d.morning_activities,...d.afternoon_activities,...d.evening_activities].map(a=>a.title).join(" · ")}</p>)}</details>)}
    {trips.map(t=><button className="block py-2 underline" key={t.itinerary_id} onClick={()=>showTrip(t.itinerary_id)}>{t.trip_title} · {t.start_date}</button>)}
    <p className="whitespace-pre-line" aria-live="polite">{detail}</p>
    <h2 className="mt-8 font-heading text-3xl">Saved destinations</h2>
    {slugs.length === 0 && <p className="my-3">Save a destination while exploring to find it here.</p>}
    {destinations.filter(d=>slugs.includes(d.slug)).map(d=><Link className="block py-2 underline" key={d.slug} href={"/destinations/"+d.slug}>{d.name}</Link>)}
    <Link className="mt-6 inline-block underline" href="/explore">Explore destinations</Link>
  </main>;
}

