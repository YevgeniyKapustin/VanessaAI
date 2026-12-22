(function () {
  "use strict";
  // The mini app: the diary first, then what the bot is doing and what it
  // remembers. Everything it shows is text the bot wrote, never markup.
  const tg = (window.Telegram && window.Telegram.WebApp) || {};
  const API = "/api/plugins/vanessa/app";
  const EVERY = 20000;

  const WORDS = {
    en: {
      tabs: { diary: "Diary", now: "Now", memory: "Memory" }, today: "Today", yesterday: "Yesterday",
      noDiary: "No pages in the diary yet.", loading: "Opening the diary…",
      outside: "Open it from Telegram: the 📖 button in the private chat with the bot.",
      closed: "Only the bot's owner and those they let in can read this. If you are one of them, close the page and open it again.",
      failed: "No connection to the server. What you see may be old.",
      chat: "Answers in the chat", free_time: "Free time", sleep: "Asleep, going over the day",
      job: "Busy with a job", idle: "Online", lastSaid: "last message", none: "nothing said yet",
      doing: "Right now", said: "Last message", life: "Its day", heard: "Read in 24 hours", spoke: "Written in 24 hours",
      lastFree: "Last free time", lastSleep: "Last sleep", plans: "Plans", noPlans: "No plans.", thoughts: "Latest thoughts",
      mind: "About itself and the world", user: "About you", boss: "About its owner", noMemory: "Nothing remembered yet.", ago: "ago", now: "just now",
      min: "min", h: "h", d: "d",
    },
    ru: {
      tabs: { diary: "Дневник", now: "Сейчас", memory: "Память" }, today: "Сегодня", yesterday: "Вчера",
      noDiary: "В дневнике пока нет записей.", loading: "Открываю дневник…",
      outside: "Открой из Telegram: кнопка 📖 в личке с ботом.",
      closed: "Это могут читать только владелец бота и те, кому он разрешил. Если ты из них, закрой страницу и открой снова.",
      failed: "Нет связи с сервером. На экране могут быть старые данные.",
      chat: "Отвечает в чате", free_time: "Свободное время", sleep: "Спит и перебирает день",
      job: "Выполняет задание", idle: "На связи", lastSaid: "последнее сообщение", none: "сообщений ещё не было",
      doing: "Прямо сейчас", said: "Последнее сообщение", life: "День", heard: "Прочитано за сутки", spoke: "Написано за сутки",
      lastFree: "Было свободное время", lastSleep: "Последний сон", plans: "Планы", noPlans: "Планов нет.", thoughts: "Последние мысли",
      mind: "О себе и мире", user: "О тебе", boss: "О владельце", noMemory: "Пока ничего не запомнено.", ago: "назад", now: "только что",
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

  const state = { tab: "diary", day: "", data: null, open: new Set(), problem: "" };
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
    if (work.source === "cron" && its("vanessa-free-time")) return T.free_time;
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
  function diary(d) {
    const book = d.diary;
    if (!book.days.length) return [el("p", { class: "empty", text: T.noDiary })];
    const days = el("div", { class: "days" }, book.days.map(function (day) {
      return el("button", { "aria-pressed": String(day === book.day), text: dayName(day), onclick: function () { state.day = day; load(); } });
    }));
    const entries = [];
    book.text.split("\n").forEach(function (line) {
      const stamped = line.match(/^\s*[-*]\s+(\d{1,2}:\d{2})\s+(.*)/);
      if (stamped) entries.push({ at: stamped[1], lines: [stamped[2]] });
      else if (/^#\s+\d{4}-\d\d-\d\d\s*$/.test(line) || (!line.trim() && !entries.length)) return;
      else if (entries.length) entries[entries.length - 1].lines.push(line);
      else entries.push({ at: "", lines: [line] });
    });
    return [days].concat(entries.map(function (entry) {
      return el("article", { class: entry.at ? "entry" : "" }, entry.at && el("time", { text: entry.at }), prose(entry.lines));
    }));
  }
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
      d.marks.free_time_started && row(T.lastFree, ago(d.marks.free_time_started)),
      sleepDay(d.marks.sleep_night) && row(T.lastSleep, sleepDay(d.marks.sleep_night))));
    const ahead = d.plans.map(function (p) { return row(clock(p.at), p.about); })
      .concat(d.posts.map(function (p) { return row(p.next_run ? clock(p.next_run) : "", p.text || p.wish); }));
    out.push(el("h2", { text: T.plans }), ahead.length ? el("div", { class: "rows" }, ahead) : el("p", { class: "meta", text: T.noPlans }));
    if (d.thoughts.length) out.push(el("h2", { text: T.thoughts }), el("div", { class: "rows" }, d.thoughts.map(thought)));
    return out;
  }
  function memory(d) {
    const part = function (title, text) {
      const items = String(text || "").split(/\n?§\n?/).filter(function (item) { return item.trim(); });
      return items.length ? [el("h2", { text: title }), el("div", { class: "rows" }, items.map(function (item) { return prose(item.split("\n")); }))] : [];
    };
    const out = part(T.mind, d.memory.mind).concat(part(d.owner ? T.user : T.boss, d.memory.user));
    return out.length ? out : [el("p", { class: "empty", text: T.noMemory })];
  }
  const PAGES = { diary: diary, now: now, memory: memory };

  // ---------------------------------------------------------------- drawing and loading
  function draw() {
    drawStatus();
    $("tabs").hidden = !state.data;
    $("tabs").replaceChildren.apply($("tabs"), Object.keys(PAGES).map(function (name) {
      return el("button", { role: "tab", "aria-selected": String(name === state.tab), text: T.tabs[name], onclick: function () { state.tab = name; draw(); window.scrollTo(0, 0); } });
    }));
    const strip = document.querySelector(".days"), left = strip ? strip.scrollLeft : 0;
    const body = state.data ? PAGES[state.tab](state.data) : [el("p", { class: "empty", text: state.problem || T.loading })];
    if (state.data && state.problem) body.unshift(el("p", { class: "stale", text: state.problem }));
    $("view").replaceChildren.apply($("view"), body);
    if (document.querySelector(".days")) document.querySelector(".days").scrollLeft = left;
  }
  let asked = 0;
  function load() {
    const mine = ++asked;
    fetch(API + (state.day ? "?day=" + state.day : ""), { headers: { Authorization: "Bearer " + tg.initData } })
      .then(function (answer) {
        if (answer.status === 401 || answer.status === 403) return Promise.reject(new Error("closed"));
        return answer.ok ? answer.json() : Promise.reject(new Error("failed"));
      })
      .then(function (data) { return { data: data, problem: "" }; }, function (error) {
        return error.message === "closed" ? { data: null, problem: T.closed } : { data: state.data, problem: T.failed };
      })
      .then(function (next) {
        if (mine !== asked) return; // a newer day was chosen meanwhile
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
