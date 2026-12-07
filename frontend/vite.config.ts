// Builds the React demo into ONE script and ONE stylesheet. Python inlines
// both into a single offline HTML file (agoraiq.demo_site), so end users
// never need Node. The output is committed; CI checks it matches a rebuild.
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    // Vendored beUI sources import "@/lib/..." as in their own project.
    alias: {
      "@": fileURLToPath(new URL("./src/vendor/beui", import.meta.url)),
    },
  },
  // Library mode does not set this on its own; React needs it.
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  build: {
    outDir: "../src/agoraiq/demo_assets/react",
    emptyOutDir: true,
    sourcemap: false,
    lib: {
      entry: "src/demo/main.tsx",
      formats: ["iife"],
      name: "AgoraIQDemo",
      fileName: () => "demo.js",
      cssFileName: "demo",
    },
  },
});
