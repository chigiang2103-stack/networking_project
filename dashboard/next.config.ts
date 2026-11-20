import type { NextConfig } from "next"

const nextConfig: NextConfig = {
  experimental: {
    agentUpgrade: "security",
  },
  // Production: Caddy serves dashboard and API on one origin. Dev only: proxy to FastAPI.
  async rewrites() {
    if (process.env.NODE_ENV === "production") return []
    return [{ source: "/api/:path*", destination: "http://127.0.0.1:8000/api/:path*" }]
  },
}

export default nextConfig
