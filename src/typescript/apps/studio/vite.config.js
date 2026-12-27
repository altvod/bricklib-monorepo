import { readFileSync } from "node:fs";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [{
    name: "studio-icons",
    transformIndexHtml(html) {
      return html.replace("<!-- icons -->", readFileSync(new URL("./src/icons.svg", import.meta.url), "utf8"));
    }
  }],
  server: {
    host: "127.0.0.1",
    port: Number(process.env.STUDIO_PORT || 8764),
    strictPort: true,
    proxy: { "/api": `http://127.0.0.1:${process.env.BRICKLIB_PORT || 8765}` }
  },
  build: { rollupOptions: { output: {entryFileNames: "app.js"} } }
});
