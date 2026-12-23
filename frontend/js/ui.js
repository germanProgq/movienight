// Общие детали интерфейса.

// Создаёт элемент: el("p", { class: "note" }, "Текст").
// Строки вставляются как текст, поэтому чужой HTML выполниться не может.
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name === "style") node.style.cssText = value;
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

export function field(label, props, hint) {
  return el("label", { class: "field" }, el("span", {}, label), el("input", props), hint && el("small", {}, hint));
}

export function select(label, name, options, onchange) {
  return el(
    "label",
    { class: "field" },
    el("span", {}, label),
    el("select", { name, onchange }, options.map(([value, text]) => el("option", { value }, text))),
  );
}

export function loader(text) {
  return el("p", { class: "loader", role: "status" }, el("i", { class: "reel" }), text);
}

export function toast(message, type = "success") {
  const node = el("p", { class: `toast toast-${type}` }, message);
  document.getElementById("toasts").append(node);
  setTimeout(() => node.remove(), 4500);
}

// Выполняет действие: блокирует кнопку, показывает загрузку, а при ошибке сообщение
export async function run(button, action) {
  if (button) {
    button.disabled = true;
    button.classList.add("is-loading");
  }
  try {
    await action();
  } catch (error) {
    if (!error.status && error.status !== 0) console.error(error);
    toast(error.status === undefined ? "Что-то пошло не так. Обновите страницу." : error.message, "error");
  } finally {
    if (button) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  }
}

// Окно с формой. onSubmit получает значения полей, после успеха окно закрывается
export function openForm({ title, fields, submit, danger, onSubmit }) {
  const button = el("button", { class: danger ? "button button-dark" : "button" }, submit);
  const form = el(
    "form",
    {
      onsubmit: (event) => {
        event.preventDefault();
        run(button, async () => {
          await onSubmit(Object.fromEntries(new FormData(form)));
          dialog.close();
        });
      },
    },
    el("h2", {}, title),
    fields,
    el(
      "div",
      { class: "actions" },
      button,
      el("button", { type: "button", class: "button button-plain", onclick: () => dialog.close() }, "Отмена"),
    ),
  );
  const dialog = el("dialog", { class: "dialog", onclose: () => dialog.remove() }, form);
  document.body.append(dialog);
  dialog.showModal();
}

export function openCurtain() {
  const curtain = document.getElementById("curtain");
  curtain.classList.remove("is-opening");
  void curtain.offsetWidth; // перезапускает анимацию
  curtain.classList.add("is-opening");
}

export function poster(movie) {
  const placeholder = () => el("span", { class: "poster poster-empty", "aria-hidden": "true" }, movie.title);
  if (!movie.poster_url) return placeholder();
  const image = el("img", { class: "poster", src: movie.poster_url, alt: "", loading: "lazy" });
  image.addEventListener("error", () => image.replaceWith(placeholder()));
  return image;
}

const pluralRules = new Intl.PluralRules("ru");

// plural(2, "фильм", "фильма", "фильмов") → "2 фильма"
export function plural(count, one, few, many) {
  const forms = { one, few, many };
  return `${count} ${forms[pluralRules.select(count)] ?? many}`;
}

export function formatDate(text, options) {
  return new Intl.DateTimeFormat("ru", options).format(new Date(text));
}

export const STATUS_NAMES = {
  nominating: "Выбираем фильмы",
  voting: "Идёт голосование",
  closed: "Завершён",
};
