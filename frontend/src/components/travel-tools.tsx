"use client";
import { type FormEvent, useState } from "react";

import {guideAnswer,guidePlan} from "@/lib/guide-planner";
import Link from "next/link";
async function post<T>(route: string, body: object): Promise<T> {
  let token = localStorage.getItem("yatrii_owner_token");
  if (!token) { token = crypto.randomUUID(); localStorage.setItem("yatrii_owner_token", token); }
  const r = await fetch("/ai-api/" + route, { method: "POST", headers: { "Content-Type": "application/json", "X-Owner-Token": token }, body: JSON.stringify(body) });
  if (!r.ok) {
    const data = await r.json().catch(() => ({}));
    throw Error(typeof data.detail === "string" ? data.detail : "Travel service returned HTTP " + r.status);
  }
  return r.json();
}
type Activity = {title: string; description: string};
type Day = {day_number: number; theme_title: string; morning_activities: Activity[]; afternoon_activities: Activity[]; evening_activities: Activity[]};
type Plan = {overview: string; days: Day[]};
export function TravelTools({chat, destination}: {chat: boolean; destination: string}) {
  const [engine,setEngine] = useState("guide");
  const [session, setSession] = useState<string>();
  const [messages, setMessages] = useState<{question:string; reply:string}[]>([]);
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
          setMessages(old=>[...old,{question,reply:guideAnswer(question)}]); form.reset();
        } else {
          const places=value("to").split(",").map(s=>s.trim()).filter(Boolean);
          const result=guidePlan(value("from"),places,value("date"),Number(value("days")),Number(value("adults")),Number(value("budget")));
          const saved=JSON.parse(localStorage.getItem("yatrii-guide-plans")||"[]");
          localStorage.setItem("yatrii-guide-plans",JSON.stringify([{id:crypto.randomUUID(),title:places.join(" → "),date:value("date"),plan:result},...saved]));
          setPlan(result);
        }
      } else if (chat) {
        const question = value("question");
        const data = await post<{session_id:string; reply:string}>("chat/message", { message:question, session_id:session, language:"auto" });
        setSession(data.session_id); setMessages(old => [...old, {question,reply:data.reply}]); form.reset();
      } else {
        const data = await post<{itinerary:Plan}>("itinerary/generate", {
          starting_location:value("from"), destinations:value("to").split(",").map(v=>v.trim()).filter(Boolean),
          start_date:value("date"), num_days:Number(value("days")), num_adults:Number(value("adults")), budget_inr:Number(value("budget"))
        });
        setPlan(data.itinerary);
      }
    } catch (e) {setError(e instanceof Error ? e.message : "Unable to reach the travel service.");}
    finally {setBusy(false);}
  }
  return <div className="my-6 max-w-2xl">
    <label>Planning mode <select className="mb-5 border p-2" value={engine} onChange={e=>setEngine(e.target.value)}><option value="guide">Local guide</option><option value="ai">Gemini AI (configured key required)</option></select></label>
    {messages.map((m,i)=><article key={i} className="my-5"><strong>{m.question}</strong><p className="whitespace-pre-wrap">{m.reply}</p></article>)}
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
    {plan && <section className="mt-8"><Link href="/saved" className="underline">View saved trips</Link><p>{plan.overview}</p>{plan.days.map(d=><article key={d.day_number} className="my-6">
      <h2 className="font-heading text-3xl">Day {d.day_number} · {d.theme_title}</h2>
      {[...d.morning_activities,...d.afternoon_activities,...d.evening_activities].map((a,i)=><p key={i} className="my-2"><strong>{a.title}</strong> {a.description}</p>)}
    </article>)}</section>}
  </div>;
}

