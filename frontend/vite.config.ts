import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "path";

export default defineConfig({
  server: {
    port: 3000,
    proxy: {
      "/api": {
        target: "http://localhost:5050",
        // The backend is asked under the name the browser used: it
        // refuses the requests of a page served under another.
        changeOrigin: false,
      },
    },
  },
  build: {
    outDir: "dist",
    // The browsers the page has always run in. Left to itself, the
    // build tool now aims at newer ones only, and a phone or tablet
    // a few years old would be shown a page without its layout.
    target: ["es2020", "edge88", "firefox78", "chrome87", "safari14"],
  },
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
});
