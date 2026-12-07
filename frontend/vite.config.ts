import { loadEnv } from "vite";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const localApiTarget = "http://127.0.0.1:8000";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  const configuredApiTarget = env.VITE_API_BASE_URL?.trim().replace(/\/+$/, "");
  if (configuredApiTarget && configuredApiTarget !== localApiTarget) {
    throw new Error(
      `VITE_API_BASE_URL must be ${localApiTarget} for local development; received ${configuredApiTarget}.`,
    );
  }

  return {
    plugins: [react()],
    server: {
      host: "127.0.0.1",
      port: 5175,
      strictPort: true,
      proxy: {
        "/api/mof-simulator/ws": {
          target: localApiTarget,
          changeOrigin: false,
          ws: true,
        },
        "/api": {
          target: localApiTarget,
          changeOrigin: false,
        },
      },
    },
  };
});
