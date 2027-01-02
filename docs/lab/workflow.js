"use strict";

// Both scenes use the same language controls and are linkable without a server.
(() => {
  const labels = {
    running: t("Checking…", "Проверка…"),
    waiting: t("Waiting", "Ожидание"),
    pass: t("Passed", "Пройдено"),
    attention: t("Needs attention", "Есть замечание"),
    timeout: t("Timed out", "Тайм-аут"),
    blocked: t("Blocked", "Запуск отменён")
  };
  const notes = {
    dates: {
      running: t("Reading the opening date.", "Читаю дату открытия."),
      attention: t("3 April or 4 March? The report is valid.", "3 апреля или 4 марта? Отчёт принят."),
      pass: t("3 April is unambiguous.", "3 апреля указано явно.")
    },
    links: {
      running: t("Checking the Markdown destination.", "Проверяю адрес в Markdown."),
      timeout: t("No report arrived before the deadline.", "Отчёт не поступил вовремя."),
      pass: t("The link has a destination.", "Адрес ссылки указан.")
    },
    clarity: {
      running: t("Looking for editorial markers.", "Ищу пометки редактора."),
      pass: t("No placeholders or long sentences.", "Нет пометок или длинных предложений.")
    },
    editor: {
      running: t("All inputs arrived. Combining three reports.", "Все три отчёта получены. Готовлю сводку."),
      blocked: t("The link report is missing. The editor made no call. Restore the link check to try again.",
        "Не хватает отчёта о ссылках. Редактор не запускался. Восстановите проверку ссылок."),
      attention: t("All three reports arrived. The editor asks you to clarify the date.",
        "Получены все три отчёта. Редактор просит уточнить дату."),
      pass: t("All three reports arrived. The editor found no issues in them.",
        "Получены все три отчёта. В них нет замечаний.")
    }
  };
  let timer = null;
  let state;
  function showStep(step) {
    const corrected = $("clearDate").checked;
    state = editorRun({corrected, timeout: !$("restoreLinks").checked}, step);
    $("dateText").textContent = corrected ? t("3 April 2027", "3 апреля 2027 года") : "03/04/2027";
    $("dateText").classList.toggle("fixed", corrected);
    $("flowCalls").textContent = t("Reviewer calls · ", "Вызовов · ") + state.calls;
    for (const id of ["dates", "links", "clarity", "editor"]) {
      const node = $(id);
      const status = state[id];
      node.dataset.status = status;
      node.querySelector("strong").textContent = labels[status];
      node.querySelector("p").textContent = status === "waiting"
        ? t(`Reports received · ${state.step} of 3`, `Получено отчётов · ${state.step} из 3`)
        : notes[id][status];
      if (id !== "editor") $(id + "Wire").dataset.status = status;
    }
    $("prevStep").disabled = !state.step;
    $("nextStep").disabled = state.step === state.end;
    $("stepCount").textContent = (state.step + 1) + " / " + (state.end + 1);
    $("flowPlay").textContent = timer !== null ? t("Ⅱ Pause", "Ⅱ Пауза") :
      state.step === state.end ? t("↻ Replay", "↻ Повторить") : t("▶ Play", "▶ Старт");
  }
  function finishTimer() {
    clearInterval(timer);
    timer = null;
  }
  function go(step) {
    finishTimer();
    showStep(step);
  }
  function play(start) {
    finishTimer();
    timer = setInterval(() => {
      if (state.step + 1 >= state.end) finishTimer();
      showStep(state.step + 1);
    }, 1150);
    showStep(start);
  }
  $("flowPlay").onclick = () => {
    if (timer !== null) go(state.step);
    else play(state.step === state.end ? 0 : state.step);
  };
  $("prevStep").onclick = () => go(state.step - 1);
  $("nextStep").onclick = () => go(state.step + 1);
  $("flowReset").onclick = () => {
    $("restoreLinks").checked = $("clearDate").checked = false;
    go(Infinity);
  };
  $("restoreLinks").onchange = $("clearDate").onchange = () => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) go(Infinity);
    else play(0);
  };
  function scene(workflow) {
    if (workflow) { stop(); controls(); }
    else if (timer !== null) go(state.step);
    $("flow").hidden = !workflow;
    $("race").hidden = workflow;
    $("raceMode").setAttribute("aria-pressed", String(!workflow));
    $("flowMode").setAttribute("aria-pressed", String(workflow));
    const site = location.hostname === "127.0.0.1"
      ? "https://andreyborisovichbusiness-cmyk.github.io/agent-review-coordinator/" : "../";
    $("labResults").href = site + "results/" + (ru ? "?lang=ru" : "");
    $("language").href = (ru ? "?lang=en" : "?lang=ru") + (workflow ? "&scene=workflow" : "");
  }
  function choose(workflow) {
    const url = new URL(location.href);
    if (workflow) url.searchParams.set("scene", "workflow");
    else url.searchParams.delete("scene");
    if (url.href !== location.href) history.pushState(null, "", url);
    scene(workflow);
  }
  $("flowMode").onclick = () => choose(true);
  $("raceMode").onclick = () => choose(false);
  const fromUrl = () => scene(new URLSearchParams(location.search).get("scene") === "workflow");
  window.addEventListener("popstate", fromUrl);
  go(Infinity);
  fromUrl();
})();
