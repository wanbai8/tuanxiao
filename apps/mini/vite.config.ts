import { defineConfig, type Plugin } from "vite";
import uni from "@dcloudio/vite-plugin-uni";

function scssModernApi(): Plugin {
  return {
    name: "tuanxiao-scss-modern-api",
    config(config) {
      const scss = config.css?.preprocessorOptions?.scss;
      return {
        css: {
          preprocessorOptions: {
            scss: {
              ...(typeof scss === "object" && scss !== null ? scss : {}),
              api: "modern-compiler",
              silenceDeprecations: ["legacy-js-api"],
            },
          },
        },
      };
    },
  };
}

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [uni(), scssModernApi()],
});
