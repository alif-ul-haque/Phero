import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

const here = (...parts: string[]) => path.resolve(import.meta.dirname, ...parts);

/** Writes sw.js with the names of all files of this build, so that the app opens offline. */
const offlineShell = (): Plugin => ({
  name: "offline-shell",
  apply: "build",
  generateBundle(_, bundle) {
    const built = Object.keys(bundle).filter((f) => /\.(js|css|woff2)$/.test(f));
    const pictures = readdirSync(here("public"), { recursive: true, encoding: "utf8" }).filter((f) => /\.(svg|webmanifest)$/.test(f));
    const files = JSON.stringify([...built, ...pictures].map((f) => "/" + f.replaceAll("\\", "/")).sort());
    const version = createHash("sha256").update(files).digest("hex").slice(0, 12);
    const source = readFileSync(here("scripts/sw.js"), "utf8").replace("__FILES__", files).replace("__VERSION__", version);
    this.emitFile({ type: "asset", fileName: "sw.js", source });
  },
});

// Builds to dist/, served by any static host (see ../vercel.json).
export default defineConfig({
  plugins: [react(), tailwindcss(), offlineShell()],
  resolve: {
    alias: { "@": here("src") },
  },
});
