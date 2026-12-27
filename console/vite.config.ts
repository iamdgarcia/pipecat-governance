import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// The API lives on the governance server (default :8000). Dev/preview proxy
// keeps the console same-origin with /api so the production deployment
// (server serving dist/) needs no CORS.
const proxy = {
  "/api": "http://localhost:8000",
  "/ingest": "http://localhost:8000",
};

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { proxy },
  preview: { proxy },
});
