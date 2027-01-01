// The mini app: how the bot's brain is, what it is doing and what it remembers.
(function (Mini) {
  "use strict";
  const EVERY = 20000;
  const tg = Mini.tg, T = Mini.T, el = Mini.el, ago = Mini.ago, clock = Mini.clock;
  document.documentElement.lang = Mini.lang;

  const state = { tab: "brain", data: null, open: new Set(), problem: "" };
  const $ = function (id) { return document.getElementById(id); };

  // ---------------------------------------------------------------- what the bot is doing
  function kind(work, jobs) {
    if (work.source === "telegram") return T.chat;
    const its = function (name) { return jobs.some(function (job) { return String(job).startsWith(name); }); };
    if (work.source === "cron" && its("vanessa-sleep")) return T.sleep;
    if (work.source === "cron" && its("vanessa-own")) return T.own;
    return T.job;
  }
  function busyLine(work, jobs) {
    const step = work.tool ? Mini.STEPS[work.tool] : "";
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
  function sleepDay(mark) { const s = String(mark || ""); return s.length === 8 ? Mini.dayName(s.slice(0, 4) + "-" + s.slice(4, 6) + "-" + s.slice(6)) : ""; }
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
    const ahead = d.posts.concat(d.meant || []).sort(function (a, b) { return a.next_run - b.next_run; }).map(function (p) { return row(p.next_run ? clock(p.next_run) : "", p.text || p.wish); });
    out.push(el("h2", { text: T.ahead }), ahead.length ? el("div", { class: "rows" }, ahead) : el("p", { class: "meta", text: T.noAhead }));
    if (d.thoughts.length) out.push(el("h2", { text: T.thoughts }), el("div", { class: "rows" }, d.thoughts.map(thought)));
    return out;
  }
  function memory(d) {
    const part = function (title, text) {
      const items = String(text || "").split(/\n?§\n?/).filter(function (item) { return item.trim(); });
      return items.length ? [el("h2", { text: title }), el("div", { class: "rows" }, items.map(function (item) { return Mini.prose(item.split("\n")); }))] : [];
    };
    const out = part(T.mind, d.memory.mind).concat(part(T.user, d.memory.user));
    return out.length ? out : [el("p", { class: "empty", text: T.noMemory })];
  }
  // The brain keeps its picture between redraws, and its data is its own.
  function brain(d) { return [Mini.brain.page(d)]; }
  const PAGES = { brain: brain, now: now, memory: memory };

  // ---------------------------------------------------------------- drawing and loading
  function draw() {
    drawStatus();
    $("tabs").hidden = !state.data;
    $("tabs").replaceChildren.apply($("tabs"), Object.keys(PAGES).map(function (name) {
      return el("button", { role: "tab", "aria-selected": String(name === state.tab), text: T.tabs[name], onclick: function () { state.tab = name; draw(); window.scrollTo(0, 0); load(); } });
    }));
    const body = state.data ? PAGES[state.tab](state.data) : [el("p", { class: "empty", text: state.problem || T.loading })];
    if (state.data && state.problem) body.unshift(el("p", { class: "stale", text: state.problem }));
    // Taken out and put back, the picture of the brain would blink.
    if (body.length !== 1 || body[0] !== $("view").firstChild || $("view").children.length !== 1) $("view").replaceChildren.apply($("view"), body);
  }
  let asked = 0;
  function load() {
    const mine = ++asked;
    if (state.tab === "brain") Mini.brain.load();
    Mini.ask("")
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
})(window.Mini);
