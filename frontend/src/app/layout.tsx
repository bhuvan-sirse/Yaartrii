import type { Metadata } from "next";
import { Cormorant_Garamond, Manrope } from "next/font/google";
import "./globals.css";
import { Sidebar } from "@/components/sidebar";
import { MobileDock } from "@/components/mobile-dock";
import { FloatingAssistant } from "@/components/floating-assistant";
import { Suspense } from "react";

const cormorant = Cormorant_Garamond({
  variable: "--font-heading",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});

const manrope = Manrope({
  variable: "--font-sans",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Yatrii — Explore Karnataka",
  description:
    "Discover the soul of Karnataka with curated journeys and thoughtful travel tools.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      data-scroll-behavior="smooth"
      className={`${cormorant.variable} ${manrope.variable} h-full antialiased`}
    >
      <body className="min-h-full">
        <Suspense fallback={null}>
          <Sidebar />
        </Suspense>
        <MobileDock />
        <FloatingAssistant />
        {children}
      </body>
    </html>
  );
}
