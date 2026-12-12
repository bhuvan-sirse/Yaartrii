import Link from "next/link";
import {Globe2} from "lucide-react";
export function Header() {
  return <header className="absolute inset-x-0 top-0 z-30 flex h-20 items-center justify-end gap-3 px-5 text-white md:left-[68px] md:px-8">
    <Link className="flex items-center gap-2 rounded-full bg-black/40 px-4 py-2 text-xs" href="/language"><Globe2 size={15}/>Phrasebook</Link>
    <Link className="rounded-full border border-white/50 bg-black/30 px-4 py-2 text-xs" href="/profile">My profile</Link>
  </header>;
}
