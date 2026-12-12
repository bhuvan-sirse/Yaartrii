"use client";
import Link from "next/link";
import {useEffect,useState} from "react";
export type Festival = {id:string; name:string; place:string; when:string; description:string; source:string};
export function FestivalGuide() {
  const [events,setEvents]=useState<Festival[]>([]);
  const [status,setStatus]=useState("Loading festival guide…");
  useEffect(()=>{
    const controller=new AbortController();
    fetch("/travel-api/festivals?limit=120",{signal:controller.signal}).then(async r=>{
      if(!r.ok) throw Error();
      setEvents((await r.json()).items); setStatus("");
    }).catch(()=>{if(!controller.signal.aborted)setStatus("Unable to load the festival guide.");});
    return ()=>controller.abort();
  },[]);
  const [search,setSearch] = useState("");
  const filtered=events.filter(e=>(e.name+" "+e.place+" "+e.when).toLowerCase().includes(search.trim().toLowerCase()));
  return <section className="travel-panel">
    <p>Festival locations, traditions and published editions from the Karnataka Department of Tourism.</p>
    <label>Find a festival<input type="search" placeholder="Festival, place or month" value={search} onChange={e=>setSearch(e.target.value)}/></label>
    <p aria-live="polite">{status || filtered.length+" festivals"}</p>
    <div className="travel-grid">{filtered.map(f=><article key={f.id}><small>{f.place} · {f.when}</small><h2>{f.name}</h2><p>{f.description}</p>
      <div className="flex flex-wrap gap-4"><a href={f.source} target="_blank" rel="noreferrer">Karnataka Tourism ↗</a><Link href={"/trip-planner?destination="+encodeURIComponent(f.place)}>Plan a visit</Link></div>
    </article>)}</div></section>;
}

