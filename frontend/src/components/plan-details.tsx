import {money} from "@/lib/traveller-api";

type Activity = {title:string; description:string; estimated_cost_inr?:number};
type Meal = {venue_or_style:string; dish_suggestions:string[]};
type Day = {
  day_number:number;
  date?:string;
  theme_title:string;
  morning_activities:Activity[];
  afternoon_activities:Activity[];
  evening_activities:Activity[];
  transportation_suggestion?:string;
  accommodation?:{area_or_style:string};
  meals?:Record<string,Meal>;
  estimated_daily_expense_inr?:number;
};
export type Plan = {
  overview:string;
  days:Day[];
  budget_summary?:{estimated_total_inr:number; budget_note:string};
};

export function PlanDetails({plan}:{plan:Plan}) {
  return <section className="my-5 grid gap-4">
    <p>{plan.overview}</p>
    {plan.budget_summary && <p>Estimated total {money(plan.budget_summary.estimated_total_inr)} · {plan.budget_summary.budget_note}</p>}
    {plan.days.map(day=><article key={day.day_number} className="grid gap-3 rounded-xl border border-stone-300 bg-white p-5">
      <h2 className="font-heading text-3xl">Day {day.day_number} · {day.theme_title}</h2>
      {day.date && <p>{day.date} · {money(day.estimated_daily_expense_inr ?? 0)} estimated</p>}
      {([["Morning",day.morning_activities],["Afternoon",day.afternoon_activities],["Evening",day.evening_activities]] as const)
        .map(([period,items])=>items.length>0 && <div key={period}>
          <h3 className="text-sm font-bold text-[#203D32]">{period}</h3>
          {items.map((activity,i)=><p key={i} className="mt-1"><strong>{activity.title}</strong> {activity.description}</p>)}
        </div>)}
      {day.meals && Object.entries(day.meals).map(([name,meal])=><p key={name}><strong className="capitalize">{name}</strong> · {meal.venue_or_style} · {meal.dish_suggestions.join(", ")}</p>)}
      {day.transportation_suggestion && <p>Transport · {day.transportation_suggestion}</p>}
      {day.accommodation && <p>Stay · {day.accommodation.area_or_style}</p>}
    </article>)}
  </section>;
}
