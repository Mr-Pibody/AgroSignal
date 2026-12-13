import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Le frontend parle à l'API sur le même origine en production (build servi par FastAPI).
// En développement, un proxy évite toute configuration CORS supplémentaire.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    strictPort: true,
    allowedHosts: true,
    proxy: {
      "/api": {
        target: process.env.VITE_API_TARGET ?? "http://127.0.0.1:8000",
        changeOrigin: false,
      },
      "/health": { target: process.env.VITE_API_TARGET ?? "http://127.0.0.1:8000" },
      "/ready": { target: process.env.VITE_API_TARGET ?? "http://127.0.0.1:8000" },
    },
  },
  preview: { host: "0.0.0.0", port: 4173, allowedHosts: true },
  build: { outDir: "dist", sourcemap: false, chunkSizeWarningLimit: 900 },
    test: {
    environment: "jsdom",
    environmentOptions: {
      jsdom: {
        url: "http://localhost/",
      },
    },
    globals: true,
    setupFiles: ["./vitest.setup.ts"],
    css: false,
    include: ["src/**/*.test.{ts,tsx}"],
  },
});

