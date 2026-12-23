// Страница одного киновечера: фильмы, голосование и результаты.

import { api } from "./api.js";
import { nightFields } from "./nights.js";
import { filmGrid, results, searchPanel } from "./films.js";
import { el, formatDate, loader, openForm, plural, run, toast } from "./ui.js";

const REFRESH_MS = 5000;
const STAGES = [["nominating", "Выбор фильмов"], ["voting", "Голосование"], ["closed", "Результат"]];

// Возвращает функцию, которая останавливает обновление при уходе со страницы
export async function showNight(page, id) {
  const url = `/nights/${id}`;
  let data = null;
  let stopped = false;

  const header = el("header", { class: "night-head" });
  const content = el("section", { class: "night-main" });
  const side = el("aside", { class: "night-side" });
  const search = searchPanel((movie, button) =>
    act(button, () => api.post(`${url}/nominations`, { imdb_id: movie.imdb_id }), `«${movie.title}» теперь в списке.`),
  );
  page.replaceChildren(loader("Открываем вечер"));

  async function load() {
    const [night, members, films] = await Promise.all([
      api.get(url),
      api.get(`${url}/members`),
      api.get(`${url}/nominations`),
    ]);
    const outcome = night.status === "closed" ? await api.get(`${url}/results`) : null;
    return { night, members, films, outcome };
  }

  // Перерисовывает страницу, только если данные изменились
  async function refresh() {
    const fresh = await load();
    if (stopped || JSON.stringify(fresh) === JSON.stringify(data)) return;
    const previous = data;
    data = fresh;
    const focused = document.activeElement?.dataset.key;
    header.replaceChildren(...drawHeader());
    side.replaceChildren(...drawSide());
    drawContent(previous);
    if (focused) page.querySelector(`[data-key="${focused}"]`)?.focus();
  }

  function act(button, action, message) {
    return run(button, async () => {
      await action();
      if (message) toast(message);
      await refresh();
    });
  }

  const can = (permission) => data.night.permissions.includes(permission);

  function drawHeader() {
    const { night } = data;
    return [
      el(
        "div",
        { class: "beam" },
        el("h1", {}, night.title),
        el("p", {}, formatDate(night.date, { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })),
      ),
      el("img", { class: "head-projector", src: "img/projector.webp", alt: "", width: 200, height: 200 }),
      el(
        "ol",
        { class: "stages" },
        STAGES.map(([status, name]) => el("li", { "aria-current": status === night.status ? "step" : null }, name)),
      ),
    ];
  }

  function drawSide() {
    const { night, members } = data;
    return [
      night.status !== "closed" &&
        el(
          "button",
          { class: "ticket", onclick: copyCode, "data-key": "code" },
          el("span", {}, "Код приглашения"),
          el("b", {}, night.invite_code),
          el("small", {}, "Нажмите, чтобы скопировать"),
        ),
      el("h2", {}, plural(members.length, "участник", "участника", "участников")),
      el(
        "ul",
        { class: "members" },
        members.map((member) => el("li", {}, member.display_name, member.role === "organizer" && el("small", {}, "организатор"))),
      ),
      can("edit") &&
        el(
          "div",
          { class: "actions" },
          night.status !== "closed" && el("button", { class: "button button-plain", onclick: editNight }, "Изменить"),
          el("button", { class: "button button-plain", onclick: deleteNight }, "Удалить вечер"),
        ),
    ].filter(Boolean);
  }

  function drawContent(previous) {
    const { night, films, outcome } = data;
    if (night.status === "nominating") {
      const parts = [listHeading("Список фильмов", startButton()), filmList()];
      // Поиск остаётся на месте, чтобы обновление не стёрло набранный текст
      if (search.isConnected) {
        while (search.nextSibling) search.nextSibling.remove();
        content.append(...parts);
      } else content.replaceChildren(search, ...parts);
    } else if (night.status === "voting") {
      content.replaceChildren(listHeading("Ваш голос", closeButton()), votingNote(), filmGrid(films, votingCard(previous)));
    } else {
      const pick = outcome.outcome === "tie" && can("settle_tie") ? chooseWinner : null;
      content.replaceChildren(...results(outcome, pick));
    }
  }

  const listHeading = (title, button) => el("div", { class: "section-head" }, el("h2", {}, title), button);

  function startButton() {
    if (!can("change_status")) return null;
    return el("button", { class: "button", onclick: (event) => changeStatus(event, "voting", "Голосование началось.") }, "Начать голосование");
  }

  function closeButton() {
    if (!can("change_status")) return null;
    return el("button", { class: "button", onclick: (event) => changeStatus(event, "closed", "Голосование закрыто.") }, "Закрыть голосование");
  }

  function changeStatus(event, status, message) {
    act(event.currentTarget, () => api.patch(`${url}/status`, { status }), message);
  }

  function filmList() {
    if (!data.films.length) return el("p", { class: "note" }, "Здесь пока пусто. Найдите фильм и предложите его первым.");
    return filmGrid(data.films, (film) => ({
      note: `Идея: ${film.nominated_by}`,
      button:
        can("remove_film") &&
        el(
          "button",
          {
            class: "link",
            "aria-label": `Убрать ${film.movie.title}`,
            onclick: (event) => act(event.currentTarget, () => api.delete(`/nominations/${film.id}`), "Фильм убран из списка."),
          },
          "Убрать",
        ),
    }));
  }

  function votingNote() {
    const { night } = data;
    return el(
      "p",
      { class: "note" },
      `Проголосовало ${night.votes_count} из ${night.members_count}. Счёт откроется, когда организатор закроет голосование. `,
      night.my_vote &&
        el("button", { class: "link", onclick: (event) => act(event.currentTarget, () => api.delete(`${url}/votes/me`), "Голос отозван.") }, "Отозвать голос"),
    );
  }

  function votingCard(previous) {
    const { my_vote } = data.night;
    return (film) => ({
      isChosen: film.id === my_vote,
      isNew: film.id === my_vote && previous !== null && previous.night.my_vote !== my_vote,
      onChoose: (event) => {
        if (film.id === my_vote) return;
        const body = { nomination_id: film.id };
        act(event.currentTarget, () => (my_vote ? api.put(`${url}/votes/me`, body) : api.post(`${url}/votes`, body)));
      },
    });
  }

  function chooseWinner(film, button) {
    act(button, () => api.patch(`${url}/winner`, { nomination_id: film.id }), `Смотрим «${film.movie.title}».`);
  }

  function copyCode(event) {
    run(event.currentTarget, async () => {
      try {
        await navigator.clipboard.writeText(data.night.invite_code);
        toast("Код скопирован.");
      } catch {
        toast(`Скопируйте код вручную: ${data.night.invite_code}`, "error");
      }
    });
  }

  function editNight() {
    openForm({
      title: "Изменить вечер",
      fields: nightFields(data.night),
      submit: "Сохранить",
      onSubmit: async (body) => {
        await api.put(url, body);
        toast("Изменения сохранены.");
        await refresh();
      },
    });
  }

  function deleteNight() {
    openForm({
      title: "Удалить вечер?",
      fields: [el("p", {}, "Фильмы, голоса и результат исчезнут у всех участников. Вернуть их не получится.")],
      submit: "Удалить вечер",
      danger: true,
      onSubmit: async () => {
        await api.delete(url);
        toast("Вечер удалён.");
        location.hash = "#/";
      },
    });
  }

  await refresh();
  page.replaceChildren(header, el("div", { class: "night-body" }, content, side));

  // Друзья меняют тот же вечер, поэтому страница сама проверяет новости
  const timer = setInterval(async () => {
    if (document.hidden) return;
    try {
      await refresh();
    } catch (error) {
      if (error.status !== 404 || stopped) return; // временный сбой, попробуем в следующий раз
      toast("Организатор удалил этот вечер.", "error");
      location.hash = "#/";
    }
  }, REFRESH_MS);

  return () => {
    stopped = true;
    clearInterval(timer);
  };
}
