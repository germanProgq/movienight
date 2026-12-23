// Страница «Афиша»: список киновечеров, поиск, фильтры и страницы.

import { api } from "./api.js";
import { el, field, formatDate, loader, openForm, plural, run, select, STATUS_NAMES, toast } from "./ui.js";

const PAGE_SIZE = 6;

export async function showNights(page) {
  const list = el("div", { class: "programme" });
  const pages = el("nav", { class: "pages", "aria-label": "Страницы" });
  const filters = el(
    "form",
    { class: "filters", role: "search", onsubmit: (event) => event.preventDefault() },
    field("Поиск", { name: "q", type: "search", placeholder: "Название вечера", maxlength: 60, oninput: searchLater }),
    select("Этап", "status", [["", "Все"], ...Object.entries(STATUS_NAMES)], () => load(1)),
    select("Моя роль", "role", [["", "Любая"], ["organizer", "Организатор"], ["participant", "Участник"]], () => load(1)),
    select("Порядок", "sort", [["date", "Сначала ранние"], ["-date", "Сначала поздние"], ["title", "По названию"]], () => load(1)),
  );

  page.replaceChildren(
    el(
      "header",
      { class: "programme-head" },
      el("h1", {}, "Афиша"),
      el(
        "div",
        { class: "actions" },
        el("button", { class: "button", onclick: createNight }, "Создать вечер"),
        el("button", { class: "button button-plain", onclick: joinNight }, "Войти по коду"),
      ),
    ),
    filters,
    list,
    pages,
  );

  let timer;
  function searchLater() {
    clearTimeout(timer);
    timer = setTimeout(() => load(1), 300);
  }

  let lastRequest = 0;
  async function load(number) {
    const requestNumber = ++lastRequest;
    list.replaceChildren(loader("Загружаем афишу"));
    pages.replaceChildren();
    // Пустые фильтры в запрос не попадают
    const chosen = [...new FormData(filters)].filter(([, value]) => value);
    const query = new URLSearchParams([...chosen, ["page", number], ["page_size", PAGE_SIZE]]);
    await run(null, async () => {
      try {
        const data = await api.get(`/nights?${query}`);
        if (requestNumber !== lastRequest) return; // пришёл ответ на старый поиск
        const isFiltered = chosen.some(([name]) => name !== "sort");
        list.replaceChildren(...(data.items.length ? data.items.map(nightRow) : [emptyList(isFiltered)]));
        drawPages(data);
      } catch (error) {
        list.replaceChildren(el("button", { class: "button button-plain", onclick: () => load(number) }, "Повторить загрузку"));
        throw error;
      }
    });
  }

  function drawPages({ page: current, pages: count }) {
    if (count < 2) return;
    pages.replaceChildren(
      el("button", { class: "button button-plain", disabled: current === 1, onclick: () => load(current - 1) }, "Назад"),
      el("span", {}, `${current} из ${count}`),
      el("button", { class: "button button-plain", disabled: current === count, onclick: () => load(current + 1) }, "Дальше"),
    );
  }

  await load(1);
}

function nightRow(night, index) {
  const details = night.winner
    ? `Смотрим: ${night.winner.title}`
    : `${plural(night.members_count, "участник", "участника", "участников")}, ${plural(night.films_count, "фильм", "фильма", "фильмов")}`;
  // Вместе с числом месяц стоит в нужном падеже: «16 января»
  const [day, month] = formatDate(night.date, { day: "numeric", month: "long" }).split(" ");
  return el(
    "a",
    { class: "night-row", href: `#/night/${night.id}`, style: `--row: ${index}` },
    el(
      "time",
      { datetime: night.date },
      el("b", {}, day),
      el("span", {}, month, el("br"), formatDate(night.date, { weekday: "short", hour: "2-digit", minute: "2-digit" })),
    ),
    el("span", { class: "night-name" }, el("strong", {}, night.title), el("span", {}, details)),
    el("span", { class: `status status-${night.status}` }, STATUS_NAMES[night.status]),
  );
}

function emptyList(isFiltered) {
  return el(
    "div",
    { class: "empty" },
    el("img", { src: "img/projector.webp", alt: "", width: 200, height: 200 }),
    el("h2", {}, isFiltered ? "Ничего не нашлось" : "Пока ни одного вечера"),
    el("p", {}, isFiltered ? "Измените запрос или фильтры." : "Создайте свой вечер или введите код, который прислал организатор."),
  );
}

export function nightFields(night) {
  const now = new Date();
  const today = new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  return [
    field("Название", { name: "title", required: true, maxlength: 60, value: night?.title, placeholder: "Фантастика у Ани" }),
    field("Дата и время", {
      name: "date",
      type: "datetime-local",
      required: true,
      min: night ? null : `${today}T00:00`,
      value: night?.date.slice(0, 16),
    }),
  ];
}

function createNight() {
  openForm({
    title: "Новый вечер",
    fields: nightFields(),
    submit: "Создать вечер",
    onSubmit: async (data) => {
      const night = await api.post("/nights", data);
      toast("Вечер создан. Отправьте друзьям код приглашения.");
      location.hash = `#/night/${night.id}`;
    },
  });
}

function joinNight() {
  openForm({
    title: "Войти по коду",
    fields: [field("Код приглашения", { name: "invite_code", required: true, maxlength: 20, class: "code-input", autocomplete: "off" })],
    submit: "Войти",
    onSubmit: async (data) => {
      const night = await api.post("/nights/join", data);
      toast(`Вы участвуете в вечере «${night.title}».`);
      location.hash = `#/night/${night.id}`;
    },
  });
}
