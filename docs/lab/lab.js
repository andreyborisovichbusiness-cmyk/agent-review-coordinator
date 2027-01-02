"use strict";

const $ = id => document.getElementById(id);
const ru = new URLSearchParams(location.search).get("lang") === "ru";
const t = (en, russian) => ru ? russian : en;
if (ru) {
  document.documentElement.lang = "ru";
  document.title = "Интерактивная модель · Agent Coordinator";
  document.querySelectorAll("[data-ru]").forEach(node => node.textContent = node.dataset.ru);
  $("language").textContent = "EN";
  $("language").setAttribute("aria-label", "English");
  $("language").hreflang = $("language").lang = "en";
  $("language").href = "?lang=en";
  $("home").href = $("back").href = "../?lang=ru";
}
$("scrub").setAttribute("aria-label", t("Review timeline", "Шкала проверки"));
const seconds = ms => (ms / 1000).toFixed(1).replace(".", ru ? "," : ".") + t(" s", " с");
const readSettings = () => ({
  readers: Number(document.querySelector("input[name=readers]:checked").value),
  newHour: $("hour").value,
  delay: Number($("delay").value),
  editAt: $("auto").checked ? 2000 : null
});
let options = readSettings();
let frame = museumRun(options);
let animation = null;
let origin = 0;
let lastEvent = "";

function answer(field, label, value) {
  $(field).textContent = value ?? "—";
  const state = !value ? "wait" : value === frame.current ? "ok" : "old";
  $(label).dataset.state = state;
  $(label).textContent = {
    wait: t("Waiting", "Ожидание"),
    ok: t("Current", "Актуально"),
    old: t("Outdated", "Устарело")
  }[state];
}

function updateHistory() {
  const count = options.readers;
  const messages = {
    start: t(`Requests for 09:00: ${count}. The coordinator starts one review.`,
      `Запросов на проверку 09:00 — ${count}. Координатор запускает одну проверку.`),
    edit: t(`The editor changes the hours to ${options.newHour}. Reviewer B starts.`,
      `Редактор меняет время на ${options.newHour}. Исполнитель B начинает работу.`),
    newReply: t(`B returns ${options.newHour} for the current draft.`,
      `B подтверждает ${options.newHour} по новой версии.`),
    oldReply: frame.stale ? t("A returns 09:00. The coordinator discards the obsolete reply.",
      "A возвращает 09:00. Координатор отклоняет ответ по старой версии.") :
      t("A confirms 09:00. The draft has not changed.", "A подтверждает 09:00. Версия не менялась.")
  };
  $("events").replaceChildren(...frame.history.map(event => {
    const row = document.createElement("li");
    const timestamp = document.createElement("time");
    timestamp.textContent = seconds(event.time);
    row.append(timestamp, messages[event.type]);
    return row;
  }));
  $("time").textContent = frame.current;
  $("revision").textContent = frame.changed ? t("Draft 2", "Версия 2") : t("Draft 1", "Версия 1");
  $("nextTime").textContent = options.newHour;
  $("oldStatus").dataset.stale = String(frame.stale);
  const running = t("Reviewing", "Проверка");
  const done = t("Accepted", "Принято");
  $("oldStatus").textContent = frame.stale ? t("Discarded", "Отклонено") :
    frame.now >= frame.firstEnd ? done : running;
  $("newStatus").textContent = !frame.changed ? t("Idle", "Ожидание") :
    frame.now >= frame.nextEnd ? done : running;
  answer("direct", "directState", frame.direct);
  answer("guarded", "guardedState", frame.protectedAnswer);
  const saved = frame.directCalls - frame.sharedCalls;
  $("directCalls").textContent = t(`Reviewer calls: ${frame.directCalls} · No sharing`,
    `Вызовов: ${frame.directCalls} · Без объединения`);
  $("sharedCalls").textContent = t(`Reviewer calls: ${frame.sharedCalls} · Saved: ${saved}`,
    `Вызовов: ${frame.sharedCalls} · Сэкономлено: ${saved}`);
}

function controls() {
  const playing = animation !== null;
  const finished = frame.now === frame.end;
  $("icon").textContent = playing ? "Ⅱ" : "▶";
  $("playLabel").textContent = playing ? t("Pause", "Пауза") : finished ?
    t("Replay", "Повторить") : frame.now ? t("Resume", "Продолжить") : t("Play", "Старт");
  $("edit").disabled = frame.changed || frame.now >= frame.firstEnd;
  $("tip").textContent = $("edit").disabled ?
    t("Rewind or replay to edit while A is reviewing. A takes 6.5 seconds.",
      "Перемотайте назад и внесите правку, пока A работает. Проверка A длится 6,5 секунды.") :
    t("Edit now to send the new draft to B. The first review keeps running.",
      "Внесите правку, чтобы передать новую версию исполнителю B. A продолжит работу.");
}

function show(at) {
  frame = museumRun(options, at);
  $("oldBar").style.transform = "scaleX(" + Math.min(frame.now / frame.firstEnd, 1) + ")";
  const progress = frame.changed ? (frame.now - options.editAt) / (options.delay * 1000) : 0;
  $("newBar").style.transform = "scaleX(" + Math.min(progress, 1) + ")";
  $("scrub").max = frame.end;
  $("scrub").value = frame.now;
  $("scrub").setAttribute("aria-valuetext", seconds(frame.now));
  $("elapsed").textContent = seconds(frame.now);
  const event = frame.history.at(-1).type;
  if (event !== lastEvent) {
    lastEvent = event;
    updateHistory();
    controls();
  }
}
function stop() {
  if (animation !== null) cancelAnimationFrame(animation);
  animation = null;
}
function tick() {
  show(Math.round(performance.now() - origin));
  if (frame.now < frame.end) animation = requestAnimationFrame(tick);
  else { stop(); controls(); }
}
$("play").onclick = () => {
  if (animation !== null) stop();
  else {
    if (frame.now === frame.end) show(0);
    origin = performance.now() - frame.now;
    animation = requestAnimationFrame(tick);
  }
  controls();
};
function seek(at) {
  stop();
  show(at);
  controls();
}
$("scrub").oninput = e => seek(Number(e.target.value));
$("scrub").onkeydown = event => {
  if (!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(event.key)) return;
  event.preventDefault();
  seek(frame.now + (["ArrowRight","ArrowUp"].includes(event.key) ? 250 : -250));
};
$("edit").onclick = () => {
  options.editAt = frame.now;
  $("auto").checked = false;
  lastEvent = "";
  show(options.editAt);
};
function configure() {
  options = readSettings();
  $("delayValue").textContent = seconds(options.delay * 1000);
  lastEvent = "";
  seek(Infinity);
}
document.querySelectorAll(".settings input, .settings select").forEach(control => {
  control.oninput = configure;
});
$("reset").onclick = () => {
  document.querySelector('input[name=readers][value="2"]').checked = true;
  $("hour").selectedIndex = 0;
  $("delay").value = 2;
  $("auto").checked = true;
  configure();
};
$("export").onclick = () => {
  const snapshot = {
    scenario: "museum-simulation", timeUnit: "ms", readers: options.readers,
    editAt: options.editAt, newHour: options.newHour, delayMs: options.delay * 1000,
    elapsed: frame.now, events: frame.history, current: frame.current,
    direct: {calls: frame.directCalls, answer: frame.direct},
    coordinated: {calls: frame.sharedCalls, answer: frame.protectedAnswer, discarded: frame.stale}
  };
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(snapshot, null, 2)], {type:"application/json"}));
  link.download = "museum-simulation.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
configure();
