import path from "node:path";

import type { NextConfig } from "next";

// Where the FastAPI server lives. Only the Next.js server uses this,
// the browser never sees it.
const API_URL = process.env.API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  // The dev tools button sat on top of the sidebar's avatar. Bottom right is free.
  devIndicators: { position: "bottom-right" },
  experimental: {
    // Next.js only passes the first 10 MB of a request on to the API, then hangs up.
    // Uploads can be 25 MB (max_upload_mb in the API), plus a little for the form around the file.
    proxyClientMaxBodySize: "26mb",
  },
  partialPrefetching: true,
  turbopack: {
    // This folder is the app. Without this, a stray lockfile higher up can make
    // Next.js treat the whole repo as the app and fail to find files like proxy.ts.
    root: path.join(__dirname),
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
