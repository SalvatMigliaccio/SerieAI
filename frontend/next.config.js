/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: "standalone",

  /**
   * Proxy /api/* → backend.
   *
   * Docker:     BACKEND_URL=http://backend:8000  (set in docker-compose)
   * Local dev:  falls back to http://localhost:8000
   *
   * The browser NEVER talks to the backend directly — all API calls go through
   * Next.js, which forwards them server-side. This eliminates CORS completely.
   */
  async rewrites() {
    const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";
    console.log(`[next.config] API proxy → ${backendUrl}`);
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

module.exports = nextConfig;
