import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import fs from "fs";
import path from "path";
import { gzipSync } from "zlib";

/**
 * Compresses what the build made, once, beside each file: the server finds
 * `name.gz` and sends it to who accepts it, at no cost to a small computer.
 * The page itself (index.html) is left as it is: it is served otherwise.
 */
const compressed = () => ({
  name: "compressed",
  apply: "build" as const,
  writeBundle(to: { dir?: string }, made: Record<string, unknown>) {
    for (const name of Object.keys(made)) {
      if (!/\.(js|css|svg)$/.test(name)) continue;
      const file = path.join(to.dir ?? "dist", name);
      fs.writeFileSync(
        `${file}.gz`,
        gzipSync(fs.readFileSync(file), { level: 9 }),
      );
    }
  },
});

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
    // What the page is made of, with the licences that ask to go with it.
    license: { fileName: "licenses/page.md" },
    // The browsers the page has always run in. Left to itself, the
    // build tool now aims at newer ones only, and a phone or tablet
    // a few years old would be shown a page without its layout.
    target: ["es2020", "edge88", "firefox78", "chrome87", "safari14"],
  },
  plugins: [react(), compressed()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
});
