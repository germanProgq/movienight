// Фильмы: поиск, карточки и таблица результатов.

import { api } from "./api.js";
import { el, field, loader, plural, poster, run } from "./ui.js";

const withYear = (movie) => (movie.year ? `${movie.title}, ${movie.year}` : movie.title);

// Поиск фильма. onAdd вызывается, когда участник предлагает найденный фильм
export function searchPanel(onAdd) {
  const found = el("div", { class: "found", "aria-live": "polite" });
  const button = el("button", { class: "button button-dark" }, "Найти");
  const form = el(
    "form",
    {
      class: "film-search",
      role: "search",
      onsubmit: (event) => {
        event.preventDefault();
        const title = new FormData(form).get("q").trim();
        found.replaceChildren(loader("Ищем фильм"));
        run(button, async () => {
          try {
            const movies = await api.get(`/movies/search?${new URLSearchParams({ q: title })}`);
            found.replaceChildren(...(movies.length ? movies.map(foundMovie) : [nothingFound(title)]));
          } catch (error) {
            found.replaceChildren();
            throw error;
          }
        });
      },
    },
    field("Предложить фильм", { name: "q", type: "search", required: true, minlength: 2, maxlength: 100, placeholder: "Прибытие или Arrival" }),
    button,
  );

  function foundMovie(movie) {
    return el(
      "article",
      { class: "found-film" },
      poster(movie),
      el("p", {}, el("strong", {}, movie.title), movie.year && el("span", {}, String(movie.year))),
      el(
        "button",
        { class: "link", "aria-label": `Предложить ${withYear(movie)}`, onclick: (event) => onAdd(movie, event.currentTarget) },
        "Предложить",
      ),
    );
  }

  return el("div", { class: "search-panel" }, form, found);
}

function nothingFound(title) {
  return el("p", { class: "note" }, `По запросу «${title}» фильмов нет. Проверьте написание или введите оригинальное название.`);
}

// Сетка фильмов. describe(film) решает, что показать на карточке
export function filmGrid(films, describe) {
  return el(
    "ul",
    { class: "films" },
    films.map((film) => {
      const { note, button, isChosen, isNew, onChoose } = describe(film);
      const parts = [
        el("span", { class: "poster-frame" }, poster(film.movie), isChosen && el("span", { class: `stamp${isNew ? " is-new" : ""}` }, "Мой голос")),
        el("strong", {}, film.movie.title),
        film.movie.year && el("span", {}, String(film.movie.year)),
      ];
      const card = onChoose
        ? el("button", { class: "film-choice", "aria-pressed": String(isChosen), "data-key": `film-${film.id}`, onclick: onChoose }, parts)
        : parts;
      return el("li", { class: "film" }, card, note && el("small", {}, note), button);
    }),
  );
}

// Результаты. onPick передаётся организатору, когда нужно решить ничью
export function results({ outcome, winner_id, total_votes, films }, onPick) {
  const winner = films.find((film) => film.nomination.id === winner_id);
  return [
    outcome === "winner" ? winnerBlock(winner.nomination.movie) : tieBlock(onPick),
    el("h2", {}, plural(total_votes, "голос", "голоса", "голосов")),
    el("ol", { class: "tally" }, films.map((film, index) => tallyRow(film, index, film.is_leader && onPick))),
  ];
}

function winnerBlock(movie) {
  return el(
    "div",
    { class: "winner" },
    el("span", { class: "poster-frame" }, poster(movie), el("span", { class: "stamp is-new" }, "Выбрано")),
    el("div", {}, el("p", {}, "Смотрим"), el("h2", {}, movie.title), movie.year && el("p", {}, String(movie.year))),
  );
}

function tieBlock(onPick) {
  return el(
    "div",
    { class: "tie" },
    el("h2", {}, "Ничья"),
    el("p", {}, onPick ? "Выберите один из фильмов, набравших больше всего голосов." : "Организатор выберет один из фильмов-лидеров."),
  );
}

function tallyRow({ nomination, votes, percent, is_leader }, index, onPick) {
  // Один отрезок полосы равен одному голосу
  const bar = Array.from({ length: votes }, (_, number) => el("i", { style: `--step: ${number}` }));
  return el(
    "li",
    { class: is_leader ? "is-leader" : null, style: `--row: ${index}` },
    poster(nomination.movie),
    el(
      "div",
      {},
      el("strong", {}, withYear(nomination.movie)),
      el("span", { class: "bar", "aria-hidden": "true" }, bar),
      el("small", {}, `${percent}%`),
      onPick && el("button", { class: "button", onclick: (event) => onPick(nomination, event.currentTarget) }, "Выбрать этот фильм"),
    ),
    el("b", {}, String(votes)),
  );
}
