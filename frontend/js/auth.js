// Страница входа и регистрации.

import { api, session } from "./api.js";
import { el, field, run } from "./ui.js";

export function showAuth(app, onLogin) {
  let isRegistering = false;
  const form = el("form", { class: "auth-form", onsubmit: submit });

  function draw() {
    const button = el("button", { class: "button button-wide" }, isRegistering ? "Создать аккаунт" : "Войти");
    form.replaceChildren(
      el("h2", {}, isRegistering ? "Новый аккаунт" : "Вход"),
      ...(isRegistering
        ? [field("Имя", { name: "display_name", required: true, minlength: 2, maxlength: 40, autocomplete: "name" })]
        : []),
      field("Почта", { name: "email", type: "email", required: true, autocomplete: "email" }),
      field(
        "Пароль",
        {
          name: "password",
          type: "password",
          required: true,
          minlength: isRegistering ? 8 : null,
          autocomplete: isRegistering ? "new-password" : "current-password",
        },
        isRegistering && "Не меньше 8 символов",
      ),
      button,
      el(
        "p",
        { class: "auth-switch" },
        isRegistering ? "Уже есть аккаунт? " : "Впервые здесь? ",
        el("button", { type: "button", class: "link", onclick: toggle }, isRegistering ? "Войти" : "Создать аккаунт"),
      ),
    );
  }

  function toggle() {
    isRegistering = !isRegistering;
    draw();
    form.querySelector("input").focus();
  }

  function submit(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    run(form.querySelector(".button"), async () => {
      if (isRegistering) await api.post("/auth/register", data);
      session.start(await api.post("/auth/login", { email: data.email, password: data.password }));
      onLogin();
    });
  }

  draw();
  app.replaceChildren(
    el(
      "main",
      { class: "auth" },
      el(
        "div",
        { class: "auth-art" },
        el("h1", {}, "MovieNight"),
        el(
          "div",
          { class: "auth-scene" },
          el("img", { src: "img/hero.webp", alt: "Друзья в кинозале смотрят на экран", width: 1536, height: 1024 }),
          el("p", {}, "Предложите фильмы, проголосуйте и смотрите то, что выбрали все."),
        ),
      ),
      el("div", { class: "auth-panel" }, form),
    ),
  );
}
