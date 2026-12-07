// Builds the Study-centred interface into ONE script and ONE stylesheet next
// to a hand-written index.html. The output is committed so users never need
// Node; CI rebuilds it and fails if the committed copy differs.
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src/vendor/beui", import.meta.url)),
    },
  },
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  build: {
    outDir: "../src/agoraiq/web/static/next",
    // index.html lives in this folder and is not generated.
    emptyOutDir: false,
    sourcemap: false,
    lib: {
      entry: "src/app/main.tsx",
      formats: ["iife"],
      name: "AgoraIQApp",
      fileName: () => "app.js",
      cssFileName: "app",
    },
  },
});
