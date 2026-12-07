"use client";

import { Bookmark } from "lucide-react";
import { useEffect, useState } from "react";

const STORAGE_KEY = "yatrii-saved-destinations";

export function SaveButton({ slug, name, large = false }: { slug: string; name: string; large?: boolean }) {
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      try {
        const values = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]") as string[];
        setSaved(values.includes(slug));
      } catch { setSaved(false); }
    });
    return () => window.cancelAnimationFrame(frame);
  }, [slug]);

  const toggle = () => {
    const values = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]") as string[];
    const next = values.includes(slug) ? values.filter((value) => value !== slug) : [...values, slug];
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    setSaved(next.includes(slug));
  };

  return (
    <button type="button" onClick={toggle} aria-pressed={saved} aria-label={`${saved ? "Remove" : "Save"} ${name}`} className={large ? "inline-flex h-12 items-center gap-2 rounded-full bg-[#203D32] px-5 text-xs font-semibold text-white transition hover:bg-[#2e5545]" : "grid size-10 place-items-center rounded-full border border-white/40 bg-[#203D32]/35 text-white backdrop-blur-md transition hover:bg-[#203D32]/75"}>
      <Bookmark className="size-4" fill={saved ? "currentColor" : "none"} />
      {large && <span>{saved ? "Saved" : "Save destination"}</span>}
    </button>
  );
}
