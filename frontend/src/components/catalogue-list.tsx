"use client";
import { useEffect, useState } from "react";
import StayImage, { type StayImageData } from "./YatriiStayImage";

type Row = { id: string; name: string; district?: string; locality?: string; category?: string; diet?: string; type?: string; relationship?: string } & Partial<StayImageData>;
type Result = { items: Row[]; total: number; total_pages: number };

export function CatalogueList({ resource, initialDestination }: { resource: "stays" | "food"; initialDestination: string }) {
  const [search, setSearch] = useState("");
  const [destination, setDestination] = useState(initialDestination);
  const [places, setPlaces] = useState<{id:string; name:string}[]>([]);
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/travel-api/stays/destinations", {signal: controller.signal}).then(async r => {
      if (!r.ok) throw Error();
      setPlaces(await r.json());
    }).catch(() => {});
    return () => controller.abort();
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({search, destination, page: String(page), limit: "12"});
    setResult(null);
    setError("");
    fetch("/travel-api/" + resource + "?" + params, {signal: controller.signal}).then(async r => {
      if (!r.ok) throw Error();
      const data = await r.json();
      if (!controller.signal.aborted) setResult(data);
    }).catch(() => { if (!controller.signal.aborted) setError("The catalogue could not be loaded. Check that the catalogue service is running."); });
    return () => controller.abort();
  }, [resource, destination, search, page]);
  return <>
    <div className="my-6 flex flex-wrap gap-3">
      <input aria-label="Search catalogue" placeholder="Search by name" className="border p-3" value={search} onChange={e => {setSearch(e.target.value); setPage(1);}} />
      <select aria-label="Destination" value={destination} className="border p-3" onChange={e => {setDestination(e.target.value); setPage(1);}}>
        <option value="">All destinations</option>
        {initialDestination && <option value={initialDestination}>{initialDestination}</option>}
        {places.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
      </select>
    </div>
    <p aria-live="polite">{error || (result ? result.total + " results" : "Loading…")}</p>
    <div className="my-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{result?.items.map(row =>
      <article key={row.id} className="border border-stone-300 p-4">
        {resource === "stays" && row.image_url && <StayImage stay={row as StayImageData} />}
        <h2 className="mt-2 font-heading text-3xl">{row.name}</h2>
        <p>{[row.locality, row.district, row.type, row.category, row.diet].filter(Boolean).join(" · ")}</p>
        {row.relationship && <small>{row.relationship.replaceAll("_", " ")}</small>}
      </article>)}</div>
    {result && result.total_pages > 1 && <div className="flex gap-4">
      <button disabled={page === 1} onClick={() => setPage(page-1)}>Previous</button>
      <span>{page} / {result.total_pages}</span>
      <button disabled={page >= result.total_pages} onClick={() => setPage(page+1)}>Next</button>
    </div>}
  </>;
}
