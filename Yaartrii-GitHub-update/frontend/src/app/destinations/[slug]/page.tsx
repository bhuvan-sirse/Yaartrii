import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { ArrowLeft, Clock3, MapPin, CalendarDays, BedDouble, UtensilsCrossed, Route } from "lucide-react";
import { notFound } from "next/navigation";
import { getDestinationBySlug, getRelatedDestinations } from "@/lib/destination-service";
import { SaveButton } from "@/components/save-button";

export async function generateStaticParams() {
  const { destinations } = await import("@/lib/data");
  return destinations.map((destination) => ({ slug: destination.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const destination = await getDestinationBySlug(slug);
  return destination ? { title: `${destination.name} — Yatrii`, description: destination.description } : { title: "Destination — Yatrii" };
}

export default async function DestinationPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const destination = await getDestinationBySlug(slug);
  if (!destination) notFound();
  const related = await getRelatedDestinations(destination);

  return (
    <main className="min-h-dvh bg-[#F8F7F2] pb-24 text-[#242722] md:ml-17 md:pb-0">
      <section className="relative h-[78svh] min-h-140 overflow-hidden bg-[#203D32]">
        <Image src={destination.images[0]} alt={destination.imageAlt} fill priority sizes="100vw" className="object-cover" />
        <div className="absolute inset-0 bg-linear-to-b from-black/25 via-transparent to-black/65" />
        <div className="absolute left-5 top-6 z-10 md:left-10"><Link href="/explore" className="flex h-10 items-center gap-2 rounded-full border border-white/30 bg-black/15 px-4 text-xs text-white backdrop-blur-md"><ArrowLeft className="size-4" />Back to explore</Link></div>
        <div className="absolute bottom-9 left-5 right-5 z-10 text-white md:bottom-12 md:left-12 md:right-12">
          <p className="mb-3 flex items-center gap-2 text-[10px] uppercase tracking-[0.24em] text-white/80"><MapPin className="size-3.5" />{destination.district}, Karnataka</p>
          <h1 className="font-heading text-7xl leading-[0.82] sm:text-8xl lg:text-[112px]">{destination.name}</h1>
        </div>
      </section>

      <section className="mx-auto grid max-w-330 gap-10 px-5 py-12 md:px-10 md:py-16 lg:grid-cols-[1fr_340px]">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[0.22em] text-[#203D32]/55">{destination.category}</p>
          <p className="mt-5 max-w-2xl font-heading text-3xl leading-[1.15] md:text-4xl">{destination.description}</p>
          <p className="mt-7 max-w-2xl text-sm leading-7 text-[#242722]/65">{destination.detailedDescription}</p>

          <div className="mt-10 grid gap-px border-y border-[#203D32]/12 sm:grid-cols-2">
            <div className="flex items-start gap-3 py-6 pr-6"><CalendarDays className="size-5 text-[#203D32]" /><div><p className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#242722]/45">Best time</p><p className="mt-2 text-sm">{destination.bestTime}</p></div></div>
            <div className="flex items-start gap-3 border-t py-6 sm:border-l sm:border-t-0 sm:pl-6"><Clock3 className="size-5 text-[#203D32]" /><div><p className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#242722]/45">Suggested duration</p><p className="mt-2 text-sm">{destination.duration}</p></div></div>
          </div>

          <div className="mt-12 grid gap-10 md:grid-cols-2">
            <div><p className="text-[10px] font-bold uppercase tracking-[0.22em] text-[#203D32]/55">Popular attractions</p><ul className="mt-5 space-y-3">{destination.attractions.map((item) => <li key={item} className="border-b border-[#242722]/10 pb-3 text-sm">{item}</li>)}</ul></div>
            <div><p className="text-[10px] font-bold uppercase tracking-[0.22em] text-[#203D32]/55">Local experiences</p><ul className="mt-5 space-y-3">{destination.experiences.map((item) => <li key={item} className="border-b border-[#242722]/10 pb-3 text-sm">{item}</li>)}</ul></div>
          </div>
        </div>

        <aside className="h-fit border-t border-[#203D32]/20 pt-6 lg:sticky lg:top-8">
          <div className="flex gap-4 text-sm underline"><Link href={`/stays?destination=${encodeURIComponent(destination.name)}`}>Browse stays</Link><Link href={`/food?destination=${encodeURIComponent(destination.name)}`}>Explore local food</Link></div><div className="flex gap-3"><SaveButton slug={destination.slug} name={destination.name} large /><Link href={`/trip-planner?destination=${encodeURIComponent(destination.name)}`} className="inline-flex h-12 flex-1 items-center justify-center rounded-full bg-[#C4A47C] px-5 text-xs font-semibold text-[#203D32]">Plan my trip</Link></div>
          <div className="mt-8 space-y-6 text-xs">
            <div><div className="flex items-center gap-2 font-semibold"><BedDouble className="size-4" />Nearby stays <span className="ml-auto text-[9px] text-[#242722]/40">Mock data</span></div><ul className="mt-3 space-y-2 text-[#242722]/60">{destination.nearbyServices.stays.map((item) => <li key={item}>{item}</li>)}</ul></div>
            <div><div className="flex items-center gap-2 font-semibold"><UtensilsCrossed className="size-4" />Nearby restaurants <span className="ml-auto text-[9px] text-[#242722]/40">Mock data</span></div><ul className="mt-3 space-y-2 text-[#242722]/60">{destination.nearbyServices.restaurants.map((item) => <li key={item}>{item}</li>)}</ul></div>
            <div><div className="flex items-center gap-2 font-semibold"><Route className="size-4" />Transportation <span className="ml-auto text-[9px] text-[#242722]/40">Mock data</span></div><ul className="mt-3 space-y-2 text-[#242722]/60">{destination.nearbyServices.transportation.map((item) => <li key={item}>{item}</li>)}</ul></div>
          </div>
        </aside>
      </section>

      <section className="border-t border-[#203D32]/12 px-5 py-14 md:px-10">
        <div className="mx-auto max-w-[1320px]"><p className="text-[10px] font-bold uppercase tracking-[0.22em] text-[#203D32]/55">Continue exploring</p><div className="mt-6 grid gap-5 sm:grid-cols-3">{related.map((item) => <Link key={item.id} href={`/destinations/${item.slug}`} className="group"><div className="relative aspect-[16/10] overflow-hidden bg-[#DADBCF]"><Image src={item.images[0]} alt={item.imageAlt} fill sizes="33vw" className="object-cover transition duration-700 group-hover:scale-[1.03]" /></div><div className="border-b border-[#242722]/15 py-4"><p className="font-heading text-3xl">{item.name}</p><p className="mt-1 text-[10px] uppercase tracking-[0.16em] text-[#242722]/50">{item.district}</p></div></Link>)}</div></div>
      </section>
    </main>
  );
}

