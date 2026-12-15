import type { NextConfig } from "next";

// Python API (папка api/ в корне репо). Локально: API_URL=http://127.0.0.1:8000.
// Без API_URL сайт работает в демо-режиме на снимке данных (src/app/api/[...path]/route.ts).
const API_URL = process.env.API_URL;

const nextConfig: NextConfig = {
  turbopack: {
    rules: { "*.css": { loaders: ["@tailwindcss/turbopack"] } },
  },
  async rewrites() {
    // beforeFiles: при заданном API_URL запросы идут на сервер, а не в демо-обработчик
    return { beforeFiles: API_URL ? [{ source: "/api/:path*", destination: `${API_URL}/:path*` }] : [], afterFiles: [], fallback: [] };
  },
};

export default nextConfig;
