// Throwaway dev server for the Study page prototype (proto/study-page).
// Not part of the product build.
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url));

export default defineConfig({
  root: here("./prototype"),
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": here("./src/vendor/beui"),
    },
  },
  server: { fs: { allow: [".."] }, port: 5199 },
});
