import Link from "next/link";
import {notFound} from "next/navigation";
import {CatalogueList} from "@/components/catalogue-list";
import {TravelTools} from "@/components/travel-tools";
import {FestivalGuide} from "@/components/festival-guide";
import {TransportDesk} from "@/components/transport-desk";
import {BudgetCalculator, Phrasebook, ProfileEditor} from "@/components/traveller-tools";

export const instant = false;
const titles:Record<string,string> = {festivals:"Festivals of Karnataka", stays:"Stays", food:"Local food", transportation:"Transportation", bookings:"My bookings", assistant:"Travel assistant", "trip-planner":"Trip planner", budget:"Budget calculator", language:"Language helper", profile:"Traveller profile"};

export default async function ModulePage({params,searchParams}:{params:Promise<{module:string[]}>;searchParams:Promise<{destination?:string}>}) {
  const route=(await params).module.join("/");
  if(!Object.hasOwn(titles,route)) notFound();
  const query=await searchParams;
  const destination=typeof query.destination==="string"?query.destination:"";
  let content;
  switch(route) {
    case "festivals": content=<FestivalGuide/>; break;
    case "transportation": case "bookings": content=<TransportDesk key={route} tickets={route==="bookings"}/>;break;
    case "stays": case "food": content=<CatalogueList key={route+destination} resource={route} initialDestination={destination}/>;break;
    case "assistant": case "trip-planner": content=<TravelTools key={route+destination} chat={route==="assistant"} destination={destination}/>;break;
    case "budget": content=<BudgetCalculator/>;break;
    case "language": content=<Phrasebook/>;break;
    case "profile": content=<ProfileEditor/>;break;
  }
  return <main className="min-h-dvh bg-[#F8F7F2] px-5 py-20 text-[#242722] md:ml-[68px] md:px-12"><div className="mx-auto max-w-6xl">
    <Link href="/explore" className="text-sm underline">Back to explore</Link>
    <h1 className="mt-5 font-heading text-5xl md:text-7xl">{titles[route]}</h1>{content}</div></main>;
}

