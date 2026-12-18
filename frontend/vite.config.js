import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  // всё статичное — под /opros/, чтобы наружу проксировался один префикс
  base: "/opros/static/",
  plugins: [react()],
  // мелкие файлы не встраиваются как data:, их запретила бы Content-Security-Policy
  build: { assetsInlineLimit: 0, modulePreload: { polyfill: false } },
});
