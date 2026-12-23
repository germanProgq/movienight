// Запуск приложения и переходы между страницами.

import { session } from "./api.js";
import { showAuth } from "./auth.js";
import { showNight } from "./night.js";
import { showNights } from "./nights.js";
import { el, openCurtain, run, toast } from "./ui.js";

const app = document.getElementById("app");
let leavePage = null;
let visit = 0;

async function showPage() {
  leavePage?.();
  leavePage = null;
  const currentVisit = ++visit;

  if (!session.token) {
    showAuth(app, showPage);
    openCurtain();
    return;
  }

  const page = el("main", { class: "page" });
  app.replaceChildren(topBar(), page);
  window.scrollTo(0, 0);
  openCurtain();

  const nightId = location.hash.match(/^#\/night\/(\d+)$/)?.[1];
  await run(null, async () => {
    if (!nightId) return showNights(page);
    try {
      const leave = await showNight(page, nightId);
      if (currentVisit === visit) leavePage = leave;
      else leave();
    } catch (error) {
      if (session.token && currentVisit === visit) location.hash = "#/";
      throw error;
    }
  });
}

function topBar() {
  return el(
    "header",
    { class: "top-bar" },
    el("a", { class: "logo", href: "#/" }, "MovieNight"),
    el("span", {}, session.name),
    el("button", { class: "link", onclick: logout }, "Выйти"),
  );
}

function logout() {
  session.end();
  toast("Вы вышли из аккаунта.");
  if (location.hash === "#/" || !location.hash) showPage();
  else location.hash = "#/";
}

window.addEventListener("hashchange", showPage);
window.addEventListener("session-ended", showPage);
showPage();
