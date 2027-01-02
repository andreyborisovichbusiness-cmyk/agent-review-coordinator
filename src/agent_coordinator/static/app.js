"use strict";
const $ = id => document.getElementById(id);
const labels = {
  en: {
    lab: "Replay Lab ↗", plan: "Save workflow", editor: "Editor", merge: "Have an editor summarize the reviews", source:"Draft",
    title: "Document review", subtitle: "Check a draft with a team of local reviewers.",
    local: "Local rules · no API", explain: "Try a handoff", doc: "Source document",
    compare: "Call savings", activity: "Agent activity", importRun: "Open report",
    importedRun: "Recorded run", readOnly: "Local replay only. Opening a report never starts agents.",
    badFile: "Choose a 0.2 or 0.3 review JSON with a timeline (up to 8 MB).", planFile: "This file describes a workflow, not a replayable report. Run review, then Save JSON to get a report you can open here.",
    method: "Each round sends 12 requests to the same three local reviewers, first directly and then through the coordinator.",
    caution: "The bars count reviewer calls. Token use, API fees and real-world traffic may differ.",
    distinct: "All unique", pairs: "Two copies together", burst: "Four copies together", sequential: "Four separate waves",
    direct: "Direct", via: "Coordinated", equal: "All reports matched", rounds: "rounds", saved: "saved",
    replay: "Replay", pause: "Pause", resume: "Resume", event: "Event", previous: "Previous event", next: "Next event", idle: "Waiting",
    active: "Running", blocked: "Blocked", blockedBy: "Blocked by", failed: "Failed", refused: "Declined", timeout: "Timeout",
    elapsed: "Elapsed", us: "µs", ms: "ms", seconds: "s", after: "After", at: "at",
    upload: "Open .txt or .md", sample: "Load example", team: "Reviewers",
    run: "Run review", report: "Review report", download: "Save JSON", rev: "Draft",
    dates: "Dates", links: "Links", clarity: "Clarity", pass: "Clear", attention: "Review",
    privacy: "Runs on this computer. Saved reports may include excerpts.",
    note: "These checks use simple rules. Expand a reviewer to see its limits.",
    example: "Museum field guide\n\nThe new gallery opens on 04/05/2027 at 10:00.\nAdmission is free for children under 12.\n\nRead the [visitor guide](#) before arrival.",
    start: "Paste a draft or choose a UTF-8 text file.", pending: "Run a review for this draft.",
    empty: "Enter some text and choose at least one reviewer.", size: "Choose UTF-8 text up to 64,000 bytes.",
    loading: "Review in progress…", error: "Could not run the review. Check that the local app is running.",
    done: "Checks complete", issues: "Need review", close: "Close", again: "Run again",
    story: "Two agents ask when the museum opens. The editor updates the guide while the first reviewer is still working. This example uses simulated reviewers.",
    flow: ["Two identical questions share one call.", "The editor changes 09:00 to 10:00. A second reviewer checks the new draft.", "The old reply arrives late and both original callers get a stale-result notice."],
    calls: "calls", shared: "shared", stale: "discarded", accepted: "Accepted",
    replace: "Replace the current draft?", imported: "Text file loaded.", bytes: "bytes"
  },
  ru: {
    lab: "Модель ↗", plan: "Скачать сценарий", editor: "Редактор", merge: "Передать результаты редактору для сводки", source:"Текст",
    title: "Проверка документа", subtitle: "Выберите, что проверить в тексте. Каждый исполнитель даст отдельный отчёт.",
    local: "Локальные правила · без API", explain: "Смена версии", doc: "Исходный текст",
    compare: "Экономия вызовов", activity: "Работа агентов", importRun: "Открыть отчёт",
    importedRun: "Запись проверки", readOnly: "Локальный просмотр. При открытии отчёта агенты не запускаются.",
    badFile: "Выберите JSON отчёта 0.2 или 0.3 со шкалой событий до 8 МБ.", planFile: "Этот файл описывает сценарий, а не отчёт для воспроизведения. Нажмите «Проверить текст», затем «Скачать JSON» и откройте полученный отчёт.",
    method: "В каждом раунде три локальных исполнителя получают 12 запросов. Сначала напрямую, затем через координатор.",
    caution: "Измеряются вызовы исполнителей. Расход токенов, плата за API и результаты на ваших задачах могут отличаться.",
    distinct: "Все запросы разные", pairs: "По два одинаковых сразу", burst: "По четыре одинаковых сразу", sequential: "Четыре повтора по очереди",
    direct: "Напрямую", via: "С координатором", equal: "Все отчёты совпали", rounds: "раундов", saved: "сэкономлено",
    replay: "Воспроизвести", pause: "Пауза", resume: "Продолжить", event: "Событие", previous: "Предыдущее событие", next: "Следующее событие", idle: "Ожидает",
    active: "В работе", blocked: "Заблокирован", blockedBy: "Блокируют", failed: "Ошибка", refused: "Отказ", timeout: "Тайм-аут",
    elapsed: "Прошло", us: "мкс", ms: "мс", seconds: "с", after: "После", at: "на отметке",
    upload: "Открыть .txt или .md", sample: "Вернуть пример", team: "Что проверить",
    run: "Проверить текст", report: "Результаты", download: "Скачать JSON", rev: "Версия",
    dates: "Даты", links: "Ссылки", clarity: "Ясность", pass: "В порядке", attention: "Проверить",
    privacy: "Всё работает на этом компьютере. В скачанном отчёте могут быть фрагменты текста.",
    note: "Проверки работают по простым правилам. Раскройте результат, чтобы узнать об ограничениях.",
    example: "Путеводитель по музею\n\nНовый зал откроется 04/05/2027 в 10:00.\nДля детей до 12 лет вход бесплатный.\n\nПеред посещением изучите [памятку](#).",
    start: "Вставьте текст или откройте файл в кодировке UTF-8.", pending: "Запустите проверку этой версии.",
    empty: "Введите текст и выберите хотя бы одну проверку.", size: "Нужен текст UTF-8 размером до 64 000 байт.",
    loading: "Идёт проверка…", error: "Не удалось выполнить проверку. Убедитесь, что приложение запущено.",
    done: "Проверок выполнено", issues: "С замечаниями", close: "Закрыть", again: "Запустить ещё раз",
    story: "Два агента уточняют время открытия музея. Пока первый исполнитель ищет ответ, редактор меняет расписание. В примере исполнители имитируются.",
    flow: ["Два одинаковых вопроса переданы одному исполнителю.", "Редактор меняет 09:00 на 10:00. Второй исполнитель проверяет новую версию.", "Старый ответ опаздывает. Оба автора исходного вопроса получают уведомление об устаревшей версии."],
    calls: "Вызовы", shared: "Объединено", stale: "Отклонено", accepted: "Принято",
    replace: "Заменить текущий текст?", imported: "Файл загружен.", bytes: "байт"
  }
};
let language = new URLSearchParams(location.search).get("lang") === "ru" ? "ru" : "en";
let t = labels[language], revision = 1, generation = 0, output = null, busy = false;
const doc = $("doc");
const checks = () => [...document.querySelectorAll("fieldset input:checked")].map(el => el.value);
const isSample = () => Object.values(labels).some(l => l.example === doc.value);
function el(tag, value, cls) {
  const node = document.createElement(tag);
  node.textContent = value;
  if (cls) node.className = cls;
  return node;
}
function translate() {
  document.documentElement.lang = language;
  document.querySelectorAll("[data-t]").forEach(node => node.textContent = t[node.dataset.t]);
  $("lang").textContent = language === "en" ? "RU" : "EN";
  $("lab").href = "/lab/?lang=" + language;
  doc.placeholder = t.start;
}
function invalidate() {
  clearActivity();
  $("fileError").textContent = "";
  generation++;
  output = null;
  busy = false;
  $("save").disabled = $("plan").disabled = true;
  $("flow").replaceChildren(el("span", t.source), el("b", "→"),
    el("span", checks().map(name => t[name]).join("  /  ") || "—", "team"));
  if ($("editor").checked) $("flow").append(el("b", "→"), el("span", t.editor));
  $("flow").append(el("b", "→"), el("span", t.report));
  $("results").replaceChildren();
  $("summary").textContent = t.pending;
  const bytes = new TextEncoder().encode(doc.value).length;
  $("size").textContent = t.rev + " " + revision + " · " + bytes.toLocaleString(language) + " " + t.bytes;
  $("alert").textContent = bytes > 64000 ? t.size : !doc.value.trim() || !checks().length ? t.empty : "";
  $("run").disabled = !!$("alert").textContent;
}
function changed() {
  if (output || busy) revision++;
  invalidate();
}
function render(result) {
  showActivity($("activity"), result);
  const rows = result.checks;
  const count = rows.filter(c => c.reviewer !== "editor" && c.report?.verdict === "attention").length;
  $("summary").replaceChildren(el("span", t.done + " · " + rows.filter(c => c.reviewer !== "editor" && c.status === "accepted").length),
    el("small", t.issues + " · " + count));
  $("results").replaceChildren();
  for (const row of rows) {
    const details = el("details", "");
    const summary = el("summary", t[row.reviewer]);
    const r = row.report;
    if (!r) {
      summary.append(el("span", row.status, "tag attention"));
      details.append(summary, el("p", t.error));
    } else {
      summary.append(el("span", t[r.verdict], "tag " + r.verdict));
      details.append(summary, el("p", r.finding, "finding"), el("p", r.evidence, "evidence"),
        el("p", r.next_step), el("p", r.limitation, "note"));
      details.open = r.verdict === "attention" && row.reviewer !== "editor";
    }
    $("results").append(details);
  }
  $("save").disabled = $("plan").disabled = false;
}
async function request(path, data) {
  const response = await fetch("/api/" + path, {method: "POST",
    headers: {"Content-Type": "application/json", "X-Review": "local"},
    body: JSON.stringify(data)});
  if (!response.ok) throw new Error("review unavailable");
  return response.json();
}
async function review(scroll = false) {
  if ($("run").disabled) return;
  clearActivity();
  output = null;
  const token = ++generation;
  busy = true;
  $("run").disabled = $("save").disabled = $("plan").disabled = true;
  $("summary").textContent = t.loading;
  $("alert").textContent = "";
  $("results").replaceChildren();
  try {
    const result = await request("review", {text:doc.value, checks:checks(), language, revision, editor:$("editor").checked});
    if (token !== generation) return;
    output = result;
    render(result);
    if (scroll && matchMedia("(max-width:850px)").matches)
      document.querySelector(".output").scrollIntoView();
  } catch {
    if (token === generation) $("summary").textContent = t.error;
  } finally {
    if (token === generation) {busy = false; $("run").disabled = false;}
  }
}
async function demo() {
  $("again").disabled = true;
  $("timeline").replaceChildren();
  $("demoStatus").textContent = t.loading;
  try {
    const data = await request("demo", {});
    t.flow.forEach((text, i) => {
      const row = el("li", "");
      row.append(el("strong", "0" + (i + 1)), el("span", text));
      $("timeline").append(row);
    });
    const s = data.stats;
    $("demoStatus").replaceChildren(el("span", t.accepted + " · " + data.current),
      el("small", [t.calls + " " + s.calls, t.shared + " " + s.shared, t.stale + " " + s.superseded].join(" · ")));
  } catch { $("demoStatus").textContent = t.error; }
  finally { $("again").disabled = false; }
}
$("explain").onclick = () => { $("dialog").showModal(); demo(); };
$("again").onclick = demo;
$("close").onclick = () => $("dialog").close();
$("lang").onclick = () => {
  const sample = isSample(), rerun = !!output || busy;
  language = language === "ru" ? "en" : "ru";
  t = labels[language];
  translate();
  if (sample) doc.value = t.example;
  if (sample) changed(); else invalidate();
  if (rerun) review();
};
$("sample").onclick = () => {
  if (isSample() || !doc.value.trim() || confirm(t.replace)) {
    doc.value = t.example;
    changed();
    review();
  }
};
$("upload").onclick = () => $("file").click();
$("file").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  try {
    if (file.size > 64000) throw new Error();
    const text = new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer());
    if (text.includes("\0")) throw new Error();
    if (!isSample() && doc.value.trim() && !confirm(t.replace)) return;
    doc.value = text;
    changed();
  } catch { $("alert").textContent = t.size; }
};
function downloadJSON(data, name) {
  const a = el("a", "");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type:"application/json"}));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
$("save").onclick = () => output && downloadJSON(output, "review-v" + output.revision + ".json");
$("plan").onclick = () => output && downloadJSON(output.plan, "workflow.json");
$("editor").onchange = changed;
doc.oninput = changed;
doc.onkeydown = e => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); review(true); }
};
document.querySelectorAll("fieldset input").forEach(input => input.onchange = changed);
$("run").onclick = () => review(true);
document.addEventListener("DOMContentLoaded", () => {
  translate();
  doc.value = t.example;
  invalidate();
  review();
});
