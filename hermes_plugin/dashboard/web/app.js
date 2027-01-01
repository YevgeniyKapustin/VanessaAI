(function () {
  "use strict";
  // The mini app: what the bot is doing and what it remembers. Everything it
  // shows is text the bot wrote, never markup.
  const tg = (window.Telegram && window.Telegram.WebApp) || {};
  const API = "/api/plugins/vanessa/app";
  const EVERY = 20000;

  const WORDS = {
    en: {
      tabs: { now: "Now", memory: "Memory" }, today: "Today", yesterday: "Yesterday",
      loading: "Opening…",
      outside: "Open it from Telegram: the 🧠 button in the private chat with the bot.",
      closed: "Only the bot's owner can read this. If that is you, close the page and open it again.",
      failed: "No connection to the server. What you see may be old.",
      chat: "Answers in the chat", own: "On its own", sleep: "Asleep, going over the day",
      job: "Busy with a job", idle: "Online", lastSaid: "last message", none: "nothing said yet",
      doing: "Right now", said: "Last message", life: "Its day", heard: "Read in 24 hours", spoke: "Written in 24 hours",
      lastSleep: "Last sleep", ownToday: "Its own thoughts today", followed: "followed", noToday: "None yet.", ahead: "Ahead", noAhead: "Nothing ahead.", thoughts: "Latest thoughts",
      mind: "About itself and the world", user: "About you", noMemory: "Nothing remembered yet.", ago: "ago", now: "just now",
      min: "min", h: "h", d: "d",
    },
    ru: {
      tabs: { now: "Сейчас", memory: "Память" }, today: "Сегодня", yesterday: "Вчера",
      loading: "Открываю…",
      outside: "Открой из Telegram: кнопка 🧠 в личке с ботом.",
      closed: "Это может читать только владелец бота. Если это ты, закрой страницу и открой снова.",
      failed: "Нет связи с сервером. На экране могут быть старые данные.",
      chat: "Отвечает в чате", own: "Занята своим", sleep: "Спит и перебирает день",
      job: "Выполняет задание", idle: "На связи", lastSaid: "последнее сообщение", none: "сообщений ещё не было",
      doing: "Прямо сейчас", said: "Последнее сообщение", life: "День", heard: "Прочитано за сутки", spoke: "Написано за сутки",
      lastSleep: "Последний сон", ownToday: "Свои мысли за сегодня", followed: "сделано", noToday: "Пока не было.", ahead: "Впереди", noAhead: "Впереди ничего.", thoughts: "Последние мысли",
      mind: "О себе и мире", user: "О тебе", noMemory: "Пока ничего не запомнено.", ago: "назад", now: "только что",
      min: "мин", h: "ч", d: "дн",
    },
  };
  const STEPS = {
    en: { terminal: "in the terminal", execute_code: "running code", read_file: "reading a file", write_file: "writing a file", patch: "editing a file", search_files: "searching files", web_search: "searching the web", web_extract: "reading a page", vision_analyze: "looking at a picture", image_generate: "drawing", delegate_task: "a helper works", vanessa_say: "writing to a chat" },
    ru: { terminal: "работает в терминале", execute_code: "запускает код", read_file: "читает файл", write_file: "пишет файл", patch: "правит файл", search_files: "ищет в файлах", web_search: "ищет в сети", web_extract: "читает страницу", vision_analyze: "смотрит картинку", image_generate: "рисует", delegate_task: "работает помощник", vanessa_say: "пишет в чат" },
  };
  const user = (tg.initDataUnsafe && tg.initDataUnsafe.user) || {};
  const lang = String(user.language_code || navigator.language || "en").startsWith("ru") ? "ru" : "en";
  const T = WORDS[lang];
  document.documentElement.lang = lang;

  const state = { tab: "now", data: null, open: new Set(), problem: "" };
  const $ = function (id) { return document.getElementById(id); };

  // ---------------------------------------------------------------- building blocks
  function el(tag, props) {
    const node = document.createElement(tag);
    Object.entries(props || {}).forEach(function (pair) {
      if (pair[0] === "onclick") node.onclick = pair[1];
      else if (pair[0] === "text") node.textContent = pair[1];
      else node.setAttribute(pair[0], pair[1]);
    });
    Array.from(arguments).slice(2).flat().forEach(function (child) { if (child) node.append(child); });
    return node;
  }
  function inline(text) {
    const box = document.createDocumentFragment();
    text.split(/(\*\*[^*]+\*\*|`[^`]+`|\[\[[^\]]+\]\])/).forEach(function (part) {
      if (/^\*\*.+\*\*$/.test(part)) box.append(el("b", { text: part.slice(2, -2) }));
      else if (/^`.+`$/.test(part)) box.append(el("code", { text: part.slice(1, -1) }));
      else if (/^\[\[.+\]\]$/.test(part)) box.append(part.slice(2, -2).split("|").pop());
      else box.append(part);
    });
    return box;
  }
  // Paragraphs and lists of one piece of the notebook.
  function prose(lines) {
    const box = el("div", { class: "text" });
    lines.forEach(function (line) {
      const item = line.match(/^\s*[-*]\s+(.*)/), head = line.match(/^#{1,6}\s+(.*)/);
      if (!line.trim()) return;
      if (head) box.append(el("h3", {}, inline(head[1])));
      else if (item) {
        if (!box.lastChild || box.lastChild.tagName !== "UL") box.append(el("ul"));
        box.lastChild.append(el("li", {}, inline(item[1])));
      } else box.append(el("p", {}, inline(line)));
    });
    return box;
  }

  // ---------------------------------------------------------------- time
  const pad = function (n) { return String(n).padStart(2, "0"); };
  const key = function (date) { return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate()); };
  function dayName(day) {
    const now = new Date(), before = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1);
    if (day === key(now)) return T.today;
    if (day === key(before)) return T.yesterday;
    return new Date(day + "T12:00").toLocaleDateString(lang, { day: "numeric", month: "short" });
  }
  function ago(sec) {
    const s = Math.max(0, Date.now() / 1000 - sec);
    if (s < 60) return T.now;
    if (s < 3600) return Math.floor(s / 60) + " " + T.min + " " + T.ago;
    if (s < 86400) return Math.floor(s / 3600) + " " + T.h + " " + T.ago;
    return Math.floor(s / 86400) + " " + T.d + " " + T.ago;
  }
  const clock = function (sec) { return new Date(sec * 1000).toLocaleString(lang, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); };

  // ---------------------------------------------------------------- what the bot is doing
  function kind(work, jobs) {
    if (work.source === "telegram") return T.chat;
    const its = function (name) { return jobs.some(function (job) { return String(job).startsWith(name); }); };
    if (work.source === "cron" && its("vanessa-sleep")) return T.sleep;
    if (work.source === "cron" && its("vanessa-own")) return T.own;
    return T.job;
  }
  function busyLine(work, jobs) {
    const step = work.tool ? STEPS[lang][work.tool] : "";
    const minutes = Math.floor((Date.now() / 1000 - work.since) / 60);
    return [kind(work, jobs), step, minutes > 0 ? minutes + " " + T.min : ""].filter(Boolean).join(" · ");
  }
  function drawStatus() {
    const d = state.data, node = $("status");
    $("name").textContent = d ? d.name : "";
    node.className = d && d.busy.length ? "busy" : "";
    node.hidden = !d;
    if (!d) return;
    node.textContent = d.busy.length ? busyLine(d.busy[0], d.jobs)
      : T.idle + " · " + (d.last ? T.lastSaid + " " + ago(d.last.at) : T.none);
  }

  // ---------------------------------------------------------------- pages
  function row(name, value) { return el("div", { class: "row" }, el("span", { text: name }), el("span", { text: value })); }
  function sleepDay(mark) { const s = String(mark || ""); return s.length === 8 ? dayName(s.slice(0, 4) + "-" + s.slice(4, 6) + "-" + s.slice(6)) : ""; }
  function thought(item) {
    const open = state.open.has(item.id);
    return el("button", { class: "thought", "aria-expanded": String(open), onclick: function () { open ? state.open.delete(item.id) : state.open.add(item.id); draw(); } },
      el("time", { class: "meta", text: ago(item.at) }), el("p", { text: item.thought }));
  }
  function now(d) {
    const out = [];
    if (d.busy.length > 1) out.push(el("h2", { text: T.doing }), el("div", { class: "rows" }, d.busy.map(function (work) { return el("p", { text: busyLine(work, d.jobs) }); })));
    if (d.last) out.push(el("h2", { text: T.said }), el("p", { class: "said", text: d.last.text }), el("p", { class: "meta", text: [d.last.chat, ago(d.last.at)].filter(Boolean).join(" · ") }));
    out.push(el("h2", { text: T.life }), el("div", { class: "rows" },
      row(T.heard, String(d.day.heard || 0)), row(T.spoke, String(d.day.said || 0)),
      sleepDay(d.marks.sleep_night) && row(T.lastSleep, sleepDay(d.marks.sleep_night))));
    const followed = d.today.filter(function (t) { return t.pull; }).length;
    const own = d.today.map(function (t) { return row(clock(t.at), t.pull ? t.what + " → " + t.pull : t.what); });
    out.push(el("h2", { text: T.ownToday + ": " + d.today.length + ", " + T.followed + " " + followed }), own.length ? el("div", { class: "rows" }, own) : el("p", { class: "meta", text: T.noToday }));
    const ahead = d.posts.map(function (p) { return row(p.next_run ? clock(p.next_run) : "", p.text || p.wish); });
    out.push(el("h2", { text: T.ahead }), ahead.length ? el("div", { class: "rows" }, ahead) : el("p", { class: "meta", text: T.noAhead }));
    if (d.thoughts.length) out.push(el("h2", { text: T.thoughts }), el("div", { class: "rows" }, d.thoughts.map(thought)));
    return out;
  }
  function memory(d) {
    const part = function (title, text) {
      const items = String(text || "").split(/\n?§\n?/).filter(function (item) { return item.trim(); });
      return items.length ? [el("h2", { text: title }), el("div", { class: "rows" }, items.map(function (item) { return prose(item.split("\n")); }))] : [];
    };
    const out = part(T.mind, d.memory.mind).concat(part(T.user, d.memory.user));
    return out.length ? out : [el("p", { class: "empty", text: T.noMemory })];
  }
  const PAGES = { now: now, memory: memory };

  // ---------------------------------------------------------------- drawing and loading
  function draw() {
    drawStatus();
    $("tabs").hidden = !state.data;
    $("tabs").replaceChildren.apply($("tabs"), Object.keys(PAGES).map(function (name) {
      return el("button", { role: "tab", "aria-selected": String(name === state.tab), text: T.tabs[name], onclick: function () { state.tab = name; draw(); window.scrollTo(0, 0); } });
    }));
    const body = state.data ? PAGES[state.tab](state.data) : [el("p", { class: "empty", text: state.problem || T.loading })];
    if (state.data && state.problem) body.unshift(el("p", { class: "stale", text: state.problem }));
    $("view").replaceChildren.apply($("view"), body);
  }
  let asked = 0;
  function load() {
    const mine = ++asked;
    fetch(API, { headers: { Authorization: "Bearer " + tg.initData } })
      .then(function (answer) {
        if (answer.status === 401 || answer.status === 403) return Promise.reject(new Error("closed"));
        return answer.ok ? answer.json() : Promise.reject(new Error("failed"));
      })
      .then(function (data) { return { data: data, problem: "" }; }, function (error) {
        return error.message === "closed" ? { data: null, problem: T.closed } : { data: state.data, problem: T.failed };
      })
      .then(function (next) {
        if (mine !== asked) return; // a newer answer is on its way
        const same = JSON.stringify([next.data, next.problem]) === JSON.stringify([state.data, state.problem]);
        Object.assign(state, next);
        if (same) drawStatus(); else draw();
      });
  }

  if (tg.ready) tg.ready();
  if (tg.expand) tg.expand();
  draw();
  if (!tg.initData) { state.problem = T.outside; draw(); return; }
  load();
  setInterval(function () { if (!document.hidden) load(); }, EVERY);
  document.addEventListener("visibilitychange", function () { if (!document.hidden) load(); });
})();
