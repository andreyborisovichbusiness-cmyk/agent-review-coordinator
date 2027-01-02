"use strict";

const byId = id => document.getElementById(id);
const ru = new URLSearchParams(location.search).get("lang") === "ru";
const lang = byId("language");
const t = (en, russian) => ru ? russian : en;
if (ru) {
  document.documentElement.lang = "ru";
  byId("tryLab").href = "lab/?scene=workflow&lang=ru";
  byId("resultsPage").href = byId("resultsData").href = "results/?lang=ru";
  document.title = "Agent Coordinator · Параллельная проверка документов на Python";
  for (const el of document.querySelectorAll("[data-ru]")) el.textContent = el.dataset.ru;
  lang.lang = lang.hreflang = "en";
  lang.textContent = "EN";
  lang.setAttribute("aria-label", "Switch to English");
}

const video = byId("video");
if (ru && video.textTracks.length > 1) video.textTracks[1].mode = "showing";
function syncAnchor() {
  lang.href = (ru ? "./" : "?lang=ru") + location.hash;
  if (location.hash === "#transcript") byId("transcript").open = true;
}
window.addEventListener("hashchange", syncAnchor);
syncAnchor();
byId("watch").addEventListener("click", event => {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  video.play().catch(() => video.focus());
});

const copy = byId("copy");
copy.title = t("Copy install command", "Скопировать команду установки");
copy.setAttribute("aria-label", copy.title);
let notice;
copy.addEventListener("click", async () => {
  const cmd = byId("pip");
  try {
    await navigator.clipboard.writeText(cmd.textContent);
    byId("copied").textContent = t("Copied", "Скопировано");
  } catch {
    const selection = getSelection();
    const range = document.createRange();
    range.selectNodeContents(cmd);
    selection.removeAllRanges();
    selection.addRange(range);
    byId("copied").textContent = t("Select Copy", "Нажмите «Копировать»");
  }
  clearTimeout(notice);
  notice = setTimeout(() => { byId("copied").textContent = ""; }, 2200);
});

// Replay the event order from agent-coordinator demo at a readable pace.
const statuses = [
  t("A and B ask the same question. One reviewer starts.", "Запросы A и B совпадают. Запускается одна проверка."),
  t("The editor changes the hours. C requests a new review.", "Время изменилось. Запрос C запускает проверку новой версии."),
  t("The new reply arrives first. The guide now says 10:00.", "Новый ответ приходит первым. Музей открывается в 10:00."),
  byId("status").textContent
];
const paths = ["a","b","c","d","e"].map(byId);
const particles = document.querySelectorAll(".particles circle");
const intervals = [[0, 900], [0, 900], [1350, 2160], [3850, 4980], [2220, 3150]];
let animation;
function paint(ms) {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  for (const [name, at] of [["early",880], ["late",2150], ["accepted",3150], ["old",4980]]) {
    byId(name).style.opacity = ms >= at ? 1 : 0.13;
  }
  const msg = statuses[ms < 1350 ? 0 : ms < 3150 ? 1 : ms < 4980 ? 2 : 3];
  if (byId("status").textContent !== msg) byId("status").textContent = msg;
  particles.forEach((dot, i) => {
    const [start, end] = intervals[i];
    const visible = !reduce && ms >= start && ms < end;
    dot.style.opacity = visible ? 1 : 0;
    if (visible) {
      const point = paths[i].getPointAtLength(paths[i].getTotalLength() * (ms - start) / (end - start));
      dot.setAttribute("cx", point.x);
      dot.setAttribute("cy", point.y);
    }
  });
}
byId("replay").addEventListener("click", () => {
  cancelAnimationFrame(animation);
  const start = performance.now();
  document.querySelector(".particles").style.opacity = 1;
  function tick(now) {
    paint(Math.max(0, now - start));
    if (now - start < 5000) animation = requestAnimationFrame(tick);
  }
  tick(start);
});

// Recorded with agent-coordinator benchmark --rounds 100 --json.
const workloads = {distinct:1200, pairs:600, burst:300, sequential:1200};
const cases = document.querySelectorAll("[data-case]");
for (const choice of cases) choice.addEventListener("click", () => {
  for (const button of cases) button.setAttribute("aria-pressed", String(button === choice));
  const calls = workloads[choice.dataset.case];
  byId("calls").textContent = calls;
  document.querySelector(".green div").style.width = (100 * calls / workloads.distinct) + "%";
  byId("saved").textContent = (100 - 100 * calls / workloads.distinct) + "%";
});
