"use client";
import {useState,useEffect} from "react";
import {money,travellerApi} from "@/lib/traveller-api";

export function ProfileEditor() {
  const [name,setName]=useState("");
  const [home,setHome]=useState("");
  const [ready,setReady]=useState(false);
  const [message,setMessage]=useState("Loading profile…");
  useEffect(()=>{travellerApi<{name:string;home:string}>("profile").then(p=>{
    setName(p.name);setHome(p.home);setReady(true);setMessage("");
  }).catch(e=>setMessage(e.message));},[]);
  return <form className="travel-panel" onSubmit={async e=>{
    e.preventDefault();setReady(false);
    try {await travellerApi("profile","PUT",{name,home});setMessage("Profile saved.");}
    catch(e){setMessage(String(e));}finally{setReady(true);}
  }}><p>Your traveller details are saved for this browser.</p>
    <label>Display name<input maxLength={80} value={name} onChange={e=>setName(e.target.value)}/></label>
    <label>Home city<input maxLength={100} value={home} onChange={e=>setHome(e.target.value)}/></label>
    <button disabled={!ready}>Save profile</button><p role="status">{message}</p></form>;
}

const initialBudget={days:3,people:2,rooms:1,stay:1800,meals:450,travel:300,extras:500};
const labels={days:"Travel days",people:"Travellers",rooms:"Rooms",stay:"Room per night (₹)",meals:"Meals per person per day (₹)",travel:"Transport per person per day (₹)",extras:"Other trip expenses (₹)"};
type Budget = typeof initialBudget;
export function BudgetCalculator() {
  const [values,setValues]=useState<Budget>(initialBudget);
  const [status,setStatus]=useState("");
  useEffect(()=>{try {
    const saved=JSON.parse(localStorage.getItem("yatrii-budget")||"null");
    if(saved && Object.keys(initialBudget).every(k=>Number.isFinite(saved[k])&&saved[k]>=0))setValues(saved);
  } catch {}},[]);
  const {days,people,rooms,stay,meals,travel,extras}=values;
  const costs=[["Accommodation",Math.max(days-1,0)*rooms*stay],["Meals",days*people*meals],["Transport",days*people*travel],["Other expenses",extras]] as const;
  const total=costs.reduce((sum,[,n])=>sum+n,0);
  return <form className="travel-panel" onSubmit={e=>{e.preventDefault();localStorage.setItem("yatrii-budget",JSON.stringify(values));setStatus("Estimate saved in this browser.");}}>
    <p>Adjust the sample rates for your trip. Accommodation uses one fewer night than travel days.</p>
    <div className="travel-fields">{(Object.keys(labels) as (keyof Budget)[]).map(k=><label key={k}>{labels[k]}<input type="number" min={["days","people","rooms"].includes(k)?1:0} max={10000000} required value={values[k]} onChange={e=>{setValues({...values,[k]:Number(e.target.value)});setStatus("");}}/></label>)}</div>
    <article><h2>Estimated trip total</h2><p className="text-3xl" aria-live="polite">{money(total)}</p>
      {costs.map(([label,n])=><p key={label}>{label} · {money(n)}</p>)}{people>0&&<p>Per traveller · {money(total/people)}</p>}</article>
    <button>Save estimate</button><p role="status">{status}</p></form>;
}

const phrases=[
 ["Hello","ನಮಸ್ಕಾರ","Namaskāra","नमस्ते","Namaste"],
 ["Thank you","ಧನ್ಯವಾದಗಳು","Dhanyavādagaḷu","धन्यवाद","Dhanyavād"],
 ["How much is this?","ಇದರ ಬೆಲೆ ಎಷ್ಟು?","Idara bele eṣṭu?","यह कितने का है?","Yah kitne kā hai?"],
 ["Where is the bus stop?","ಬಸ್ ನಿಲ್ದಾಣ ಎಲ್ಲಿದೆ?","Bas nildāṇa ellide?","बस स्टॉप कहाँ है?","Bas stop kahān hai?"],
 ["I need water","ನನಗೆ ನೀರು ಬೇಕು","Nanage nīru bēku","मुझे पानी चाहिए","Mujhe pānī chāhiye"],
 ["Please help me","ದಯವಿಟ್ಟು ನನಗೆ ಸಹಾಯ ಮಾಡಿ","Dayaviṭṭu nanage sahāya māḍi","कृपया मेरी मदद कीजिए","Kripayā merī madad kījiye"],
 ["Where is the station?","ರೈಲು ನಿಲ್ದಾಣ ಎಲ್ಲಿದೆ?","Railu nildāṇa ellide?","रेलवे स्टेशन कहाँ है?","Relve sṭeshan kahān hai?"],
 ["I would like vegetarian food","ನನಗೆ ಸಸ್ಯಾಹಾರಿ ಊಟ ಬೇಕು","Nanage sasyāhāri ūṭa bēku","मुझे शाकाहारी खाना चाहिए","Mujhe shākāhārī khānā chāhiye"]
];
export function Phrasebook() {
  const [language,setLanguage]=useState("Kannada");
  const [query,setQuery]=useState("");
  const idx=language==="Kannada"?1:3;
  const matches=phrases.filter(row=>[row[0],row[idx],row[idx+1]].some(s=>s.toLowerCase().includes(query.trim().toLowerCase())));
  return <section className="travel-panel"><div className="travel-fields">
    <label>Phrase language<select value={language} onChange={e=>setLanguage(e.target.value)}><option>Kannada</option><option>Hindi</option></select></label>
    <label>Search phrases<input type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label></div>
    <div className="travel-grid">{matches.map(row=><article key={row[0]}><small>{row[0]}</small><h2 lang={idx===1?"kn":"hi"}>{row[idx]}</h2><p>{row[idx+1]}</p></article>)}</div>
    {!matches.length&&<p>No matching phrases. Try “water” or “station”.</p>}</section>;
}
