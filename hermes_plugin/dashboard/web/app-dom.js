// Building blocks of the mini app: nodes and time. Everything shown is text the bot
// or people wrote, never markup.
(function (Mini) {
  "use strict";
  const T = Mini.T, lang = Mini.lang;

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
  const hour = function (sec) { return new Date(sec * 1000).toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" }); };

  // The data of the bot whose button was pressed: Telegram's signature says whose.
  function ask(path) {
    return fetch("/api/plugins/vanessa/app" + path, { headers: { Authorization: "Bearer " + Mini.tg.initData } })
      .then(function (answer) {
        if (answer.status === 401 || answer.status === 403) return Promise.reject(new Error("closed"));
        return answer.ok ? answer.json() : Promise.reject(new Error("failed"));
      });
  }
  Object.assign(Mini, { el: el, prose: prose, dayName: dayName, ago: ago, clock: clock, hour: hour, ask: ask });
})(window.Mini);
