import type { NextConfig } from "next";

// Where the FastAPI server lives. Only the Next.js server uses this,
// the browser never sees it.
const API_URL = process.env.API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // The browser calls /api/... on the same address as the website.
  // Next.js passes those requests on to FastAPI. Because the browser
  // thinks it is talking to one site, the login cookie just works.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/:path*` }];
  },
};

export default nextConfig;
