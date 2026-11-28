import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  base: "/ui/",   // the app is served by the API at /ui
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/ask": "http://127.0.0.1:8000",
      "/projects": "http://127.0.0.1:8000",
      "/questions": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000",
      "/bench": "http://127.0.0.1:8000",
      "/log": "http://127.0.0.1:8000",
      "/auth": "http://127.0.0.1:8000",
      "/records": "http://127.0.0.1:8000",
      "/review": "http://127.0.0.1:8000",
      "/timeline": "http://127.0.0.1:8000",
      "/uploads": "http://127.0.0.1:8000",
      "/cost": "http://127.0.0.1:8000",
    },
  },
});
