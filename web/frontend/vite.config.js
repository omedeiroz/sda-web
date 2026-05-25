import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em dev, redireciona /api/* para o backend FastAPI (porta 8002).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8002",
        changeOrigin: true,
      },
    },
  },
});
