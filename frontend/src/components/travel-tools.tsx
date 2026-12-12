"use client";
import { type FormEvent, useState } from "react";

import {guideAnswer,guidePlan} from "@/lib/guide-planner";
import Link from "next/link";
import {useEffect} from "react";
import {travellerApi} from "@/lib/traveller-api";
import {PlanDetails,type Plan} from "./plan-details";

type Session = {session_id:string;title:string;message_count:number};
type ChatLine = {role:"user"|"assistant";content:string};
export function TravelTools({chat, destination}: {chat: boolean; destination: string}) {
  const [engine,setEngine] = useState("guide");
  const [session, setSession] = useState<string>();
  const [messages,setMessages]=useState<ChatLine[]>([]);
  const [sessions,setSessions]=useState<Session[]>([]);
  useEffect(()=>{
    if (!chat || engine!=="ai") return;
    let active=true;
    travellerApi<{sessions:Session[]}>("chat/sessions").then(data=>{
      if(active) setSessions(data.sessions);
    }).catch(()=>{if(active)setError("Unable to retrieve your conversations.");});
    return ()=>{active=false;};
  },[chat,engine]);

  async function openSession(id:string) {
    setError("");
    if (!id) { setMessages([]); setSession(undefined); return; }
    setBusy(true);
    try {
      const history=await travellerApi<{messages:ChatLine[]}>("chat/sessions/"+encodeURIComponent(id)+"/history?limit=500");
      setMessages(history.messages);
      setSession(id);
    } catch(e) { setError(String(e)); }
    finally { setBusy(false); }
  }
  const [plan, setPlan] = useState<Plan>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    const value = (key: string) => String(values.get(key) ?? "").trim();
    setBusy(true); setError("");
    try {
      if (engine==="guide") {
        if (chat) {
          const question=value("question");
          setMessages(old=>[...old,{role:"user",content:question},{role:"assistant",content:guideAnswer(question)}]); form.reset();
        } else {
          const places=value("to").split(",").map(s=>s.trim()).filter(Boolean);
          const result=guidePlan(value("from"),places,value("date"),Number(value("days")),Number(value("adults")),Number(value("budget")));
          const saved=JSON.parse(localStorage.getItem("yatrii-guide-plans")||"[]");
          localStorage.setItem("yatrii-guide-plans",JSON.stringify([{id:crypto.randomUUID(),title:places.join(" → "),date:value("date"),plan:result},...saved]));
          setPlan(result);
        }
      } else if (chat) {
        const question = value("question");
        const data = await travellerApi<{session_id:string; reply:string}>("chat/message", "POST", { message:question, session_id:session, language:"auto" });
        setSession(data.session_id);
        setMessages(old=>[...old,{role:"user",content:question},{role:"assistant",content:data.reply}]);
        setSessions(old=>[{
          session_id:data.session_id,
          title:old.find(s=>s.session_id===data.session_id)?.title || question.slice(0,70),
          message_count:messages.length+2
        },...old.filter(s=>s.session_id!==data.session_id)]);
        form.reset();
      } else {
        const data = await travellerApi<{itinerary:Plan}>("itinerary/generate", "POST", {
          starting_location:value("from"), destinations:value("to").split(",").map(v=>v.trim()).filter(Boolean),
          start_date:value("date"), num_days:Number(value("days")), num_adults:Number(value("adults")), budget_inr:Number(value("budget"))
        });
        setPlan(data.itinerary);
      }
    } catch (e) {setError(e instanceof Error ? e.message : "Unable to reach the travel service.");}
    finally {setBusy(false);}
  }
  return <div className="my-6 max-w-2xl">
    <label>Planning mode <select className="mb-5 border p-2" disabled={busy} value={engine} onChange={e=>{setEngine(e.target.value);setMessages([]);setSession(undefined);setPlan(undefined);setError("");}}><option value="guide">Local guide</option><option value="ai">Gemini AI (configured key required)</option></select></label>
    {chat && engine==="ai" && <label className="mb-5 block">Conversation
      <select className="block w-full border p-2" disabled={busy} value={session??""} onChange={e=>void openSession(e.target.value)}>
        <option value="">New conversation</option>
        {sessions.map(item=><option key={item.session_id} value={item.session_id}>{item.title} ({item.message_count})</option>)}
      </select>
    </label>}
    {messages.map((m,i)=><article key={i} className="my-5"><strong>{m.role==="user"?"You":"Yatrii"}</strong><p className="whitespace-pre-wrap">{m.content}</p></article>)}
    <form onSubmit={submit} className="grid gap-4 [&_input]:w-full [&_input]:border [&_input]:p-2">
      {chat ? <label>Your question<textarea required name="question" className="block w-full border p-3" /></label> : <>
        <label>Starting location<input name="from" required /></label>
        <label>Destinations (comma-separated)<input name="to" required defaultValue={destination} /></label>
        <label>Start date<input name="date" type="date" required /></label>
        <label>Days<input name="days" type="number" required min="1" max="30" defaultValue="3" /></label>
        <label>Adults<input name="adults" type="number" required min="1" defaultValue="1" /></label>
        <label>Total budget (₹)<input name="budget" type="number" min="1" required /></label>
      </>}
      <button disabled={busy} className="rounded-full bg-[#203D32] p-3 text-white">{busy ? "Working…" : chat ? "Send question" : "Generate itinerary"}</button>
    </form>
    {error && <p role="alert" className="my-4">{error}</p>}
    {plan && <section className="mt-8"><Link href="/saved" className="underline">View saved trips</Link><PlanDetails plan={plan}/></section>}
  </div>;
}
