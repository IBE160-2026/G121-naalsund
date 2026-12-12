import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { parseEnv } from "node:util";

import type { NextConfig } from "next";

// DEV_LAN_ORIGIN lives in the repo-root .env (README "Phone on the same Wi-Fi"), but Next
// only loads frontend/.env*. Read it from ../.env; a real env var wins, and a missing file
// (e.g. the Docker build) is fine.
function devLanOrigin(): string {
  if (process.env.DEV_LAN_ORIGIN) return process.env.DEV_LAN_ORIGIN;
  const rootEnv = path.resolve(process.cwd(), "..", ".env");
  if (!existsSync(rootEnv)) return "";
  return parseEnv(readFileSync(rootEnv, "utf8")).DEV_LAN_ORIGIN ?? "";
}

const DEV_LAN_ORIGIN = devLanOrigin();

const nextConfig: NextConfig = {
  // Self-contained server for the Docker image (node .next/standalone/server.js).
  output: "standalone",
  // Dev only: lets a phone on the same Wi-Fi load `npm run dev` assets through Caddy (AD-25).
  allowedDevOrigins: DEV_LAN_ORIGIN ? [DEV_LAN_ORIGIN] : [],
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
};

export default nextConfig;
