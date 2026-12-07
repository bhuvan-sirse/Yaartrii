import Link from "next/link";

export const instant = false;

export default async function PlaceholderPage({ params }: { params: Promise<{ module: string[] }> }) {
  const { module } = await params;
  const title = module.map((part) => part.replace(/-/g, " ")).join(" · ");

  return (
    <main className="min-h-dvh bg-[#F8F7F2] px-6 py-24 text-[#242722] md:ml-[68px] md:px-12">
      <div className="mx-auto max-w-3xl border-t border-[#203D32]/20 pt-10">
        <p className="mb-4 text-[10px] font-bold uppercase tracking-[0.24em] text-[#203D32]/60">Yatrii experience</p>
        <h1 className="font-heading text-5xl capitalize md:text-7xl">{title}</h1>
        <p className="mt-6 max-w-lg text-sm leading-7 text-[#242722]/60">This journey is being thoughtfully prepared. In the meantime, return to the curated Karnataka guide.</p>
        <Link href="/" className="mt-8 inline-flex border-b border-[#203D32] pb-1 text-xs font-semibold">Return home</Link>
      </div>
    </main>
  );
}
