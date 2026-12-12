import {destinations} from "./data";

export function guideAnswer(question:string) {
  const words=question.toLowerCase();
  const match=destinations.find(d=>words.includes(d.name.toLowerCase()) || d.attractions.some(a=>words.includes(a.toLowerCase())));
  if(match) return match.name+" · "+match.description+" Highlights include "+match.attractions.join(", ")+". Suggested duration: "+match.duration+". Best season: "+match.bestTime+".";
  if(/book|transport|train|bus/.test(words)) return "Open Transportation to compare demo departures and fares. Confirm a journey there and manage it under My bookings.";
  if(/festival|dasara|utsav/.test(words)) return "Open Festivals for Karnataka Tourism’s published editions, locations and official guides.";
  if(/food|meal/.test(words)) return "Open Local food and select your destination to discover regional dishes.";
  if(/stay|hotel/.test(words)) return "Open Stays to look up accommodation by name or destination.";
  return "I can look up places in the Karnataka guide. Try asking about "+destinations.slice(0,5).map(d=>d.name).join(", ")+", or ask how to find food, stays and transport.";
}

export function guidePlan(from:string,places:string[],start:string,days:number,people:number,budget:number) {
  if(!places.length || places.length>days) throw Error("Allow at least one day per destination.");
  const schedule=Array.from({length:days},(_,i)=>{
    const index=Math.floor(i*places.length/days);
    const place=places[index];
    const destination=destinations.find(d=>d.name.toLowerCase()===place.toLowerCase());
    const date=new Date(start+"T12:00:00Z");
    date.setUTCDate(date.getUTCDate()+i);
    const localDay=i-Math.ceil(index*days/places.length);
    const attraction=destination?.attractions[localDay % destination.attractions.length];
    return {day_number:i+1,theme_title:place+" · "+date.toISOString().slice(0,10),
      morning_activities:[{title:attraction || "Explore "+place,description:destination?.description || "Allow time to arrive and explore the area."}],
      afternoon_activities:[{title:destination?.experiences[localDay % destination.experiences.length] || "Local discovery",description:"Choose a visit based on opening hours and your pace."}],
      evening_activities:[{title:"Dinner and onward planning",description:destination?.nearbyServices.restaurants[0] || "Choose a local restaurant."}]};
  });
  return {overview:"Guide itinerary from "+from+" for "+people+" traveller(s). Your daily group budget is ₹"+Math.round(budget/days).toLocaleString("en-IN")+".",days:schedule};
}
