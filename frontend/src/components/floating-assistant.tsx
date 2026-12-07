import Link from "next/link";
import { Bot } from "lucide-react";

export function FloatingAssistant() {
  return (
    <Link href="/assistant" className="fixed bottom-24 right-4 z-40 grid size-12 place-items-center rounded-full bg-[#C4A47C] text-[#203D32] shadow-xl ring-4 ring-[#F8F7F2]/70 transition hover:-translate-y-1 md:bottom-6 md:right-6" aria-label="Open AI travel assistant">
      <Bot className="size-5" />
    </Link>
  );
}
