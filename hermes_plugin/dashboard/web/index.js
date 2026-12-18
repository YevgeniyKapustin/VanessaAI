(function () {
  "use strict";
  // Vanessa tab for the Hermes dashboard: plain JS against the host plugin SDK.
  // One page, two columns. Left: what she is doing and thinking now, then one
  // feed of everything she did. Right: the numbers, what is ahead, what she knows.
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
  const h = React.createElement;
  const { useState, useEffect, useCallback } = SDK.hooks;
  const API = "/api/plugins/vanessa";
  const DAYS = 14;

  // ---------------------------------------------------------------- time and numbers
  function toSec(v) {
    if (typeof v === "number") return v;
    if (!v) return 0;
    const s = String(v);
    // "2026-12-18 12:39:12" written by the server is UTC
    const iso = /^\d{4}-\d\d-\d\d \d\d:\d\d/.test(s) ? s.replace(" ", "T") + "Z" : s;
    return Date.parse(iso) / 1000 || 0;
  }
  const pad = function (n) { return String(n).padStart(2, "0"); };
  function dayKey(sec) {
    const d = new Date(sec * 1000);
    return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
  }
  function hm(sec) { return new Date(sec * 1000).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" }); }
  function dayName(sec) {
    const now = Date.now() / 1000, key = dayKey(sec);
    if (key === dayKey(now)) return "Сегодня";
    if (key === dayKey(now - 86400)) return "Вчера";
    if (key === dayKey(now + 86400)) return "Завтра";
    return new Date(sec * 1000).toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
  }
  function whenLabel(sec) {
    if (!sec) return "когда придёт время";
    const key = dayKey(sec), now = Date.now() / 1000;
    if (key === dayKey(now)) return hm(sec);
    if (key === dayKey(now + 86400)) return "завтра " + hm(sec);
    return new Date(sec * 1000).toLocaleDateString("ru-RU", { day: "numeric", month: "short" }) + ", " + hm(sec);
  }
  function ago(sec) {
    const s = Math.round(Date.now() / 1000 - sec);
    if (s < 60) return "только что";
    if (s < 3600) return Math.round(s / 60) + " мин назад";
    if (s < 86400) return Math.round(s / 3600) + " ч назад";
    return Math.round(s / 86400) + " дн назад";
  }
  const num = function (n) { return (n || 0).toLocaleString("ru-RU"); };
  const compact = function (n) {
    return n >= 10000 ? new Intl.NumberFormat("ru-RU", { notation: "compact", maximumFractionDigits: 1 }).format(n) : num(n);
  };
  function plural(n, one, few, many) {
    const m10 = n % 10, m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return one;
    if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few;
    return many;
  }
  // the last n calendar days, oldest first, with zeros where the API had no row
  function fillDays(rows, n) {
    const byDay = {};
    (rows || []).forEach(function (r) { byDay[r.day] = r; });
    const out = [];
    for (let i = n - 1; i >= 0; i--) {
      const key = dayKey(Date.now() / 1000 - i * 86400);
      out.push(Object.assign({ day: key }, byDay[key] || {}));
    }
    return out;
  }

  // ---------------------------------------------------------------- icons
  const ICONS = {
    alert: ["M12 8v5", "M12 16.5v.01", "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z"],
    down: ["M6 9l6 6l6-6"],
    thought: ["M4 5h16v11h-9.5l-4 3.5V16H4z", "M8.5 10.5h.01", "M12 10.5h.01", "M15.5 10.5h.01"],
    reply: ["M9 14l-4-4l4-4", "M5 10h9a5 5 0 0 1 5 5v3"],
    silent: ["M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z", "M5.6 5.6l12.8 12.8"],
    ship: ["M12 16V4", "M7 9l5-5l5 5", "M5 20h14"],
    check: ["M5 12.5l4.5 4.5L19 7"],
    back: ["M9 14L4 9l5-5", "M4 9h10a6 6 0 0 1 0 12h-3"],
    code: ["M8 8l-4 4l4 4", "M16 8l4 4l-4 4", "M13.5 5l-3 14"],
    note: ["M7 4h10v16l-5-3.5L7 20z"],
    flag: ["M5 21V4", "M5 5h12l-2 4l2 4H5"],
    person: ["M12 12a4 4 0 1 0 0-8a4 4 0 0 0 0 8z", "M5 20a7 7 0 0 1 14 0"],
  };
  function Icon(props) {
    const s = props.size || 16;
    return h("svg", { className: "vn-icon", width: s, height: s, viewBox: "0 0 24 24", "aria-hidden": "true" },
      ICONS[props.name].map(function (d, i) { return h("path", { key: i, d: d }); }));
  }
  // dark host text means a dark theme: the tooltip picks its tone from it
  function tone(el) {
    if (!el) return;
    const c = (getComputedStyle(el).color.match(/[\d.]+/g) || [236, 239, 244]).map(Number);
    el.setAttribute("data-tone", (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255 > 0.55 ? "dark" : "light");
  }

  // ---------------------------------------------------------------- data
  const SOURCE = { telegram: "чат", cron: "сама по себе", api_server: "API", subagent: "помощник", oneshot: "разовое", tui: "терминал" };
  const sourceName = function (s) { return SOURCE[s] || s; };
  const KIND = { moment: "моменты", event: "события", fact: "факты", glossary: "слова", quote: "цитаты", recommendation: "советы" };
  const INITIATIVE = { free_time: "свободное время" };
  const cleanTitle = function (t) { return String(t || "").replace(/\s·\s.*$/, ""); };
  const failText = function (e) { return String((e && e.message) || e); };

  // Four blocks of numbers load independently: one failing never blanks the page.
  function useBlocks() {
    const paths = { silence: "/silence?days=" + DAYS, plans: "/plans", growth: "/growth", stats: "/stats?days=" + DAYS };
    const [state, setState] = useState({});
    const load = useCallback(function () {
      Object.keys(paths).forEach(function (k) {
        SDK.fetchJSON(API + paths[k])
          .then(function (data) { setState(function (o) { return Object.assign({}, o, { [k]: { data: data } }); }); })
          .catch(function (e) { setState(function (o) { return Object.assign({}, o, { [k]: { data: (o[k] || {}).data, error: failText(e) } }); }); });
      });
    }, []);
    useEffect(function () {
      load();
      const t = setInterval(load, 30000);
      return function () { clearInterval(t); };
    }, []);
    return { state: state, reload: load };
  }
  function useThoughts(source, enabled) {
    const [st, setSt] = useState({ items: [], next: null, sources: [], error: null, loaded: false });
    const load = useCallback(function (before) {
      const q = "?limit=60&source=" + encodeURIComponent(source) + (before ? "&before=" + before : "");
      SDK.fetchJSON(API + "/thoughts" + q).then(function (d) {
        setSt(function (o) { return { items: before ? o.items.concat(d.items) : d.items, next: d.next, sources: d.sources, error: null, loaded: true }; });
      }).catch(function (e) { setSt(function (o) { return Object.assign({}, o, { error: failText(e), loaded: true }); }); });
    }, [source]);
    useEffect(function () {
      if (!enabled) return;
      setSt({ items: [], next: null, sources: [], error: null, loaded: false });
      load(null);
      // refresh only the newest page; older pages the reader opened stay as they are
      const t = setInterval(function () { load(null); }, 30000);
      return function () { clearInterval(t); };
    }, [source, enabled]);
    return Object.assign({}, st, { more: function () { if (st.next) load(st.next); }, reload: function () { load(null); } });
  }
  // Consecutive thoughts of one run fold into one entry: the same source and
  // title, and in a chat the same message she was answering.
  function groupThoughts(items) {
    const out = [];
    items.forEach(function (t) {
      const g = out[out.length - 1];
      const same = g && g.source === t.source && g.title === t.title && (t.source !== "telegram" || g.steps[0].heard === t.heard);
      if (same) g.steps.push(t);
      else out.push({ source: t.source, title: t.title, steps: [t] });
    });
    return out;
  }
  // What a run of hers was, in words: her cron jobs have technical names.
  const JOBS = [[/^vanessa-free-time/, "Свободное время"], [/^vanessa-task-/, "Своя задача"], [/^vanessa-sleep|ночь/i, "Ночь"]];
  function runTitle(g) {
    if (g.source === "telegram") return "Разговор";
    const t = cleanTitle(g.title), hit = JOBS.find(function (j) { return j[0].test(t); });
    return hit ? hit[1] : t.replace(/^vanessa-/, "") || sourceName(g.source);
  }
  const SILENT_RE = /^\s*\[SILENT\]\s*$/;

  // ---------------------------------------------------------------- small parts
  function Empty(props) { return h("p", { className: "vn-empty" }, props.text); }
  function Card(props) {
    return h("section", { className: "vn-card " + (props.cls || "") },
      h("h3", null, props.title, props.hint ? h("span", null, props.hint) : null), props.children);
  }
  function ErrorBanner(props) {
    return h("div", { className: "vn-error", role: "alert" }, h(Icon, { name: "alert", size: 20 }),
      h("span", null, h("strong", null, "Не загрузилось: "), props.text),
      props.retry ? h("button", { className: "vn-btn", onClick: props.retry }, "Повторить") : null);
  }
  function Tools(props) {
    return props.names.length ? h("div", { className: "vn-tools" }, props.names.map(function (n, i) { return h("code", { key: i }, n); })) : null;
  }
  function Said(props) { return h("div", { className: "vn-said" }, h(Icon, { name: "reply", size: 16 }), h("span", null, props.text)); }
  // A ranked list: one hue, the value in text, the bar is only a hint.
  function Ranks(props) {
    const rows = props.rows || [];
    if (!rows.length) return h(Empty, { text: props.empty || "Пока нет данных" });
    const max = Math.max(1, ...rows.map(function (r) { return r.count; }));
    return h("ul", { className: "vn-ranks" }, rows.map(function (r, i) {
      return h("li", { key: i, title: r.label + ": " + num(r.count) },
        h("span", { className: "vn-rank-bar", style: { width: Math.max(3, 100 * r.count / max) + "%" } }),
        h("span", { className: "vn-rank-l" }, r.label), h("span", { className: "vn-rank-n" }, num(r.count)));
    }));
  }
  function Chips(props) {
    return h("div", { className: "vn-chips", role: "group", "aria-label": props.label }, props.items.map(function (c) {
      return h("button", { key: c.id, className: "vn-chip" + (c.id === props.value ? " vn-on" : ""), "aria-pressed": c.id === props.value,
        onClick: function () { props.onPick(c.id); } }, c.label);
    }));
  }

  // ---------------------------------------------------------------- now
  function ThoughtBody(props) {
    const lead = props.lead;
    const [full, setFull] = useState(false);
    const text = (lead.thought || "").trim(), long = text.length > 380;
    return h("div", null,
      lead.heard && lead.source === "telegram" ? h("p", { className: "vn-heard" }, "Ей написали: " + lead.heard.slice(0, 240)) : null,
      text ? h("p", { className: "vn-think" + (full || !long ? "" : " vn-clamp") }, text) : h("p", { className: "vn-think vn-quiet" }, "Без слов"),
      long ? h("button", { className: "vn-link", onClick: function () { setFull(!full); } }, full ? "Свернуть" : "Читать дальше") : null,
      h(Tools, { names: lead.tools }),
      lead.said ? h(Said, { text: lead.said }) : null);
  }
  function Now(props) {
    const live = (props.stats && props.stats.now) || [], plans = props.plans, m = (plans && plans.marks) || {};
    const g = props.group;
    const lead = g && (g.steps.find(function (t) { return (t.thought || "").trim() || t.said; }) || g.steps[0]);
    const busy = live[0];
    return h("section", { className: "vn-card vn-now" + (busy ? " vn-live" : ""), "aria-live": "polite" },
      h("div", { className: "vn-now-head" },
        h("span", { className: "vn-dot" }),
        h("strong", null, busy ? "Сейчас занята: " + sourceName(busy.source) : "Сейчас тихо"),
        h("span", { className: "vn-now-meta" }, busy
          ? (busy.doing || cleanTitle(busy.title) || "")
          : (m.free_time_next ? "Свободное время: " + whenLabel(m.free_time_next) : ""))),
      lead ? h("div", { className: "vn-now-body" },
        h("div", { className: "vn-now-from" }, "Последняя мысль · " + (g.source === "telegram" ? sourceName(g.source) : cleanTitle(g.title) || sourceName(g.source)) + " · " + ago(lead.at)),
        h(ThoughtBody, { lead: lead })) : h(Empty, { text: props.loaded ? "Мыслей пока нет. Они появятся, когда она о чём-то подумает." : "Загружаю…" }));
  }

  // ---------------------------------------------------------------- numbers: tiles and chart
  const sumKey = function (rows, k) { return rows.reduce(function (a, r) { return a + (r[k] || 0); }, 0); };
  function METRICS() {
    const mono = [{ color: "var(--vn-said)" }];
    return [
      { id: "talk", label: "Услышала", key: "heard", from: "silence", fmt: num,
        series: [{ key: "heard", label: "услышала", color: "var(--vn-heard)" }, { key: "said", label: "сказала", color: "var(--vn-said)" }] },
      { id: "calls", label: "Обращений к модели", key: "calls", from: "stats", fmt: compact, series: [{ key: "calls", label: "обращений", color: mono[0].color }] },
      { id: "think", label: "Токенов на мысли", key: "tokens_thought", from: "stats", fmt: compact, series: [{ key: "tokens_thought", label: "токенов", color: mono[0].color }] },
      { id: "cost", label: "Расход", key: "cost", from: "stats", fmt: function (v) { return "$" + v.toFixed(2); }, series: [{ key: "cost", label: "расход", color: mono[0].color }] },
    ];
  }
  const METRIC_LIST = METRICS();
  function delta(rows, key) {
    const a = sumKey(rows.slice(0, rows.length >> 1), key), b = sumKey(rows.slice(rows.length >> 1), key);
    if (!a) return null;
    return b / a;
  }
  // growth against the week before: a percent, or "xN" once it is more than tripled
  function deltaText(r) {
    if (r == null) return "за " + DAYS + " дн";
    if (r >= 3) return "▲ ×" + r.toFixed(r >= 10 ? 0 : 1).replace(".", ",") + " за 7 дн";
    const p = Math.round(100 * (r - 1));
    return (p >= 0 ? "▲ " : "▼ ") + Math.abs(p) + "% за 7 дн";
  }
  function niceMax(v) {
    const p = Math.pow(10, Math.floor(Math.log10(Math.max(1e-9, v))));
    return [1, 2, 5, 10].map(function (k) { return k * p; }).find(function (k) { return k >= v; });
  }
  // Columns are plain boxes, so text keeps its real size at any width.
  function Columns(props) {
    const rows = props.rows, series = props.series, fmt = props.fmt;
    const top = niceMax(Math.max(1e-9, ...rows.flatMap(function (r) { return series.map(function (s) { return r[s.key] || 0; }); })));
    return h("div", { className: "vn-plot" },
      h("div", { className: "vn-y", "aria-hidden": "true" }, [1, 0.5, 0].map(function (f) {
        return h("span", { key: f, style: { bottom: 100 * f + "%" } }, f ? compact(top * f) : "0");
      })),
      h("div", { className: "vn-bars-wrap" },
        h("div", { className: "vn-gridlines", "aria-hidden": "true" }, h("i"), h("i"), h("i")),
        h("div", { className: "vn-days" }, rows.map(function (r, i) {
          const label = r.day.slice(8) + "." + r.day.slice(5, 7);
          const side = i < 3 ? " vn-tip-l" : i > rows.length - 4 ? " vn-tip-r" : "";
          return h("button", { key: r.day, className: "vn-day" + side, type: "button",
            "aria-label": label + ": " + series.map(function (s) { return s.label + " " + fmt(r[s.key] || 0); }).join(", ") },
            h("span", { className: "vn-bars" }, series.map(function (s) {
              const v = r[s.key] || 0;
              return h("i", { key: s.key, style: { height: v ? Math.max(2, 100 * v / top) + "%" : 0, background: s.color } });
            })),
            h("span", { className: "vn-x" }, r.day.slice(8)),
            h("span", { className: "vn-tip" }, h("b", null, label),
              series.map(function (s) {
                return h("span", { key: s.key }, h("i", { style: { background: s.color } }), s.label, h("em", null, fmt(r[s.key] || 0)));
              })));
        }))));
  }
  function Pulse(props) {
    const [pick, setPick] = useState("talk");
    const m = METRIC_LIST.find(function (x) { return x.id === pick; });
    const data = {
      silence: fillDays((props.silence || {}).days, DAYS), stats: fillDays((props.stats || {}).days, DAYS),
    };
    const rows = data[m.from];
    const said = sumKey(data.silence, "said"), heard = sumKey(data.silence, "heard");
    return h("section", { className: "vn-card vn-pulse vn-p-nums" },
      h("div", { className: "vn-tiles", role: "group", "aria-label": "Показатель" }, METRIC_LIST.map(function (t) {
        const d = delta(data[t.from], t.key), total = sumKey(data[t.from], t.key);
        return h("button", { key: t.id, type: "button", className: "vn-tile" + (t.id === pick ? " vn-on" : ""), "aria-pressed": t.id === pick,
          onClick: function () { setPick(t.id); } },
          h("span", { className: "vn-tile-l" }, t.label),
          h("span", { className: "vn-tile-n" }, props[t.from] ? t.fmt(total) : "нет"),
          h("span", { className: "vn-tile-d", title: d == null ? "" : "последние 7 дней к предыдущим 7" }, props[t.from] ? deltaText(d) : "не загрузилось"));
      })),
      m.series.length > 1 ? h("div", { className: "vn-legend" }, m.series.map(function (s) {
        return h("span", { key: s.key }, h("i", { style: { background: s.color } }), s.label);
      }), h("span", { className: "vn-legend-note" }, heard ? "из " + num(heard) + " сказала " + Math.round(100 * said / heard) + "%" : "")) : null,
      h(Columns, { rows: rows, series: m.series, fmt: m.fmt }));
  }

  // ---------------------------------------------------------------- ahead
  function Ahead(props) {
    const d = props.plans, m = d.marks || {};
    const items = []
      .concat(m.free_time_next ? [{ at: m.free_time_next, kind: "Свободное время", text: "" }] : [])
      .concat(d.plans.map(function (p) { return { at: p.at, kind: "Задумка", text: p.about }; }))
      .concat(d.posts.map(function (p) { return { at: p.next_run, kind: p.task ? "Задача" : "Пост", text: p.wish || p.text, extra: p.cron }; }))
      .concat(d.jobs.map(function (j) { return { at: toSec(j.next), kind: "По расписанию", text: j.name, extra: j.schedule }; }))
      .sort(function (a, b) { return (a.at || 9e12) - (b.at || 9e12); });
    return h(Card, { title: "Впереди", cls: "vn-p-next" },
      items.length ? h("ul", { className: "vn-agenda" }, items.map(function (it, i) {
        return h("li", { key: i },
          h("time", null, whenLabel(it.at)),
          h("span", null, h("b", null, it.kind), it.text ? h("span", { className: "vn-clamp2" }, it.text) : null, it.extra ? h("code", null, it.extra) : null));
      })) : h(Empty, { text: "Ничего не задумано" }),
      d.unsaid.length ? h("div", { className: "vn-sub" },
        h("h4", null, "Оставила на потом"),
        h("ul", { className: "vn-plain" }, d.unsaid.map(function (x, i) { return h("li", { key: i }, h("time", null, ago(x.created_at)), h("span", { className: "vn-clamp2" }, x.text)); }))) : null,
      h("dl", { className: "vn-facts" },
        h("div", null, h("dt", null, "Последний раз гуляла"), h("dd", null, m.free_time_started ? ago(m.free_time_started) : "ещё нет")),
        h("div", null, h("dt", null, "Последнее ночное обдумывание"), h("dd", null, m.sleep_night ? String(m.sleep_night).replace(/(\d{4})(\d\d)(\d\d)/, "$3.$2.$1") : "ещё нет"))));
  }

  // ---------------------------------------------------------------- silence, work, knowledge
  function Quiet(props) {
    const [mode, setMode] = useState("quiet");
    const d = props.silence;
    const pick = function (replied) {
      return d.reasons.filter(function (r) { return !!r.replied === replied; }).map(function (r) { return { label: reasonName(r.reason), count: r.count }; });
    };
    return h(Card, { title: "Молчание и ответы", cls: "vn-p-nums" },
      h(Chips, { label: "Что показать", value: mode, onPick: setMode, items: [{ id: "quiet", label: "Почему молчала" }, { id: "said", label: "Почему ответила" }] }),
      h(Ranks, { rows: pick(mode === "said"), empty: "Причины начнут копиться с этой версии" }),
      h("div", { className: "vn-sub" }, h("h4", null, "Чаты"),
        h(Ranks, { rows: d.chats.map(function (c) { return { label: c.title || "?", count: (c.heard || 0) + (c.said || 0) }; }), empty: "Пока тишина" })));
  }
  function Work(props) {
    const d = props.stats, [all, setAll] = useState(false);
    const tools = d.tools.map(function (t) { return { label: t.tool, count: t.count }; });
    return h(Card, { title: "Откуда работа", cls: "vn-p-nums" },
      h(Ranks, { rows: d.sources.map(function (s) { return { label: sourceName(s.source), count: s.calls || 0 }; }) }),
      h("div", { className: "vn-sub" }, h("h4", null, "Инструменты"),
        h(Ranks, { rows: all ? tools : tools.slice(0, 5) }),
        tools.length > 5 ? h("button", { className: "vn-link", onClick: function () { setAll(!all); } }, all ? "Свернуть" : "Ещё " + (tools.length - 5)) : null));
  }
  function Knows(props) {
    const d = props.growth, notes = d.kinds.reduce(function (a, k) { return a + k.count; }, 0);
    return h(Card, { title: "Что она знает", cls: "vn-p-nums" },
      h("div", { className: "vn-pair" },
        h("div", null, h("b", null, num((d.people[0] || {}).count)), h("span", null, "знакомых людей")),
        h("div", null, h("b", null, num(notes)), h("span", null, "заметок"))),
      h(Ranks, { rows: d.kinds.map(function (k) { return { label: KIND[k.kind] || k.kind, count: k.count }; }), empty: "Пока ничего" }));
  }

  // ---------------------------------------------------------------- feed
  const hers = function (c) { return /vanessa/i.test(c.author); };
  const RELEASE = { installed: ["ship", "проверяет", ""], confirmed: ["check", "работает", " vn-tag-yes"], "rolled back": ["back", "откатила", " vn-tag-bad"] };
  const FILTERS = [{ id: "all", label: "Всё" }, { id: "talk", label: "Разговоры" }, { id: "self", label: "Сама" }, { id: "work", label: "Версии" }, { id: "learn", label: "Узнала" }];
  const GROUP_OF = { decision: "talk", initiative: "self", release: "work", commit: "work", note: "learn" };
  const CHECK_RE = /^vanessa-deploy-check-([0-9a-f]{7})/;
  const shaOf = function (s) { const m = /\b([0-9a-f]{7,40})\b/.exec(s || ""); return m ? m[1].slice(0, 7) : ""; };

  // One version of her: the commit, how it went out and how she checked it, as one entry.
  function releases(gr, groups) {
    const by = {};
    const get = function (sha) { return by[sha] || (by[sha] = { sha: sha, at: 0, steps: [], check: null, commit: null }); };
    (gr ? gr.deploys : []).forEach(function (x) {
      const r = get(shaOf(x.detail)), at = toSec(x.at);
      r.steps.push(x); if (at > r.at) { r.at = at; r.state = x.what; }
    });
    groups.forEach(function (g) {
      const m = CHECK_RE.exec(cleanTitle(g.title));
      if (m) { const r = get(m[1]); r.check = g; r.at = Math.max(r.at, g.steps[0].at); }
    });
    (gr ? gr.commits : []).forEach(function (c) { if (by[c.sha]) by[c.sha].commit = c; });
    return by;
  }
  function buildEvents(blocks, thoughts, filter, skipId) {
    const out = [], gr = blocks.growth, s = blocks.silence, p = blocks.plans;
    const groups = groupThoughts(thoughts.items), rel = releases(gr, groups);
    groups.forEach(function (g) {
      if (CHECK_RE.test(cleanTitle(g.title)) || g.steps[0].id === skipId) return;
      out.push({ key: "t" + g.steps[0].id, kind: "thought", group: g.source === "telegram" ? "talk" : "self", at: g.steps[0].at, g: g });
    });
    Object.keys(rel).forEach(function (sha) { if (sha) out.push({ key: "r" + sha, kind: "release", at: rel[sha].at, r: rel[sha] }); });
    // Why she spoke or kept quiet: a run already shows it, so only on its own tab.
    if (s && filter === "talk") s.recent.forEach(function (r, i) { out.push({ key: "d" + i + r.at, kind: "decision", at: r.at, r: r }); });
    if (p) p.initiatives.forEach(function (x, i) { out.push({ key: "i" + i, kind: "initiative", at: x.sent_at, x: x }); });
    if (gr) {
      gr.persona.concat(gr.commits).forEach(function (c) {
        const own = hers(c) || gr.persona.indexOf(c) >= 0;
        if (!rel[c.sha] && (own || filter === "work")) out.push({ key: "c" + c.sha, kind: "commit", at: c.at, c: c, own: own });
      });
      gr.notes.forEach(function (n, i) { out.push({ key: "n" + i, kind: "note", at: n.created_at, n: n }); });
    }
    const seen = {};
    let list = out.filter(function (e) { return !seen[e.key] && (seen[e.key] = true); });
    if (filter !== "all") list = list.filter(function (e) { return (e.group || GROUP_OF[e.kind]) === filter; });
    // Thoughts load page by page: do not show other events older than the oldest thought loaded.
    if (filter === "all" && thoughts.next && thoughts.items.length) {
      const cut = thoughts.items[thoughts.items.length - 1].at;
      list = list.filter(function (e) { return e.at >= cut; });
    }
    return list.sort(function (a, b) { return b.at - a.at; });
  }

  // Long text: a few lines, the rest on demand.
  function Clamp(props) {
    const [full, setFull] = useState(false);
    const text = (props.text || "").trim(), long = text.length > (props.max || 320);
    return h("div", null,
      h("p", { className: (props.cls || "vn-think") + (full || !long ? "" : " vn-clamp") }, text),
      long ? h("button", { className: "vn-link", onClick: function () { setFull(!full); } }, full ? "Свернуть" : "Читать дальше") : null);
  }
  function toolCount(steps) {
    const n = {};
    steps.forEach(function (t) { t.tools.forEach(function (x) { n[x] = (n[x] || 0) + 1; }); });
    return Object.keys(n).sort(function (a, b) { return n[b] - n[a]; }).map(function (x) { return n[x] > 1 ? x + " ×" + n[x] : x; });
  }
  // How she got there: every step, oldest first, folded by default.
  function Steps(props) {
    const [open, setOpen] = useState(false);
    const steps = props.steps.filter(function (t) { return (t.thought || "").trim() || t.tools.length || t.said; }).slice().reverse();
    if (!steps.length) return null;
    const tools = toolCount(steps);
    return h("div", { className: "vn-run" },
      h("button", { className: "vn-link", "aria-expanded": open, onClick: function () { setOpen(!open); } },
        h(Icon, { name: "down", size: 14 }), (open ? "Скрыть, " : props.label || "Как думала, ") + steps.length + " " + plural(steps.length, "шаг", "шага", "шагов"),
        !open && tools.length ? h("span", { className: "vn-run-tools" }, tools.slice(0, 3).join(" · ")) : null),
      open ? h("ol", { className: "vn-steps" }, steps.map(function (t, i) {
        const last = i === steps.length - 1;
        return h("li", { key: t.id }, h("time", null, hm(t.at)),
          h("div", null, (t.thought || "").trim() ? h(Clamp, { text: t.thought, max: 500 }) : null, h(Tools, { names: t.tools }),
            t.said && !(last && props.hideLast) && !SILENT_RE.test(t.said) ? h(Said, { text: t.said }) : null));
      })) : null);
  }
  // A chat turn or a run of her own: what started it, what she said, then the way there.
  function Run(props) {
    const g = props.g, first = g.steps[g.steps.length - 1];
    const answer = g.steps.find(function (t) { return t.said; });
    const quiet = !answer || SILENT_RE.test(answer.said);
    return h("div", null,
      g.source === "telegram" && first.heard ? h("p", { className: "vn-heard" }, h("b", null, "Ей: "), first.heard) : null,
      quiet ? h("p", { className: "vn-think vn-quiet" }, g.source === "telegram" ? "Промолчала" : "Ничего не сказала")
        : h("div", { className: "vn-said" }, h(Icon, { name: "reply", size: 16 }), h(Clamp, { text: answer.said, cls: "vn-said-text", max: 420 })),
      h(Steps, { steps: g.steps, hideLast: true }));
  }
  const REASON = {
    hers: "решила сама", owner_only: "личка хозяина", addressing: "обратились к ней", classifier_no: "не захотела",
    prefilter_side_talk: "разговор не с ней", bot_depth: "бот: слишком длинная цепочка", bot_cooldown: "бот: пауза", bot_hourly: "бот: хватит на час",
  };
  const reasonName = function (r) { return REASON[r] || String(r || "").replace(/_/g, " "); };
  function Event(props) {
    const e = props.e;
    let mark = "thought", title = "", tag = "", tagCls = "", sub = "", body = null, at = e.at;
    if (e.kind === "thought") {
      const g = e.g, start = g.steps[g.steps.length - 1].at;
      mark = g.source === "telegram" ? "reply" : "thought"; title = runTitle(g);
      sub = g.source === "telegram" ? cleanTitle(g.title) : "";
      tag = g.source === "telegram" ? "" : sourceName(g.source);
      if (e.at - start > 90) at = [start, e.at];
      body = h(Run, { g: g });
    } else if (e.kind === "release") {
      const r = e.r, st = RELEASE[r.state] || ["ship", r.check ? "проверяла" : "", ""];
      mark = st[0]; title = "Новая версия"; tag = st[1]; tagCls = st[2];
      body = h("div", null,
        h("p", { className: "vn-think" }, h("code", null, r.sha), " ", r.commit ? r.commit.subject : "",
          r.commit && !hers(r.commit) ? h("span", { className: "vn-fact-meta" }, " · " + r.commit.author.split(" ")[0]) : null),
        r.check ? h(Steps, { steps: r.check.steps, label: "Как проверяла, " }) : null);
    } else if (e.kind === "decision") {
      const r = e.r;
      mark = r.replied ? "reply" : "silent"; title = (r.who || "?") + " · " + r.chat;
      tag = r.replied ? "ответила" : "молчала"; tagCls = r.replied ? " vn-tag-yes" : "";
      body = h("div", null, h("p", { className: "vn-think vn-clamp2" }, r.text), h("span", { className: "vn-fact-meta" }, reasonName(r.reason)));
    } else if (e.kind === "initiative") {
      mark = "flag"; title = "Написала сама"; tag = INITIATIVE[e.x.kind] || e.x.kind;
      body = h("p", { className: "vn-think" }, e.x.landed == null ? "Ждёт отклика" : e.x.landed ? "Зашло" : "Не зашло");
    } else if (e.kind === "commit") {
      mark = "code"; title = e.own ? "Поменяла себя" : "Код"; tag = e.own ? "она" : e.c.author.split(" ")[0]; tagCls = e.own ? " vn-tag-yes" : "";
      body = h("p", { className: "vn-think" }, h("code", null, e.c.sha), " ", e.c.subject);
    } else {
      mark = "note"; title = "Узнала" + (e.n.about ? ": " + e.n.about : ""); tag = KIND[e.n.kind] || e.n.kind;
      body = h("div", null, e.n.title ? h("b", { className: "vn-note-t" }, e.n.title) : null, h("p", { className: "vn-think vn-clamp2" }, e.n.body));
    }
    const when = Array.isArray(at) ? hm(at[0]) + "–" + hm(at[1]) : hm(at);
    return h("li", { className: "vn-ev" },
      h("span", { className: "vn-mark" }, h(Icon, { name: mark, size: 16 })),
      h("div", { className: "vn-ev-main" },
        h("div", { className: "vn-ev-head" }, h("b", null, title), sub ? h("span", { className: "vn-ev-sub" }, sub) : null,
          tag ? h("span", { className: "vn-tag" + tagCls }, tag) : null,
          h("time", { title: new Date(e.at * 1000).toLocaleString("ru-RU") }, when)),
        body));
  }

  function Feed(props) {
    const [filter, setFilter] = useState("all");
    const [shown, setShown] = useState(20);
    const th = props.thoughts;
    const events = buildEvents(props.blocks, th, filter, props.skipId);
    const visible = events.slice(0, shown);
    const canMore = events.length > shown || filter !== "learn" && filter !== "work" && th.next;
    const nodes = [];
    let lastDay = "";
    visible.forEach(function (e) {
      const key = dayKey(e.at);
      if (key !== lastDay) { lastDay = key; nodes.push(h("li", { key: "day" + key, className: "vn-daysep" }, dayName(e.at))); }
      nodes.push(h(Event, { key: e.key, e: e }));
    });
    return h("section", { className: "vn-feed vn-p-feed" },
      h("div", { className: "vn-feed-head" },
        h("h3", null, "Что она делала"),
        h(Chips, { label: "Что показывать", value: filter, items: FILTERS, onPick: function (v) { setFilter(v); setShown(20); } })),
      th.error ? h(ErrorBanner, { text: th.error, retry: th.reload }) : null,
      nodes.length ? h("ol", { className: "vn-timeline" }, nodes)
        : h(Empty, { text: th.loaded ? ("Здесь пока пусто") : "Загружаю…" }),
      canMore ? h("button", { className: "vn-btn vn-page", onClick: function () {
        if (events.length > shown) setShown(shown + 20); else { th.more(); setShown(shown + 20); }
      } }, "Показать раньше") : null);
  }

  // ---------------------------------------------------------------- memory: like an Obsidian vault
  // Left: her notes and two special places, what is always in mind and the
  // facts. Right: the open note; [[links]] open the next one, backlinks below.
  const MIND = "\u0000mind", FACTS = "\u0000facts", PEOPLE = "\u0000people";
  function inline(text, open, keyBase, has) {
    const out = [], re = /\[\[([^\]|]+)(?:\|([^\]]+))?\]\]|`([^`]+)`|\*\*([^*]+)\*\*/g;
    let last = 0, m, i = 0;
    while ((m = re.exec(text))) {
      if (m.index > last) out.push(text.slice(last, m.index));
      const k = keyBase + "-" + i++;
      if (m[1]) {
        const target = m[1].split("#")[0].trim();
        const missing = has && !has(target);
        out.push(h("a", { key: k, href: "#", className: "vn-wikilink" + (missing ? " vn-missing" : ""), title: missing ? "Такой заметки пока нет" : null, onClick: function (e) { e.preventDefault(); open(target); } }, m[2] || m[1]));
      } else if (m[3]) out.push(h("code", { key: k }, m[3]));
      else out.push(h("b", { key: k }, m[4]));
      last = re.lastIndex;
    }
    if (last < text.length) out.push(text.slice(last));
    return out;
  }
  // A small Markdown reader: headings, lists, quotes, code, paragraphs.
  function Markdown(props) {
    const lines = (props.text || "").replace(/^---\n[\s\S]*?\n---\n/, "").split("\n");
    const blocks = [];
    let list = null, para = [], code = null;
    function flush() {
      if (para.length) { blocks.push(h("p", { key: blocks.length }, inline(para.join(" "), props.open, "p" + blocks.length, props.has))); para = []; }
      if (list) { blocks.push(h("ul", { key: blocks.length }, list)); list = null; }
    }
    lines.forEach(function (line, n) {
      if (code !== null) {
        if (/^```/.test(line)) { blocks.push(h("pre", { key: blocks.length }, code.join("\n"))); code = null; } else code.push(line);
        return;
      }
      if (/^```/.test(line)) { flush(); code = []; return; }
      const head = /^(#{1,4})\s+(.*)$/.exec(line), item = /^\s*[-*+]\s+(.*)$/.exec(line) || /^\s*\d+[.)]\s+(.*)$/.exec(line);
      if (head) { flush(); blocks.push(h("h" + Math.min(head[1].length + 1, 5), { key: blocks.length }, inline(head[2], props.open, "h" + n, props.has))); }
      else if (item) { if (para.length) flush(); list = list || []; list.push(h("li", { key: n }, inline(item[1], props.open, "l" + n, props.has))); }
      else if (/^>\s?/.test(line)) { flush(); blocks.push(h("blockquote", { key: blocks.length }, inline(line.replace(/^>\s?/, ""), props.open, "q" + n, props.has))); }
      else if (!line.trim() || line.trim() === "§") { flush(); if (line.trim() === "§") blocks.push(h("hr", { key: blocks.length })); }
      else { if (list) flush(); para.push(line.trim()); }
    });
    if (code !== null) blocks.push(h("pre", { key: blocks.length }, code.join("\n")));
    flush();
    return h("div", { className: "vn-md" }, blocks);
  }
  function useMemory() {
    const [state, setState] = useState({});
    const load = useCallback(function () {
      SDK.fetchJSON(API + "/memory").then(function (d) { setState({ data: d }); })
        .catch(function (e) { setState(function (o) { return { data: o.data, error: failText(e) }; }); });
    }, []);
    useEffect(function () { load(); const t = setInterval(load, 60000); return function () { clearInterval(t); }; }, [load]);
    return Object.assign({ reload: load }, state);
  }
  function useNote(name, stamp) {
    const [state, setState] = useState({});
    useEffect(function () {
      if (!name || name[0] === "\u0000") { setState({}); return; }
      let live = true;
      setState(function (o) { return o.name === name ? o : { name: name, loading: true }; });
      SDK.fetchJSON(API + "/note?name=" + encodeURIComponent(name))
        .then(function (d) { if (live) setState({ name: name, data: d }); })
        .catch(function (e) { if (live) setState({ name: name, error: failText(e) }); });
      return function () { live = false; };
    }, [name, stamp]);
    return state;
  }
  function NoteView(props) {
    const n = useNote(props.name, props.stamp);
    if (n.error) return h(Empty, { text: "Такой заметки нет: «" + props.name + "»" });
    if (!n.data) return h(Skeleton);
    return h("article", { className: "vn-note" },
      h("h1", null, n.data.name.split("/").pop()),
      props.stamp ? h("p", { className: "vn-note-lead" }, "Изменена " + ago(props.stamp)) : null,
      h(Markdown, { text: n.data.text.replace(/^#\s+.*\n/, ""), open: props.open, has: props.has }),
      n.data.backlinks.length ? h("footer", { className: "vn-backlinks" }, h("h4", null, "Ссылаются сюда"),
        h("ul", null, n.data.backlinks.map(function (b) {
          return h("li", { key: b }, h("a", { href: "#", className: "vn-wikilink", onClick: function (e) { e.preventDefault(); props.open(b); } }, b));
        }))) : null);
  }
  // One half of her head: how full it is against the Hermes limit, then each entry.
  function HeadPart(props) {
    const entries = props.text.split(/\n\s*§\s*\n/).map(function (s) { return s.trim(); }).filter(Boolean);
    const used = props.text.trim().length, share = props.limit ? used / props.limit : 0;
    return h("section", { className: "vn-head-part" },
      h("h2", null, props.title),
      h("div", { className: "vn-meter" + (share > 0.9 ? " vn-full" : ""), role: "meter", "aria-valuenow": used, "aria-valuemax": props.limit,
        "aria-label": props.title + ": занято" },
        h("i", { style: { width: Math.min(100, Math.round(share * 100)) + "%" } })),
      h("p", { className: "vn-fact-meta" }, num(used), " из ", num(props.limit), " знаков · ",
        entries.length, " " + plural(entries.length, "запись", "записи", "записей")),
      entries.length ? h("ul", { className: "vn-entries" }, entries.map(function (e, i) {
        return h("li", { key: i }, h(Markdown, { text: e, open: props.open }));
      })) : h(Empty, { text: "Пусто" }));
  }
  function MindView(props) {
    const limits = props.data.limits || {};
    return h("article", { className: "vn-note" },
      h("h1", null, "Всегда в мыслях"),
      h("p", { className: "vn-note-lead" }, "Это у неё перед глазами в каждом разговоре. Места мало, как у человека: что не влезает, она уносит в записную книжку и факты."),
      h(HeadPart, { title: "О себе и мире", text: props.data.mind, limit: limits.mind, open: props.open }),
      h(HeadPart, { title: "О тебе", text: props.data.user, limit: limits.user, open: props.open }));
  }
  function FactsView(props) {
    const facts = props.data.facts || [];
    return h("article", { className: "vn-note" },
      h("h1", null, "Факты"),
      h("p", { className: "vn-note-lead" }, "Всплывают сами, когда разговор их задевает. Всего ",
        num(props.data.fact_count), " " + plural(props.data.fact_count, "факт", "факта", "фактов"),
        props.data.fact_count > facts.length ? ", здесь последние " + facts.length : "", "."),
      facts.length ? h("ul", { className: "vn-facts" }, facts.map(function (f) {
        return h("li", { key: f.id }, h("span", null, f.content),
          h("span", { className: "vn-fact-meta" }, h("span", { className: "vn-tag" }, f.category), " ", f.updated_at ? whenLabel(toSec(f.updated_at)) : ""));
      })) : h(Empty, { text: "Фактов пока нет" }));
  }
  function PeopleView(props) {
    const people = props.data.people || [];
    return h("article", { className: "vn-note" },
      h("h1", null, "Люди"),
      h("p", { className: "vn-note-lead" }, "Как она видит знакомых: портрет её словами и то, что ей запомнилось. Это всплывает у неё, когда человек в разговоре."),
      people.length ? people.map(function (p) {
        return h("section", { key: p.id, className: "vn-person" },
          h("h2", null, p.name, p.aliases.length ? h("small", null, " · " + p.aliases.join(", ")) : null),
          p.portrait ? h("p", null, p.portrait) : h("p", { className: "vn-fact-meta" }, "Портрета пока нет"),
          p.notes.length ? h("ul", { className: "vn-facts" }, p.notes.map(function (n) {
            return h("li", { key: n.id }, h("span", null, n.body),
              h("span", { className: "vn-fact-meta" }, h("span", { className: "vn-tag" }, KIND[n.kind] || n.kind), " ", whenLabel(toSec(n.created_at))));
          })) : null);
      }) : h(Empty, { text: "Она пока ни о ком не помнит" }));
  }
  // Search by name and text on the server, a moment after typing stops.
  function useSearch(query) {
    const [state, setState] = useState({ q: "", found: [] });
    useEffect(function () {
      const q = query.trim();
      if (!q) { setState({ q: "", found: [] }); return; }
      let live = true;
      const t = setTimeout(function () {
        SDK.fetchJSON(API + "/search?q=" + encodeURIComponent(q))
          .then(function (d) { if (live) setState({ q: q, found: d.found }); })
          .catch(function (e) { if (live) setState({ q: q, found: [], error: failText(e) }); });
      }, 250);
      return function () { live = false; clearTimeout(t); };
    }, [query]);
    return state;
  }
  const DIARY = /^Дневник\//;
  function MemoryPage() {
    const mem = useMemory();
    const [open, setOpen] = useState(MIND);
    const [query, setQuery] = useState("");
    const [allDays, setAllDays] = useState(false);
    const found = useSearch(query);
    const d = mem.data;
    if (!d) return mem.error ? h(ErrorBanner, { text: mem.error, retry: mem.reload }) : h(Skeleton);
    const names = {};
    d.notes.forEach(function (x) { names[x.name.toLowerCase()] = x.name; names[x.name.split("/").pop().toLowerCase()] = x.name; });
    // [[Name]] finds the note in any folder, the way Obsidian does
    const resolve = function (target) { return names[target.toLowerCase()] || target; };
    const has = function (target) { return !!names[target.toLowerCase()]; };
    const go = function (target) { setOpen(target[0] === "\u0000" ? target : resolve(target)); };
    function item(id, label, icon, extra, hint) {
      return h("li", { key: id }, h("button", { type: "button", className: "vn-file" + (id === open ? " vn-on" : ""), "aria-current": id === open,
        onClick: function () { setOpen(id); } }, h(Icon, { name: icon, size: 16 }),
        h("span", null, label, hint ? h("em", { className: "vn-file-hint" }, hint) : null), extra ? h("small", null, extra) : null));
    }
    const days = d.notes.filter(function (x) { return DIARY.test(x.name); }).sort(function (a, b) { return a.name < b.name ? 1 : -1; });
    const shownDays = allDays ? days : days.slice(0, 5);
    let lastDir = "";
    const files = [];
    d.notes.filter(function (x) { return !DIARY.test(x.name); })
      .sort(function (a, b) { return (a.name.indexOf("/") >= 0) - (b.name.indexOf("/") >= 0) || a.name.localeCompare(b.name, "ru"); })
      .forEach(function (x) {
        const parts = x.name.split("/"), dir = parts.slice(0, -1).join("/");
        if (dir !== lastDir) { lastDir = dir; files.push(h("li", { key: "dir" + dir, className: "vn-dir vn-dir-sub" }, dir)); }
        files.push(item(x.name, parts[parts.length - 1], "note", ago(x.at)));
      });
    const searching = query.trim() !== "";
    let view;
    if (open === MIND) view = h(MindView, { data: d, open: go });
    else if (open === FACTS) view = h(FactsView, { data: d });
    else if (open === PEOPLE) view = h(PeopleView, { data: d });
    else view = h(NoteView, { name: open, stamp: (d.notes.find(function (x) { return x.name === open; }) || {}).at, open: go, has: has });
    return h("div", { className: "vn-vault" },
      h("aside", { className: "vn-files", "aria-label": "Память" },
        h("input", { className: "vn-search", type: "search", placeholder: "Поиск по заметкам и тексту", value: query, "aria-label": "Поиск по заметкам",
          onChange: function (e) { setQuery(e.target.value); } }),
        searching ? h("ul", { className: "vn-found" }, found.found.length ? found.found.map(function (x) {
          return h("li", { key: x.name }, h("button", { type: "button", className: "vn-file vn-file-found" + (x.name === open ? " vn-on" : ""),
            onClick: function () { setOpen(x.name); } }, h("b", null, x.name.split("/").pop()), x.snippet ? h("span", null, x.snippet) : null));
        }) : h(Empty, { text: found.q === query.trim() ? "Ничего не нашлось" : "Ищу…" })) : null,
        searching ? null : h("div", { className: "vn-dir" }, "В голове"),
        searching ? null : h("ul", null, item(MIND, "Всегда в мыслях", "thought"), item(PEOPLE, "Люди", "person", num((d.people || []).length)),
          item(FACTS, "Факты", "check", num(d.fact_count))),
        searching || !days.length ? null : h("div", { className: "vn-dir" }, "Дневник"),
        searching || !days.length ? null : h("ul", null, shownDays.map(function (x) {
          const day = x.name.split("/").pop();
          return item(x.name, dayName(toSec(day + " 12:00")), "note");
        }), days.length > 5 ? h("li", { key: "more" }, h("button", { className: "vn-link vn-more", onClick: function () { setAllDays(!allDays); } },
          allDays ? "Свернуть" : "Все дни, " + days.length)) : null),
        searching ? null : h("div", { className: "vn-dir" }, "Записная книжка"),
        searching ? null : files.length ? h("ul", null, files) : h(Empty, { text: "Записная книжка пока пуста" })),
      h("div", { className: "vn-pane" }, view));
  }

  // ---------------------------------------------------------------- page
  const PAGES = [{ id: "now", label: "Сейчас" }, { id: "memory", label: "Память" }];
  const VIEWS = [{ id: "feed", label: "Лента" }, { id: "next", label: "Впереди" }, { id: "nums", label: "Цифры" }];
  function Skeleton() {
    return h("div", { className: "vn-skel", "aria-busy": "true", "aria-label": "Загружаю" }, h("i"), h("i"), h("i"));
  }
  function VanessaPage() {
    const [view, setView] = useState("feed");
    const [page, setPage] = useState("now");
    const blocks = useBlocks(), thoughts = useThoughts("", true);
    const b = {}, errors = [];
    ["silence", "plans", "growth", "stats"].forEach(function (k) {
      const s = blocks.state[k] || {};
      if (s.data) b[k] = s.data;
      if (s.error) errors.push(s.error);
    });
    const group = groupThoughts(thoughts.items)[0];
    const skipId = group ? group.steps[0].id : null;
    return h("div", { className: "vn-root", ref: tone, "data-view": view },
      h("header", { className: "vn-head" },
        h("h2", null, "Ванесса"),
        h("p", null, page === "memory" ? "Что она помнит: в голове, факты, люди и её записная книжка" : "Что она думает и делает сейчас, а потом всё, что было"),
        h(Chips, { label: "Страница", value: page, onPick: setPage, items: PAGES })),
      page === "memory" ? h(MemoryPage) : null,
      page === "memory" ? null : errors.length ? h(ErrorBanner, { text: errors[0], retry: blocks.reload }) : null,
      page === "memory" ? null : h("div", { className: "vn-layout" },
        h("div", { className: "vn-left" },
          h(Now, { group: group, stats: b.stats, plans: b.plans, loaded: thoughts.loaded }),
          h("nav", { className: "vn-views", role: "tablist", "aria-label": "Раздел" }, VIEWS.map(function (v) {
            return h("button", { key: v.id, role: "tab", type: "button", "aria-selected": v.id === view, className: "vn-view" + (v.id === view ? " vn-on" : ""),
              onClick: function () { setView(v.id); } }, v.label);
          })),
          h(Feed, { blocks: b, thoughts: thoughts, skipId: skipId })),
        h("div", { className: "vn-right" },
          b.silence || b.stats ? h(Pulse, { silence: b.silence, stats: b.stats }) : h(Skeleton),
          b.plans ? h(Ahead, { plans: b.plans }) : null,
          b.silence ? h(Quiet, { silence: b.silence }) : null,
          b.stats ? h(Work, { stats: b.stats }) : null,
          b.growth ? h(Knows, { growth: b.growth }) : null)));
  }

  window.__HERMES_PLUGINS__.register("vanessa", VanessaPage);
})();
