import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  async rewrites() {
    if (process.env.VERCEL) return [];
    const catalogue = process.env.CATALOGUE_URL || "http://127.0.0.1:8000";
    const ai = process.env.AI_URL || "http://127.0.0.1:8001";
    return [
      { source: "/travel-api/:path*", destination: catalogue + "/api/:path*" },
      { source: "/ai-api/:path*", destination: ai + "/api/:path*" },
    ];
  },
  cacheComponents: true,
  partialPrefetching: true,
  images: {
    loader: "custom",
    loaderFile: "./src/lib/destination-loader.ts",
    remotePatterns: [
      { protocol: "https", hostname: "images.unsplash.com" },
    ],
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  allowedDevOrigins: ["192.168.1.3"],
};

export default nextConfig;


