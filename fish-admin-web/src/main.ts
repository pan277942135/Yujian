import { createApp } from "vue";
import App from "./App.vue";
import "./style.css";
import { previewAdmin } from "./api";
createApp(App, {
  admin:
    import.meta.env.DEV || import.meta.env.FISH_ISOLATED === true
      ? previewAdmin
      : undefined,
}).mount("#app");
