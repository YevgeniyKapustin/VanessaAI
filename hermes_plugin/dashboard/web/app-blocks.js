// What a region of the brain tells of itself. The server sends blocks of a few kinds:
// rows, bars, counts and one value; a key names what each of them is about.
(function (Mini) {
  "use strict";
  const el = Mini.el, T = Mini.T, B = Mini.B, NAMES = Mini.NAMES;
  // Long texts read whole stay whole when the data comes anew.
  const open = new Set();

  function place(row) {
    if (row.group !== undefined) return row.group || "";
    if (row.private === undefined) return "";
    return row.private && row.private !== row.who ? B.privately + ", " + row.private : B.privately;
  }
  function meta(row) {
    const parts = [row.title, row.kind && NAMES[row.kind], row.who, place(row), row.at && Mini.ago(row.at)];
    const text = parts.filter(Boolean).join(" · ");
    return text && el("p", { class: "meta", text: text });
  }
  function long(text, name) {
    if (text.length < 180) return el("p", { class: "told", text: text });
    const node = el("button", { class: "told long", "aria-expanded": String(open.has(name)), text: text });
    node.onclick = function () {
      const now = !open.has(name);
      now ? open.add(name) : open.delete(name);
      node.setAttribute("aria-expanded", String(now));
    };
    return node;
  }
  const part = function (name, text) { return text && el("p", { class: "part" }, el("b", { text: name + ": " }), text); };
  const quote = function (text) { return text && el("p", { class: "about", text: B.on + " «" + text + "»" }); };

  // How strong a feeling was, and how much of it is left, in five dots.
  function dots(row) {
    if (!row.strength) return null;
    const left = Math.ceil(row.left), tone = row.sign > 0 ? "good" : row.sign < 0 ? "bad" : "even";
    const node = el("span", { class: "dots " + tone, role: "img", "aria-label": row.strength + " / 5" });
    for (let n = 1; n <= 5; n++) node.append(el("i", { class: n <= left ? "on" : n <= row.strength ? "was" : "" }));
    return node;
  }

  const ROWS = {
    people: function (row, name) { return [el("p", { class: "who", text: row.who }), row.at ? el("p", { class: "meta", text: T.lastSaid + " " + Mini.ago(row.at) }) : null, row.text && long(row.text, name)]; },
    said: function (row, name) { return [meta(row), part(B.thought, row.point !== row.text && row.point), el("p", { class: "said", text: row.text })]; },
    talks: function (row) { return [el("p", { class: "who", text: row.group || B.privately + (row.private ? ", " + row.private : "") }), el("p", { class: "meta", text: [B.cameIn + " " + row.came, B.went + " " + row.went, Mini.ago(row.at)].join(" · ") })]; },
    decided: function (row) { return [el("p", { class: "verdict", text: NAMES[row.verdict] || row.verdict }), el("p", { class: "told", text: row.text }), meta(row)]; },
    thoughts: function (row, name) { return [meta({ at: row.at }), long(row.text, name), part(B.pulled, row.pull), part(B.cameOf, row.came)]; },
    hoped: function (row) { return [el("p", { class: "told", text: row.text }), part(B.hoped, row.came || B.nothing), quote(row.about), meta(row)]; },
    mean: function (row, name) { return [row.moment ? el("p", { class: "moment", text: Mini.clock(row.moment) }) : null, long(row.text, name), meta({ group: row.group, private: row.private })]; },
    days: function (row, name) { return [el("p", { class: "who", text: Mini.dayName(row.day) }), long(row.text, name)]; },
    version: function (row) { return [el("p", { class: "told", text: row.text })]; },
    gestures: function (row) { return [el("p", { class: "emoji", text: row.text }), quote(row.about), meta(row)]; },
  };
  ROWS.reactions = ROWS.gestures;
  ROWS.on_mind = ROWS.days;
  ROWS.trained = function (row) { return [el("div", { class: "row" }, el("span", { text: row.text }), el("span", { text: Mini.ago(row.at) }))]; };
  function usual(row, name) { return [dots(row), long(row.text, name), quote(row.about), meta(row)]; }

  function bar(value, least, mark) {
    const part = function (v) { return (v - least) / (1 - least) * 100; }, zero = part(0), end = part(value);
    const node = el("span", { class: "bar" + (value < 0 ? " bad" : "") });
    node.append(el("i", { style: "left:" + Math.min(zero, end) + "%;width:" + Math.abs(end - zero) + "%" }));
    if (least < 0) node.append(el("s", { style: "left:" + zero + "%" }));
    if (mark !== undefined) node.append(el("u", { style: "left:" + part(mark) + "%" }));
    return node;
  }
  function meter(name, block, note) {
    return el("div", { class: "meter" }, el("span", { text: name }), bar(block.value, block.least, block.mark), note && el("small", { text: note }));
  }
  // Minutes of the day, by the clock of the bot.
  const time = function (minutes) { return String(Math.floor(minutes / 60) % 24).padStart(2, "0") + ":" + String(minutes % 60).padStart(2, "0"); };
  function count(pair, key) {
    const name = NAMES[pair[0]] || pair[0];
    if (key === "clock") return el("li", { text: name + " " + time(pair[1]) });
    return el("li", {}, el("b", { text: String(pair[1]) }), " " + name);
  }

  function content(block) {
    if (block.rows) return el("div", { class: "rows" }, block.rows.map(function (row, n) { return el("div", {}, (ROWS[block.key] || usual)(row, block.key + (row.at || n))); }));
    if (block.bars) return el("div", {}, block.bars.map(function (one) { return meter(one.act ? [NAMES[one.act], place(one)].filter(Boolean).join(", ") : one.text, { value: one.value, least: block.key === "missed" ? 0 : -1 }); }));
    return el("ul", { class: "counts" }, Object.entries(block.counts).map(function (pair) { return count(pair, block.key); }));
  }
  function block(one, asleep) {
    const name = Mini.BLOCKS[one.key] || one.key;
    if (one.value !== undefined) return [meter(name, one, one.key === "pressure" ? (asleep ? B.wakesAt : B.sleepsAt) : "")];
    return [el("h3", { text: name }), content(one)];
  }
  Mini.blocks = { block: block, meter: meter, place: place, long: long, part: part };
})(window.Mini);
