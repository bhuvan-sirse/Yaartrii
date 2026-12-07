"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { ArrowRight, ChevronLeft, ChevronRight, MapPin, Pause, Play, Search } from "lucide-react";
import { heroSlides } from "@/lib/data";

export function HomeHero() {
  const [slide, setSlide] = useState(0);
  const [paused, setPaused] = useState(false);
  const current = heroSlides[slide];

  useEffect(() => {
    if (paused) return;
    const timer = window.setInterval(() => setSlide((value) => (value + 1) % heroSlides.length), 7000);
    return () => window.clearInterval(timer);
  }, [paused]);

  const showPrevious = () => setSlide((value) => (value - 1 + heroSlides.length) % heroSlides.length);
  const showNext = () => setSlide((value) => (value + 1) % heroSlides.length);

  return (
    <section className="relative h-[92svh] min-h-[680px] overflow-hidden bg-[#203D32] text-white md:h-[94svh]">
      <AnimatePresence mode="sync">
        <motion.div
          key={current.name}
          initial={{ opacity: 0, scale: 1.04 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0 }}
          transition={{ opacity: { duration: 1.2 }, scale: { duration: 8 } }}
          className="absolute inset-0"
        >
          <Image src={current.image} alt={current.imageAlt} fill priority sizes="100vw" className="object-cover" />
        </motion.div>
      </AnimatePresence>
      <div className="absolute inset-0 bg-[linear-gradient(180deg,rgba(10,22,17,.42)_0%,rgba(10,22,17,.12)_38%,rgba(10,22,17,.52)_100%)]" />
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,transparent_0%,rgba(10,22,17,.08)_70%,rgba(10,22,17,.26)_100%)]" />

      <div className="relative z-10 flex h-full flex-col items-center justify-center px-5 pb-8 text-center md:px-24">
        <motion.p initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .25, duration: .8 }} className="mb-5 text-[10px] font-bold uppercase tracking-[0.38em] text-white/80">
          Discover Karnataka
        </motion.p>
        <motion.h1 initial={{ opacity: 0, letterSpacing: "0.04em", y: 18 }} animate={{ opacity: 1, letterSpacing: "0.18em", y: 0 }} transition={{ delay: .1, duration: 1.4, ease: "easeOut" }} className="font-heading text-[18vw] leading-[0.78] sm:text-[140px] md:text-[170px] lg:text-[210px]">
          YATRII
        </motion.h1>
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .8, duration: .8 }} className="mt-8">
          <p className="font-heading text-2xl italic sm:text-3xl md:text-4xl">Explore more. Travel smarter.</p>
          <p className="mt-2 text-xs tracking-[0.12em] text-white/78">Discover the soul of Karnataka</p>
        </motion.div>

        <motion.form initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 1, duration: .8 }} className="mt-9 flex w-full max-w-[590px] items-center rounded-full border border-white/25 bg-[#F8F7F2] p-1.5 text-[#242722] shadow-2xl" action="/explore">
          <MapPin className="ml-4 size-4 shrink-0 text-[#203D32]" />
          <label htmlFor="destination" className="sr-only">Search Karnataka destinations</label>
          <input id="destination" name="q" placeholder="Where will you wander?" className="h-12 min-w-0 flex-1 bg-transparent px-3 text-sm outline-none placeholder:text-[#242722]/55" />
          <button type="submit" className="grid size-12 shrink-0 place-items-center rounded-full bg-[#203D32] text-white transition hover:bg-[#2e5545]" aria-label="Search destinations">
            <Search className="size-4" />
          </button>
        </motion.form>

        <div className="absolute bottom-7 left-5 flex items-center gap-2 text-[10px] uppercase tracking-[0.18em] text-white/75 md:left-24">
          <span>{String(slide + 1).padStart(2, "0")}</span>
          <span className="h-px w-12 bg-white/45" />
          <span>{current.name}</span>
        </div>
      </div>
      <a href="#places" className="absolute bottom-7 right-5 z-10 hidden items-center gap-2 text-[10px] uppercase tracking-[0.18em] text-white/80 md:flex">
        Explore <ArrowRight className="size-3.5" />
      </a>

      {/* Slideshow controls */}
      <div className="absolute bottom-24 left-1/2 z-20 flex -translate-x-1/2 items-center gap-1 rounded-full border border-white/20 bg-black/15 p-1 backdrop-blur-md" role="group" aria-label="Slideshow controls">
        <button type="button" onClick={showPrevious} className="grid size-9 place-items-center rounded-full transition hover:bg-white/20" aria-label="Previous destination">
          <ChevronLeft className="size-4" />
        </button>
        <button type="button" onClick={() => setPaused((value) => !value)} className="grid size-9 place-items-center rounded-full transition hover:bg-white/20" aria-label={paused ? "Play slideshow" : "Pause slideshow"}>
          {paused ? <Play className="size-4" /> : <Pause className="size-4" />}
        </button>
        <button type="button" onClick={showNext} className="grid size-9 place-items-center rounded-full transition hover:bg-white/20" aria-label="Next destination">
          <ChevronRight className="size-4" />
        </button>
      </div>
    </section>
  );
}
