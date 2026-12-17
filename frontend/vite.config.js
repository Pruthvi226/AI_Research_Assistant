import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const apiOrigin =
    process.env.REACT_APP_API_URL ||
    env.REACT_APP_API_URL ||
    "https://scientia-research-api.onrender.com";
  return {
    plugins: [react()],
    base: process.env.PUBLIC_URL || "/AI_Research_Assistant/",
    define: {
      "process.env.REACT_APP_API_URL": JSON.stringify(apiOrigin),
      "process.env.NODE_ENV": JSON.stringify(
        mode === "test"
          ? "test"
          : mode === "development"
            ? "development"
            : "production",
      ),
    },
    server: { proxy: { "/api": "http://localhost:5000" } },
    build: {
      outDir: process.env.BUILD_PATH || "build",
      emptyOutDir: true,
      sourcemap: false,
    },
    test: { globals: true, environment: "node", include: ["src/**/*.test.js"] },
  };
});
