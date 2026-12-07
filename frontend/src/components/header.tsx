"use client";

import { ChevronDown, Globe2 } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";

export function Header() {
  return (
    <header className="absolute left-0 right-0 top-0 z-30 flex h-20 items-center justify-end px-5 text-white md:left-[68px] md:px-8">
      <div className="flex items-center gap-2">
        <DropdownMenu>
          <DropdownMenuTrigger className="flex h-9 items-center gap-2 rounded-full border border-white/20 bg-black/10 px-3 text-xs backdrop-blur-sm transition hover:bg-white/10" aria-label="Select language">
            <Globe2 className="size-3.5" />
            <span>EN</span>
            <ChevronDown className="size-3" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem>English</DropdownMenuItem>
            <DropdownMenuItem>ಕನ್ನಡ</DropdownMenuItem>
            <DropdownMenuItem>हिन्दी</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
        <button type="button" className="h-9 rounded-full border border-white/30 px-4 text-xs font-semibold backdrop-blur-sm transition hover:bg-white hover:text-[#203D32]">
          Sign in
        </button>
      </div>
    </header>
  );
}
