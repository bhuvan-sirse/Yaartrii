"use client";

import dynamic from "next/dynamic";
import Image from "next/image";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";
import { Grid2X2, Map, RotateCcw, Search } from "lucide-react";
import { destinationCategories, type Destination } from "@/lib/data";
import { SaveButton } from "@/components/save-button";

const DestinationMap = dynamic(() => import("@/components/destination-map"), { ssr: false, loading: () => <div className="h-140 animate-pulse bg-[#DADBCF]" /> });

function ExploreContent({destinations}: {destinations: Destination[]}) {
  const params = useSearchParams();
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [category, setCategory] = useState("All");
  const [district, setDistrict] = useState("All");
  const [sort, setSort] = useState("name");
  const [view, setView] = useState<"grid" | "map">("grid");

  const districts = useMemo(() => [...new Set(destinations.map((item) => item.district))].sort(), [destinations]);
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const result = destinations.filter((item) => {
      const text = [item.name, item.district, item.category, item.description, ...item.attractions].join(" ").toLowerCase();
      return (!needle || text.includes(needle)) && (category === "All" || item.category === category) && (district === "All" || item.district === district);
    });
    return result.sort((a, b) => sort === "district" ? a.district.localeCompare(b.district) || a.name.localeCompare(b.name) : a.name.localeCompare(b.name));
  }, [destinations, query, category, district, sort]);

  const reset = () => { setQuery(""); setCategory("All"); setDistrict("All"); setSort("name"); };

  return (
    <main className="min-h-dvh bg-[#F8F7F2] px-5 pb-28 pt-16 text-[#242722] md:ml-17 md:px-10 md:pb-16 md:pt-20 lg:px-14">
      <header className="mx-auto max-w-330">
        <p className="mb-4 text-[10px] font-bold uppercase tracking-[0.24em] text-[#203D32]">Destination discovery</p>
        <h1 className="font-heading text-6xl leading-[0.92] sm:text-7xl lg:text-[92px]">Find your next escape.</h1>
        <p className="mt-5 max-w-xl text-sm leading-7 text-[#242722]/62">From forest quiet to coastal light, discover places across Karnataka and shape a journey at your own pace.</p>

        <div className="mt-9 flex flex-col gap-3 border-y border-[#203D32]/12 py-4 lg:flex-row lg:items-center">
          <label className="flex h-12 min-w-0 flex-1 items-center rounded-full border border-[#203D32]/15 bg-white px-4">
            <Search className="mr-3 size-4 text-[#203D32]" />
            <span className="sr-only">Search destinations</span>
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search a place, district or experience" className="h-full w-full bg-transparent text-sm outline-none" />
          </label>
          <div className="flex items-center gap-2">
            <select aria-label="District" value={district} onChange={(event) => setDistrict(event.target.value)} className="h-12 flex-1 rounded-full border border-[#203D32]/15 bg-transparent px-4 text-xs outline-none lg:w-44"><option>All</option>{districts.map((name) => <option key={name}>{name}</option>)}</select>
            <select aria-label="Sort destinations" value={sort} onChange={(event) => setSort(event.target.value)} className="h-12 flex-1 rounded-full border border-[#203D32]/15 bg-transparent px-4 text-xs outline-none lg:w-36"><option value="name">Name A–Z</option><option value="district">District</option></select>
          </div>
        </div>

        <div className="mt-5 flex items-center justify-between gap-4">
          <div className="flex max-w-full gap-2 overflow-x-auto pb-1" aria-label="Destination categories">
            {["All", ...destinationCategories].map((name) => (
              <button key={name} type="button" onClick={() => setCategory(name)} aria-pressed={category === name} className={`h-9 shrink-0 rounded-full px-4 text-xs transition ${category === name ? "bg-[#203D32] text-white" : "border border-[#203D32]/15 hover:bg-[#203D32]/5"}`}>{name}</button>
            ))}
          </div>
          <button type="button" onClick={reset} className="hidden shrink-0 items-center gap-2 text-xs font-semibold md:flex"><RotateCcw className="size-3.5" />Reset</button>
        </div>
      </header>

      <section className="mx-auto mt-10 max-w-330">
        <div className="mb-5 flex items-center justify-between">
          <p className="text-xs text-[#242722]/55" role="status">{filtered.length} {filtered.length === 1 ? "place" : "places"}</p>
          <div className="flex rounded-full border border-[#203D32]/15 p-1" aria-label="View options">
            <button type="button" onClick={() => setView("grid")} aria-pressed={view === "grid"} aria-label="Grid view" className={`grid size-9 place-items-center rounded-full ${view === "grid" ? "bg-[#203D32] text-white" : "text-[#203D32]"}`}><Grid2X2 className="size-4" /></button>
            <button type="button" onClick={() => setView("map")} aria-pressed={view === "map"} aria-label="Map view" className={`grid size-9 place-items-center rounded-full ${view === "map" ? "bg-[#203D32] text-white" : "text-[#203D32]"}`}><Map className="size-4" /></button>
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="border-y border-[#203D32]/12 py-20 text-center"><p className="font-heading text-4xl">No places found.</p><p className="mt-3 text-sm text-[#242722]/55">Try another search or reset the filters.</p><button type="button" onClick={reset} className="mt-6 inline-flex items-center gap-2 border-b border-[#203D32] pb-1 text-xs font-semibold"><RotateCcw className="size-3.5" />Clear filters</button></div>
        ) : view === "map" ? (
          <DestinationMap destinations={filtered} />
        ) : (
          <div className="grid gap-x-5 gap-y-9 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {filtered.map((destination: Destination) => (
              <article key={destination.id} className="group">
                <div className="relative aspect-4/5 overflow-hidden bg-[#DADBCF]"><Link href={`/destinations/${destination.slug}`} className="absolute inset-0 z-10" aria-label={`View ${destination.name}`} /><Image src={destination.images[0]} alt={destination.imageAlt} fill sizes="(max-width:640px) 100vw,(max-width:1024px) 50vw,25vw" className="object-cover transition duration-700 group-hover:scale-[1.03]" /><div className="absolute inset-0 bg-linear-to-t from-black/45 via-transparent to-transparent" /><div className="absolute right-3 top-3 z-20"><SaveButton slug={destination.slug} name={destination.name} /></div><p className="absolute bottom-5 left-5 z-20 text-[9px] uppercase tracking-[0.18em] text-white">{destination.category} · {destination.district}</p></div>
                <Link href={`/destinations/${destination.slug}`} className="block border-b border-[#242722]/15 py-4"><div className="flex items-start justify-between"><h2 className="font-heading text-3xl">{destination.name}</h2><span className="mt-1 text-xs">↗</span></div><p className="mt-2 line-clamp-2 text-xs leading-5 text-[#242722]/55">{destination.description}</p></Link>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}

export default function ExplorePage({destinations}: {destinations: Destination[]}) {
  return <Suspense fallback={<main className="min-h-dvh bg-[#F8F7F2] md:ml-17" />}><ExploreContent destinations={destinations} /></Suspense>;
}

