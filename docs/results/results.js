"use strict";

if (new URLSearchParams(location.search).get("lang") === "ru") {
  document.documentElement.lang = "ru";
  document.title = "Результаты · Agent Coordinator 0.3.1";
  for (const node of document.querySelectorAll("[data-ru]")) node.textContent = node.dataset.ru;
  const toggle = document.getElementById("language");
  toggle.textContent = "EN";
  toggle.lang = toggle.hreflang = "en";
  toggle.setAttribute("aria-label", "English");
  toggle.href = "?lang=en";
  for (const id of ["home", "playFlow", "playRace"]) {
    const link = document.getElementById(id);
    const url = new URL(link.href);
    url.searchParams.set("lang", "ru");
    link.href = url.href;
  }
}
