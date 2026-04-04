// @ts-check
import { initLang } from "./src/i18n.js";
import { MOCK_CONTACT } from "./src/mock.js";
import { createEditScreen } from "./src/ui/screens/edit.js";

const tg = globalThis.Telegram?.WebApp;

// Telegram lifecycle
if (tg) {
  tg.ready();
  tg.expand();
  if (tg.isVersionAtLeast("7.7")) {
    tg.disableVerticalSwipes();
  }
}

initLang();

const app = /** @type {HTMLElement} */ (document.getElementById("app"));
const screen = createEditScreen(MOCK_CONTACT);
app.appendChild(screen.el);
