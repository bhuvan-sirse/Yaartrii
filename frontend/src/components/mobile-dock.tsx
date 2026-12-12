"use client";

import Link from "next/link";
import { useState } from "react";
import { Bot, Compass, Heart, Home, MoreHorizontal, Sparkles, UserRound, X } from "lucide-react";

export function MobileDock() {
  const [open, setOpen] = useState(false);
  return (
    <>
      {open && (
        <div className="fixed inset-x-3 bottom-20 z-50 grid grid-cols-3 gap-2 rounded-xl border border-[#203D32]/10 bg-[#F8F7F2] p-3 shadow-2xl md:hidden">
          {["festivals","stays","food","transportation","budget","language"].map(path=><Link key={path} href={"/"+path} onClick={()=>setOpen(false)} className="rounded-lg py-3 text-center text-xs capitalize">{path}</Link>)}
          <Link href="/trip-planner" onClick={() => setOpen(false)} className="flex flex-col items-center gap-1 rounded-lg py-3 text-[10px] text-[#203D32]"><Sparkles className="size-5" />Trip planner</Link>
          <Link href="/saved" onClick={() => setOpen(false)} className="flex flex-col items-center gap-1 rounded-lg py-3 text-[10px] text-[#203D32]"><Heart className="size-5" />Saved trips</Link>
          <Link href="/profile" onClick={() => setOpen(false)} className="flex flex-col items-center gap-1 rounded-lg py-3 text-[10px] text-[#203D32]"><UserRound className="size-5" />Profile</Link>
        </div>
      )}
      <nav className="fixed inset-x-3 bottom-3 z-50 flex h-[62px] items-center justify-around rounded-2xl border border-white/40 bg-[#203D32]/95 px-2 text-white shadow-2xl backdrop-blur-xl md:hidden" aria-label="Mobile navigation">
        <Link href="/" className="flex w-14 flex-col items-center gap-1 text-[9px]"><Home className="size-[19px]" />Home</Link>
        <Link href="/explore" className="flex w-14 flex-col items-center gap-1 text-[9px]"><Compass className="size-[19px]" />Explore</Link>
        <Link href="/assistant" className="-mt-7 grid size-14 place-items-center rounded-full border-4 border-[#203D32] bg-[#C4A47C] text-[#203D32] shadow-lg" aria-label="Open AI travel assistant"><Bot className="size-6" /></Link>
        <Link href="/bookings" className="flex w-14 flex-col items-center gap-1 text-[9px]"><Heart className="size-[19px]" />Bookings</Link>
        <button type="button" onClick={() => setOpen((value) => !value)} className="flex w-14 flex-col items-center gap-1 text-[9px]" aria-expanded={open}>{open ? <X className="size-[19px]" /> : <MoreHorizontal className="size-[19px]" />}More</button>
      </nav>
    </>
  );
}

