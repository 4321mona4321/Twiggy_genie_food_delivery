// Proxy API calls to FastAPI, so no CORS setup is needed.
export default {
  experimental: { proxyTimeout: 120000 },
  async rewrites() {
    return [{ source: "/api/:path*", destination: "http://127.0.0.1:8000/api/:path*" }];
  },
};
