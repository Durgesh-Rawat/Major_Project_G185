import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  allowedDevOrigins: ["127.0.0.1"],
  images: {
    // Remote images (company logos / avatars) can be allowed here once the backend host is known.
    remotePatterns: [],
  },
};

export default nextConfig;
