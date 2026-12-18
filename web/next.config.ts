import path from "node:path";
import type { NextConfig } from "next";

const repoRoot = path.join(__dirname, "..");

const nextConfig: NextConfig = {
  // web/ imports TypeScript from ../shared, so the build root is the repository.
  turbopack: { root: repoRoot },
  outputFileTracingRoot: repoRoot,
  // Stops Next.js from adding an AGENTS.md file to the project.
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default nextConfig;
