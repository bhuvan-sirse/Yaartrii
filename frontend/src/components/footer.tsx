import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-[#242722]/10 bg-[#F8F7F2] px-5 py-10 text-[#242722] md:px-10">
      <div className="grid gap-8 sm:grid-cols-2 md:grid-cols-[1fr_auto]">
        <div>
          <p className="font-heading text-3xl tracking-[0.16em]">YATRII</p>
          <p className="mt-2 max-w-xs text-xs leading-5 text-[#242722]/55">Thoughtful journeys across Karnataka.</p>
        </div>
        <nav className="flex flex-wrap gap-x-6 gap-y-3 text-xs" aria-label="Footer navigation">
          <Link href="/explore" className="hover:underline">Explore</Link>
          <Link href="/festivals" className="hover:underline">Festivals</Link>
          <Link href="/stays" className="hover:underline">Stays</Link>
          <Link href="/profile" className="hover:underline">Traveller profile</Link>
        </nav>
      </div>
      <div className="mt-8 flex flex-col gap-2 border-t border-[#242722]/10 pt-5 text-[10px] uppercase tracking-[0.12em] text-[#242722]/45 sm:flex-row sm:justify-between">
        <span>© 2026 Yatrii · Karnataka, India</span>
        <Link href="/images/destinations/ATTRIBUTION.md" className="normal-case tracking-normal underline-offset-4 hover:underline">Photography credits</Link>
      </div>
    </footer>
  );
}

