// Disposable loopback integration fixture. The normal Vite config is unchanged.
import { defineConfig } from "vite";
export default defineConfig({
  server: {
    host: "127.0.0.1", port: 58815, strictPort: true,
    proxy: {
      "/v1": { target: "http://127.0.0.1:58814", changeOrigin: true },
      "/fixture-stats": { target: "http://127.0.0.1:58814", changeOrigin: true },
    },
  },
});
