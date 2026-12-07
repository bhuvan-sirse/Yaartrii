"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import {
  BedDouble, Bot, Bookmark, Calculator, ChevronLeft, ChevronRight,
  Compass, PartyPopper, Home, Languages, Sparkles, UserRound,
  UtensilsCrossed, WalletCards, Route,
} from "lucide-react";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

const groups = [
  { label: "Discover", items: [
    { label: "Home", href: "/", icon: Home },
    { label: "Explore Karnataka", href: "/explore", icon: Compass },
    { label: "Festivals", href: "/festivals", icon: PartyPopper },
  ]},
  { label: "Travel Services", items: [
    { label: "Stays", href: "/stays", icon: BedDouble },
    { label: "Local Food", href: "/food", icon: UtensilsCrossed },
    { label: "Transportation", href: "/transportation", icon: Route },
  ]},
  { label: "Smart Travel Tools", items: [
    { label: "AI Trip Planner", href: "/trip-planner", icon: Sparkles },
    { label: "AI Travel Assistant", href: "/assistant", icon: Bot },
    { label: "Budget Calculator", href: "/budget", icon: Calculator },
    { label: "Language Helper", href: "/language", icon: Languages },
  ]},
  { label: "Account", items: [
    { label: "My Bookings", href: "/bookings", icon: WalletCards },
    { label: "Saved Trips", href: "/saved", icon: Bookmark },
    { label: "Profile", href: "/profile", icon: UserRound },
  ]},
];

export function Sidebar() {
  const pathname = usePathname();
  const [pinned, setPinned] = useState(false);
  const [hovered, setHovered] = useState(false);
  const expanded = pinned || hovered;

  return (
    <TooltipProvider>
      <aside
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        className={`fixed left-0 top-0 z-40 hidden h-dvh border-r border-white/10 bg-[#203D32] text-[#F8F7F2] transition-[width] duration-300 md:flex ${expanded ? "w-[240px]" : "w-[68px]"}`}
        aria-label="Primary navigation"
      >
        <div className="flex h-full w-full flex-col">
          <Link href="/" className="flex h-20 shrink-0 items-center border-b border-white/10 px-[17px]" aria-label="Yatrii home">
            <span className="grid size-9 shrink-0 place-items-center rounded-full border border-[#C4A47C]/60 text-sm font-semibold">Y</span>
            <span className={`ml-3 overflow-hidden font-heading text-xl tracking-[0.22em] transition-opacity ${expanded ? "opacity-100" : "opacity-0"}`}>YATRII</span>
          </Link>

          <nav className="flex-1 overflow-y-auto px-3 py-4">
            {groups.map((group) => (
              <div key={group.label} className="mb-5">
                {expanded && <p className="mb-2 px-2 text-[9px] font-bold uppercase tracking-[0.16em] text-[#B5BEA9]">{group.label}</p>}
                <div className="space-y-1">
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    const active = pathname === item.href;
                    const link = (
                      <Link
                        href={item.href}
                        aria-current={active ? "page" : undefined}
                        className={`group relative flex h-11 items-center rounded-sm px-3 transition-colors ${active ? "bg-white/10 text-white" : "text-white/72 hover:bg-white/[0.07] hover:text-white"}`}
                      >
                        {active && <span className="absolute -left-3 h-6 w-0.5 bg-[#C4A47C]" />}
                        <Icon className="size-[18px] shrink-0" strokeWidth={1.7} />
                        <span className={`ml-3 whitespace-nowrap text-[13px] transition-opacity ${expanded ? "opacity-100" : "opacity-0"}`}>{item.label}</span>
                      </Link>
                    );
                    return (
                      <Tooltip key={item.href}>
                        <TooltipTrigger asChild>{link}</TooltipTrigger>
                        <TooltipContent side="right">{item.label}</TooltipContent>
                      </Tooltip>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>

          <button
            type="button"
            onClick={() => setPinned((value) => !value)}
            className="m-3 flex h-10 items-center justify-center rounded-sm border border-white/10 text-white/70 hover:bg-white/[0.07]"
            aria-label={pinned ? "Collapse sidebar" : "Expand sidebar"}
          >
            {pinned ? <ChevronLeft className="size-4" /> : <ChevronRight className="size-4" />}
          </button>
        </div>
      </aside>
    </TooltipProvider>
  );
}
