"use client";

import type { ImageLoaderProps } from "next/image";

export default function destinationLoader({ src, width }: ImageLoaderProps) {
  if (!src.startsWith("/images/destinations/") || !src.endsWith(".jpg")) return src;
  const size = width <= 480 ? 480 : width <= 1080 ? 1080 : 1920;
  return src.slice(0, -4) + "-" + size + ".webp";
}
