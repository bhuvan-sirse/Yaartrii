"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { motion } from "motion/react";
import { homeDestinations, hiddenGems } from "@/lib/data";

export function PlacesCarousel() {
  return (
    <section id="places" className="bg-[#F8F7F2] px-5 py-20 text-[#242722] md:px-10 md:py-28">
      <div className="mb-10 flex items-end justify-between">
        <div>
          <p className="mb-3 text-[10px] font-bold uppercase tracking-[0.24em] text-[#203D32]">Curated journeys</p>
          <h2 className="font-heading text-4xl leading-none sm:text-5xl md:text-6xl">Places worth getting lost in.</h2>
        </div>
        <Link href="/explore" className="hidden items-center gap-2 border-b border-[#203D32] pb-1 text-xs font-semibold md:flex">View all <ArrowUpRight className="size-3.5" /></Link>
      </div>
      <div className="-mr-5 flex snap-x gap-4 overflow-x-auto pb-4 md:-mr-10 md:gap-6">
        {homeDestinations.map((destination, index) => (
          <motion.article key={destination.name} initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: index * .08 }} className="group min-w-[78vw] snap-start sm:min-w-90 md:min-w-[31vw] lg:min-w-[24vw]">
            <Link href={`/explore?q=${encodeURIComponent(destination.name)}`} className="block">
              <div className="relative aspect-4/5 overflow-hidden bg-[#DADBCF]">
                <Image src={destination.image} alt={destination.imageAlt} fill sizes="(max-width: 640px) 78vw, 31vw" className="object-cover transition duration-700 group-hover:scale-[1.025]" />
                <div className="absolute inset-0 bg-linear-to-t from-black/45 via-transparent to-transparent" />
                <span className="absolute left-5 top-5 rounded-full border border-white/40 bg-black/10 px-3 py-1 text-[9px] uppercase tracking-[0.16em] text-white backdrop-blur-md">{destination.kind}</span>
              </div>
              <div className="flex items-start justify-between border-b border-[#242722]/15 py-4">
                <div>
                  <h3 className="font-heading text-3xl">{destination.name}</h3>
                  <p className="mt-1 text-[10px] uppercase tracking-[0.16em] text-[#242722]/55">{destination.region}</p>
                </div>
                <ArrowUpRight className="mt-1 size-4 transition-transform group-hover:translate-x-1 group-hover:-translate-y-1" />
              </div>
            </Link>
          </motion.article>
        ))}
      </div>
    </section>
  );
}

export function HiddenGems() {
  return (
    <section className="bg-[#203D32] px-5 py-20 text-[#F8F7F2] md:px-10 md:py-28">
      <div className="grid gap-10 lg:grid-cols-[0.72fr_1.28fr]">
        <div className="lg:sticky lg:top-10 lg:h-fit">
          <p className="mb-4 text-[10px] font-bold uppercase tracking-[0.24em] text-[#B5BEA9]">Off the familiar road</p>
          <h2 className="max-w-md font-heading text-5xl leading-[0.95] md:text-7xl">The hidden side of Karnataka.</h2>
          <p className="mt-6 max-w-sm text-sm leading-7 text-white/65">Lesser-known landscapes, held close by the people who call them home.</p>
        </div>
        <div className="space-y-5">
          {hiddenGems.map((gem, index) => (
            <motion.article key={gem.name} initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} className="group grid overflow-hidden border border-white/10 bg-white/[0.035] sm:grid-cols-[1fr_0.9fr]">
              <div className="order-2 p-6 sm:order-1 sm:p-8">
                <p className="text-[9px] uppercase tracking-[0.2em] text-[#C4A47C]">0{index + 1} / {gem.region}</p>
                <h3 className="mt-5 font-heading text-4xl">{gem.name}</h3>
                <p className="mt-4 max-w-sm text-sm leading-7 text-white/58">{gem.story}</p>
                <Link href={`/explore?q=${encodeURIComponent(gem.name)}`} className="mt-7 inline-flex items-center gap-2 text-xs font-semibold">Discover place <ArrowUpRight className="size-3.5" /></Link>
              </div>
              <div className="relative order-1 aspect-16/10 overflow-hidden sm:order-2 sm:aspect-auto">
                <Image src={gem.image} alt={gem.imageAlt} fill sizes="(max-width: 640px) 100vw, 40vw" className="object-cover transition duration-700 group-hover:scale-[1.03]" />
              </div>
            </motion.article>
          ))}
        </div>
      </div>
    </section>
  );
}
