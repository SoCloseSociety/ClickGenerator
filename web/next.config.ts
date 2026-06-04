import type { NextConfig } from "next";

// Proxy /api/engine/* -> moteur FastAPI (evite CORS, garde l'URL du moteur cote serveur).
const ENGINE_URL = process.env.ENGINE_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/api/engine/:path*", destination: `${ENGINE_URL}/:path*` }];
  },
};

export default nextConfig;
