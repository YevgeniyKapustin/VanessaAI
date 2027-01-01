// The brain of the bot as it is now: its regions shine as they work, and a message
// can be followed on its way through them.
(function (Mini) {
  "use strict";
  const el = Mini.el, B = Mini.B, WAY = Mini.WAY, REGIONS = Mini.REGIONS;
  const LIBRARY = "https://cdn.jsdelivr.net/npm/three@0.147.0/build/three.min.js";
  const SAME = "sha384-vV17nr/rMaJqmeZkFUzXLpHdQ+ME5QHKdydaqqN+3Ga39RJlNrTatJxHwGV4ml2C";
  // The server asks not to keep the files; the mesh is big and never changes. A new
  // one needs a new name here.
  const KEPT = "vanessa-brain-1";
  // A region that has just worked shines, and is back to rest in a few hours.
  const REST = 0.55, SHINES = 1.15, FADES = 2 * 3600;

  const state = { mode: "regions", sel: "prefrontal", inner: false, signal: null, step: 0, data: null, problem: "", busy: false };
  let root = null, view = null, parts = {};

  // ---------------------------------------------------------------- the picture
  function library() {
    if (window.THREE) return Promise.resolve();
    return new Promise(function (done, failed) {
      const node = el("script", { src: LIBRARY, integrity: SAME, crossorigin: "anonymous" });
      node.onload = done; node.onerror = failed; document.head.append(node);
    });
  }
  async function mesh() {
    const store = window.caches ? await caches.open(KEPT).catch(function () { return null; }) : null;
    let answer = store && await store.match("mesh.js");
    if (!answer) {
      answer = await fetch("mesh.js");
      if (!answer.ok) throw new Error("no mesh");
      if (store) store.put("mesh.js", answer.clone()).catch(function () {});
    }
    const text = await answer.text();
    return JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1));
  }
  async function picture() {
    try {
      const both = await Promise.all([mesh(), library()]);
      view = window.brainView({ host: parts.scan, tags: parts.tags, lines: parts.lines, brain: both[0], name: function (id) { return REGIONS[id][0]; }, pick: pick });
      parts.scan.classList.add("ready");
      light();
    } catch (error) {
      console.error(error);
      parts.scan.replaceChildren(el("p", { text: B.no3d }));
      parts.scan.classList.add("failed");
    }
  }
  function live() {
    const found = {}, d = state.data;
    Object.keys(REGIONS).forEach(function (id) {
      const at = d && d.regions[id].at;
      found[id] = REST + (at ? SHINES * Math.exp((at - d.now) / FADES) : 0);
    });
    return found;
  }
  const steps = function () { return state.signal ? state.signal.steps : []; };
  function light() {
    if (!view) return;
    const path = steps().slice(0, state.step + 1).map(function (step) { return step.region; });
    view.show({ sel: state.sel, inner: state.inner, live: live(), busy: state.busy ? ["cortex", "prefrontal"] : [], path: path.filter(function (id, n) { return id !== path[n - 1]; }) });
  }

  // ---------------------------------------------------------------- what is chosen
  function pick(id) {
    const inside = window.brainView.inside(id);
    Object.assign(state, { mode: "regions", sel: id, signal: null, step: 0, inner: inside === null ? state.inner : inside });
    draw(); light();
  }
  function follow(signal, step) {
    Object.assign(state, { mode: "signals", signal: signal, step: step, sel: signal ? signal.steps[step].region : state.sel, inner: !!signal || state.inner });
    draw(); light();
    if (signal && parts.scan.getBoundingClientRect().top < 0) root.scrollIntoView({ block: "start" });
  }

  // ---------------------------------------------------------------- how it is
  function how(s) {
    if (!s.turns) return "";
    const from = Mini.hour(s.asleep || s.woke), to = Mini.hour(s.turns);
    if (s.asleep) return s.up ? B.up + " " + from : B.asleep + " " + from + ", " + B.wakes + " " + to;
    return B.awake + " " + from + ", " + (s.turns - state.data.now < 600 ? B.sleepy : B.sleeps + " " + to);
  }
  function condition() {
    const s = state.data && state.data.state;
    const old = state.data && state.problem ? [el("p", { class: "stale", text: state.problem })] : [];
    if (!s || !s.turns) return old;
    return old.concat(el("p", { class: "how", text: how(s) }),
      Mini.blocks.meter(Mini.BLOCKS.alertness, { value: s.alertness, least: 0 }), Mini.blocks.meter(Mini.BLOCKS.mood, { value: s.mood, least: -1 }));
  }

  // ---------------------------------------------------------------- a region
  function chips() {
    return Object.keys(REGIONS).map(function (id) {
      return el("button", { "data-r": id, style: "--h:" + window.brainView.hue(id), text: REGIONS[id][0], onclick: function () { pick(id); } });
    });
  }
  function card() {
    const d = state.data, about = REGIONS[state.sel], told = d ? d.regions[state.sel].blocks : [];
    return [el("h2", { text: about[0] }), el("p", { class: "hint", text: about[1] })]
      .concat(told.length ? told.flatMap(function (one) { return Mini.blocks.block(one, d.state.asleep); }) : [el("p", { class: "meta", text: state.problem || (d ? B.quiet : Mini.T.loading) })]);
  }

  // ---------------------------------------------------------------- the way of a signal
  function list() {
    const found = state.data ? state.data.signals : [];
    if (!found.length) return [el("p", { class: "empty", text: state.data ? B.noSignals : state.problem || Mini.T.loading })];
    return [el("p", { class: "hint", text: B.pick }), el("div", { class: "rows" }, found.map(function (signal) {
      const where = [signal.who, Mini.blocks.place(signal), Mini.ago(signal.at), signal.replied ? B.answered : B.passed];
      return el("button", { class: "signal", onclick: function () { follow(signal, 0); } },
        el("span", { class: "told", text: signal.text }), el("span", { class: "meta", text: where.filter(Boolean).join(" · ") }));
    }))];
  }
  const named = function (name, items) { return items && items.length ? Mini.blocks.part(name, items.join("; ")) : null; };
  function told(step) {
    if (step.key === "point") return [Mini.blocks.part(B.doing, step.doing), named(B.mean, step.mean), named(B.wait, step.wait), Mini.blocks.part(B.wants, step.text)];
    if (step.key === "tools") return [el("p", { class: "told", text: step.tools.join(", ") }), el("p", { class: "meta", text: step.count + " " + B.times })];
    if (step.key === "went") return [el("p", { class: "told", text: B.took + " " + step.took + " " + B.sec })];
    if (!step.text) return [];
    const quoted = step.key === "came" || step.key === "words";
    return [step.who && el("p", { class: "who", text: step.who }), quoted ? el("p", { class: "said", text: step.text }) : Mini.blocks.long(step.text, "step" + state.signal.id + state.step)];
  }
  function way() {
    const all = steps(), step = all[state.step], go = function (n) { return function () { follow(state.signal, state.step + n); }; };
    const back = el("button", { text: B.back, onclick: go(-1) }), next = el("button", { text: B.next, onclick: go(1) });
    back.disabled = !state.step; next.disabled = state.step === all.length - 1;
    return [el("div", { class: "walk" }, back, el("span", { text: B.step + " " + (state.step + 1) + " " + B.of + " " + all.length }), next),
      el("h2", { text: REGIONS[step.region][0] }), el("p", { class: "hint", text: WAY[step.key] })].concat(told(step),
      [el("button", { class: "link", text: B.all, onclick: function () { follow(null, 0); } })]);
  }

  // ---------------------------------------------------------------- the page
  function build() {
    parts = {
      how: el("div", { class: "state" }), scan: el("div", { id: "scan" }), tags: el("div", { class: "tags" }),
      lines: document.createElementNS("http://www.w3.org/2000/svg", "svg"), chips: el("div", { class: "chips" }), told: el("section", { "aria-live": "polite" }),
    };
    const side = function (name, inner) { return el("button", { text: name, "data-inner": String(inner), onclick: function () { state.inner = inner; draw(); light(); } }); };
    const mode = function (name) { return el("button", { text: B[name], "data-mode": name, onclick: function () { name === "signals" ? follow(null, 0) : pick(state.sel); } }); };
    parts.sides = el("div", { class: "sides" }, side(B.outside, false), side(B.inside, true));
    parts.modes = el("div", { class: "modes" }, mode("regions"), mode("signals"));
    parts.chips.append.apply(parts.chips, chips());
    parts.scan.append(parts.lines, parts.tags, parts.sides);
    root = el("div", { class: "brain" }, parts.how, parts.scan, parts.modes, parts.chips, parts.told);
    picture();
  }
  // The chosen chip comes into sight when it is chosen, not at every redraw.
  function choose() {
    parts.chips.childNodes.forEach(function (chip) {
      const on = chip.dataset.r === state.sel, was = chip.getAttribute("aria-pressed") === "true";
      chip.setAttribute("aria-pressed", String(on));
      if (on && !was) parts.chips.scrollLeft = chip.offsetLeft - parts.chips.offsetLeft - 16;
    });
  }
  function draw() {
    const regions = state.mode === "regions";
    parts.how.replaceChildren.apply(parts.how, condition());
    parts.sides.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.inner === String(state.inner))); });
    parts.modes.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.mode === state.mode)); });
    parts.chips.hidden = !regions;
    if (regions) choose();
    const body = regions ? card() : state.signal ? way() : list();
    parts.told.replaceChildren.apply(parts.told, body.filter(Boolean));
  }
  function load() {
    Mini.ask("/brain").then(function (data) { return { data: data, problem: "" }; }, function () { return { problem: Mini.T.failed }; })
      .then(function (next) {
        Object.assign(state, next);
        if (root) { draw(); light(); }
      });
  }
  // `d`: what the bot is doing now; while it works, the cortex breathes.
  function page(d) {
    const busy = d.busy.length > 0, changed = busy !== state.busy;
    state.busy = busy;
    if (!root) { build(); draw(); } else if (changed) light();
    return root;
  }
  Mini.brain = { page: page, load: load };
})(window.Mini);
