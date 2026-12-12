"use client";
import Link from "next/link";
import {useEffect, useState} from "react";
import {money, travellerApi} from "@/lib/traveller-api";

type Service = {id:string; mode:string; origin:string; destination:string; departure:string; fare:number};
type Ticket = Service & {reference:string; total:number; day:string; travellers:number; status:string};

export function TransportDesk({tickets}: {tickets:boolean}) {
  const [services,setServices] = useState<Service[]>([]);
  const [bookings,setBookings] = useState<Ticket[]>([]);
  const [origin,setOrigin] = useState("");
  const [to,setTo] = useState("");
  const [mode,setMode] = useState("");
  const [day,setDay] = useState("");
  const [count,setCount] = useState(1);
  const [selected,select] = useState<Service>();
  const [reference,setReference] = useState("");
  const [cancelId,setCancelId] = useState("");
  const [feedback,setFeedback] = useState("");
  const [loading,setLoading] = useState(true);
  const [busy,setBusy] = useState(false);
  const today = new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Kolkata"}).format(new Date());
  useEffect(() => {
    let active = true;
    const request = tickets ? travellerApi<Ticket[]>("bookings").then(rows=>{if(active) setBookings(rows);})
      : travellerApi<Service[]>("transport").then(rows=>{if(active) setServices(rows);});
    request.catch(e=>{if(active)setFeedback(e.message);}).finally(()=>{if(active)setLoading(false);});
    return () => {active=false;};
  },[tickets]);
  async function confirm() {
    if (!selected || busy) return;
    setBusy(true);
    try {
      const ticket = await travellerApi<Ticket>("bookings","POST",{service:selected.id,reference,day,travellers:count});
      setFeedback("Demo booking confirmed · " + ticket.reference); select(undefined);
    } catch(e) {setFeedback(String(e));} finally {setBusy(false);}
  }
  async function cancel() {
    setBusy(true);
    try {
      await travellerApi("bookings/"+cancelId,"DELETE");
      setBookings(rows=>rows.map(b=>b.reference===cancelId?{...b,status:"Cancelled"}:b));
      setFeedback("Demo booking cancelled."); setCancelId("");
    } catch(e) {setFeedback(String(e));} finally {setBusy(false);}
  }
  const filtered = services.filter(s=>(!origin||s.origin===origin)&&(!to||s.destination===to)&&(!mode||s.mode===mode));
  return <section className="travel-panel">
    <p>Demo transport · Sample departures and fares. Reservations here are for practice and carry no charge.</p>
    <Link className="travel-link" href={tickets?"/transportation":"/bookings"}>{tickets?"Find a demo journey":"View my bookings"}</Link>
    <p role="status">{loading?"Loading…":feedback}</p>
    {tickets ? <>
      {!loading && !feedback && !bookings.length && <p>You have no demo bookings yet. Choose a journey to make your first reservation.</p>}
      {bookings.map(b=><article key={b.reference}><h2>{b.origin} → {b.destination}</h2>
        <p>{b.mode} · {b.day} at {b.departure} IST · {b.travellers} traveller(s) · {money(b.total)}</p>
        <p>{b.status} · <small>{b.reference}</small></p>
        {b.status==="Confirmed" && (cancelId===b.reference ? <div><button disabled={busy} onClick={cancel}>Confirm cancellation</button> <button onClick={()=>setCancelId("")}>Keep booking</button></div> : <button onClick={()=>setCancelId(b.reference)}>Cancel booking</button>)}
      </article>)}
    </> : <>
      <div className="travel-fields">{([["From","origin",origin,setOrigin],["To","destination",to,setTo],["Mode","mode",mode,setMode]] as const).map(([label,key,value,update])=>
        <label key={key}>{label}<select value={value} onChange={e=>{update(e.target.value);select(undefined);}}>
          <option value="">All</option>{[...new Set(services.map(s=>s[key]))].sort().map(v=><option key={v}>{v}</option>)}
        </select></label>)}</div>
      {selected && <form onSubmit={e=>{e.preventDefault();void confirm();}}><h2>Reserve {selected.origin} → {selected.destination}</h2>
        <div className="travel-fields"><label>Travel date<input type="date" min={today} value={day} required onChange={e=>{setDay(e.target.value);setReference(crypto.randomUUID());}} /></label>
        <label>Travellers<input type="number" min="1" max="8" required value={count||""} onChange={e=>{setCount(Number(e.target.value));setReference(crypto.randomUUID());}} /></label></div>
        <p>Total {money(selected.fare*count)}</p><button disabled={busy}>Confirm demo booking</button> <button type="button" disabled={busy} onClick={()=>select(undefined)}>Close</button></form>}
      {!loading && !filtered.length && <p>No matching departures. Try another route or mode.</p>}
      <div className="travel-grid">{filtered.map(s=><article key={s.id}><small>{s.mode} · Daily demo service</small><h2>{s.origin} → {s.destination}</h2>
        <p>{s.departure} IST · {money(s.fare)} per person</p><button disabled={busy} onClick={()=>{select(s);setDay(today);setReference(crypto.randomUUID());setFeedback("");window.scrollTo({top:0,behavior:"smooth"});}}>Reserve journey</button></article>)}</div>
    </>}
  </section>;
}
