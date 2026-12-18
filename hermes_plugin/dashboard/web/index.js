(function () {
  "use strict";
  // Vanessa tab for the Hermes dashboard: plain JS against the host plugin SDK.
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
  const h = React.createElement;
  const { useState, useEffect, useCallback } = SDK.hooks;
  const API = "/api/plugins/vanessa";

  // ---------------------------------------------------------------- helpers
  function when(sec) {
    if (!sec) return "—";
    const d = new Date(typeof sec === "number" ? sec * 1000 : sec);
    return d.toLocaleString("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  }
  function ago(sec) {
    const s = Math.round(Date.now() / 1000 - sec);
    if (s < 60) return "только что";
    if (s < 3600) return Math.round(s / 60) + " мин назад";
    if (s < 86400) return Math.round(s / 3600) + " ч назад";
    return Math.round(s / 86400) + " дн назад";
  }
  function num(n) { return (n || 0).toLocaleString("ru-RU"); }
  function plural(n, one, few, many) {
    const m10 = n % 10, m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return one;
    if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few;
    return many;
  }
  const ICONS = {
    alert: ["M12 8v5", "M12 16.5v.01", "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z"],
    down: ["M6 9l6 6l6-6"],
  };
  function Icon(props) {
    return h("svg", { className: "vn-icon", width: props.size || 16, height: props.size || 16, viewBox: "0 0 24 24", "aria-hidden": "true" },
      ICONS[props.name].map(function (d, i) { return h("path", { key: i, d: d }); }));
  }
  // dark host text means a dark theme: the tooltip and a few marks pick their tone from it
  function tone(el) {
    if (!el) return;
    const c = (getComputedStyle(el).color.match(/[\d.]+/g) || [236, 239, 244]).map(Number);
    el.setAttribute("data-tone", (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255 > 0.55 ? "dark" : "light");
  }
  function useData(path, deps) {
    const [state, setState] = useState({ data: null, error: null });
    const load = useCallback(function () {
      SDK.fetchJSON(API + path)
        .then(function (data) { setState({ data: data, error: null }); })
        .catch(function (e) { setState(function (old) { return { data: old.data, error: String(e.message || e) }; }); });
    }, [path]);
    useEffect(function () {
      load();
      const t = setInterval(load, 30000);
      return function () { clearInterval(t); };
    }, deps || [path]);
    return { data: state.data, error: state.error, reload: load };
  }
  function ErrorBanner(props) {
    return h("div", { className: "vn-state vn-error", role: "alert" },
      h(Icon, { name: "alert", size: 20 }),
      h("span", null, h("strong", null, "Не загрузилось. "), props.text),
      props.retry ? h("button", { className: "vn-btn", onClick: props.retry }, "Повторить") : null);
  }
  function Loading(props) {
    if (props.state.error) {
      return h(ErrorBanner, { text: props.state.error, retry: props.state.reload });
    }
    return h("div", { className: "vn-skel", "aria-busy": "true", "aria-label": "Загружаю" },
      h("div", { className: "vn-skel-row" }, [0, 1, 2].map(function (i) { return h("i", { key: i, className: "vn-skel-tile" }); })),
      h("i", { className: "vn-skel-block" }), h("i", { className: "vn-skel-block vn-short" }));
  }
  function Section(props) {
    return h("section", { className: "vn-section" },
      h("h3", null, props.title, props.hint ? h("span", { className: "vn-hint" }, props.hint) : null),
      props.children);
  }
  function Empty(props) {
    return h("div", { className: "vn-state vn-empty" + (props.big ? " vn-empty-lg" : "") },
      h("span", { className: "vn-empty-mark", "aria-hidden": "true" }), props.text);
  }
  // First N rows of a long list and a button for the rest.
  function Limited(props) {
    const shown = useState(props.step), n = shown[0], setN = shown[1];
    const rows = props.rows;
    return h("div", null, h("div", { className: "vn-list" }, rows.slice(0, n).map(props.render)),
      rows.length > n ? h("button", { className: "vn-btn vn-page", onClick: function () { setN(n + props.step); } },
        "Показать ещё", h("span", { className: "vn-count" }, "осталось " + (rows.length - n))) : null);
  }
  const SOURCE = { telegram: "чат", cron: "сама по себе", api_server: "API", subagent: "помощник", oneshot: "разовое" };

  // ---------------------------------------------------------------- charts
  // Grouped bars: one category per day, fixed series order, one y axis, hover tooltip per day.
  function topRounded(x, y, w, h0, r) {
    r = Math.min(r, w / 2, h0);
    return "M" + x + "," + (y + h0) + "V" + (y + r) + "Q" + x + "," + y + " " + (x + r) + "," + y +
      "H" + (x + w - r) + "Q" + (x + w) + "," + y + " " + (x + w) + "," + (y + r) + "V" + (y + h0) + "Z";
  }
  function niceMax(v) {
    const p = Math.pow(10, Math.floor(Math.log10(Math.max(1, v))));
    const m = [1, 2, 5, 10].find(function (k) { return k * p >= v; });
    return m * p;
  }
  function Bars(props) {
    const rows = props.rows || [];
    const hov = useState(null), hi = hov[0], setHi = hov[1];
    const tab = useState(false), asTable = tab[0], setTable = tab[1];
    if (!rows.length) return h(Empty, { text: "Пока нет данных" });
    const series = props.series;
    const top = niceMax(Math.max(1, ...rows.flatMap(function (r) { return series.map(function (s) { return r[s.key] || 0; }); })));
    const W = 720, H = 180, L = 36, band = (W - L) / rows.length, inner = Math.min(band - 8, series.length * 14 + (series.length - 1) * 2);
    const bw = (inner - (series.length - 1) * 2) / series.length;
    const col = hi == null ? null : rows[hi];
    const dayLabel = function (r) { return String(r.day || "").slice(5).replace("-", "."); };
    const last = rows.length - 1;
    return h("div", { className: "vn-chart" },
      h("div", { className: "vn-chart-bar" },
        series.length > 1 ? h("div", { className: "vn-legend" }, series.map(function (s) {
          return h("span", { key: s.key }, h("i", { style: { background: s.color } }), s.label);
        })) : h("span", null),
        h("button", { className: "vn-more vn-view", "aria-pressed": asTable, onClick: function () { setTable(!asTable); } }, asTable ? "График" : "Таблица")),
      asTable ? h("table", { className: "vn-table" },
        h("thead", null, h("tr", null, h("th", null, "День"), series.map(function (s) { return h("th", { key: s.key }, s.label); }))),
        h("tbody", null, rows.map(function (r, i) {
          return h("tr", { key: i }, h("td", null, dayLabel(r)), series.map(function (s) { return h("td", { key: s.key }, num(r[s.key])); }));
        }))) :
      h("div", { className: "vn-plot", onMouseLeave: function () { setHi(null); } },
        h("svg", { viewBox: "0 0 " + W + " " + (H + 24), role: "img", "aria-label": props.label || "график" },
          [0, 0.5, 1].map(function (f) {
            const y = H - f * (H - 8);
            return h("g", { key: f },
              h("line", { x1: L, x2: W, y1: y, y2: y, className: f ? "vn-grid" : "vn-axis" }),
              h("text", { x: L - 8, y: y + 4, className: "vn-tick vn-tick-y" }, num(Math.round(f * top))));
          }),
          rows.map(function (r, i) {
            const cx = L + i * band + band / 2, x0 = cx - inner / 2;
            return h("g", { key: r.day || i },
              h("rect", { x: L + i * band, y: 0, width: band, height: H, className: "vn-hit" + (hi === i ? " vn-hit-on" : ""), tabIndex: 0,
                "aria-label": dayLabel(r) + ": " + series.map(function (s) { return s.label + " " + num(r[s.key]); }).join(", "),
                onMouseEnter: function () { setHi(i); }, onFocus: function () { setHi(i); }, onBlur: function () { setHi(null); } }),
              series.map(function (s, j) {
                const v = r[s.key] || 0, bh = v ? Math.max(3, (v / top) * (H - 8)) : 0, bx = x0 + j * (bw + 2);
                return bh ? h("g", { key: s.key },
                  h("path", { d: topRounded(bx, H - bh, bw, bh, 4), fill: s.color, className: "vn-bar", opacity: hi == null || hi === i ? 1 : 0.55 }),
                  i === last ? h("text", { x: bx + bw / 2, y: H - bh - 5, className: "vn-val" }, num(v)) : null) : null;
              }),
              (rows.length <= 16 || i % Math.ceil(rows.length / 10) === 0)
                ? h("text", { x: cx, y: H + 18, className: "vn-tick" }, dayLabel(r)) : null);
          })),
        col ? h("div", { className: "vn-tip", style: { left: Math.min(88, Math.max(12, 100 * (L + hi * band + band / 2) / W)) + "%" } },
          h("b", null, dayLabel(col)),
          series.map(function (s) {
            return h("span", { key: s.key }, h("i", { style: { background: s.color } }), s.label, h("em", null, num(col[s.key])));
          })) : null));
  }
  // Horizontal bars for a ranked list, one hue, value in text.
  function Ranks(props) {
    const rows = props.rows || [];
    if (!rows.length) return h(Empty, { text: props.empty || "Пока нет данных" });
    const max = Math.max(1, ...rows.map(function (r) { return r.count; }));
    return h("div", { className: "vn-ranks" }, rows.map(function (r, i) {
      return h("div", { key: i, className: "vn-rank", title: r.label + ": " + num(r.count) },
        h("span", { className: "vn-rank-label" }, r.label),
        h("span", { className: "vn-rank-bar" }, h("i", { style: { width: Math.max(2, 100 * r.count / max) + "%", background: r.color || "var(--vn-said)" } })),
        h("span", { className: "vn-rank-n" }, num(r.count)));
    }));
  }
  function Tiles(props) {
    return h("div", { className: "vn-tiles" }, props.items.map(function (t) {
      return h("div", { key: t.label, className: "vn-tile" },
        h("div", { className: "vn-tile-l" }, t.label), h("div", { className: "vn-tile-n" }, t.value));
    }));
  }

  // ---------------------------------------------------------------- thoughts
  // Consecutive thoughts of one run (same source and title) fold into one card.
  // Chats stay separate: each message there is its own moment.
  function groupThoughts(items) {
    const out = [];
    items.forEach(function (t) {
      const g = out[out.length - 1];
      if (g && t.source !== "telegram" && g.source === t.source && g.title === t.title) g.steps.push(t);
      else out.push({ source: t.source, title: t.title, steps: [t] });
    });
    return out;
  }
  function Thought(props) {
    const g = props.g;
    const [open, setOpen] = useState(false);
    const [full, setFull] = useState(false);
    const said = function (t) { return (t.thought || "").trim(); };
    const spoken = g.steps.filter(function (t) { return said(t) || t.tools.length || t.said; });
    const lead = spoken[0] || g.steps[0];
    const rest = spoken.slice(1).reverse(); // oldest first, reads as a story
    const long = said(lead).length > 420;
    return h("article", { className: "vn-thought" },
      h("header", null,
        h("span", { className: "vn-badge vn-src-" + g.source }, SOURCE[g.source] || g.source),
        h("span", { className: "vn-title" }, g.title),
        h("time", { title: when(lead.at) }, ago(lead.at))),
      lead.heard && g.source !== "cron" ? h("blockquote", { className: "vn-heard" }, lead.heard.slice(0, 280)) : null,
      said(lead) ? h("div", { className: "vn-think" + (full || !long ? "" : " vn-clamp") }, lead.thought) : h("div", { className: "vn-think vn-quiet" }, "Без слов"),
      long ? h("button", { className: "vn-more", onClick: function () { setFull(!full); } }, full ? "Свернуть" : "Читать дальше") : null,
      lead.tools.length ? h("div", { className: "vn-tools" }, lead.tools.map(function (n, i) { return h("code", { key: i }, n); })) : null,
      lead.said ? h("div", { className: "vn-said" }, h("span", null, "Ответила"), lead.said) : null,
      rest.length ? h("button", { className: "vn-more", "aria-expanded": open, onClick: function () { setOpen(!open); } },
        open ? "Скрыть шаги" : "ещё " + rest.length + " " + plural(rest.length, "шаг", "шага", "шагов"), h(Icon, { name: "down" })) : null,
      open ? h("div", { className: "vn-steps" }, rest.map(function (t) {
        return h("div", { key: t.id, className: "vn-step" },
          h("time", { title: when(t.at) }, when(t.at)),
          said(t) ? h("div", { className: "vn-think" }, t.thought) : null,
          t.tools.length ? h("div", { className: "vn-tools" }, t.tools.map(function (n, i) { return h("code", { key: i }, n); })) : null,
          t.said ? h("div", { className: "vn-said" }, h("span", null, "Ответила"), t.said) : null);
      })) : null);
  }
  function Thoughts() {
    const [source, setSource] = useState("");
    const [items, setItems] = useState([]);
    const [next, setNext] = useState(null);
    const [sources, setSources] = useState([]);
    const [error, setError] = useState(null);
    const load = useCallback(function (before) {
      const q = "?limit=30&source=" + encodeURIComponent(source) + (before ? "&before=" + before : "");
      SDK.fetchJSON(API + "/thoughts" + q).then(function (d) {
        setItems(function (old) { return before ? old.concat(d.items) : d.items; });
        setNext(d.next); setSources(d.sources); setError(null);
      }).catch(function (e) { setError(String(e.message || e)); });
    }, [source]);
    useEffect(function () { load(null); const t = setInterval(function () { load(null); }, 30000); return function () { clearInterval(t); }; }, [source]);
    return h("div", null,
      h("div", { className: "vn-filters" },
        [{ source: "", sessions: null }].concat(sources).map(function (s) {
          return h("button", { key: s.source || "all", className: "vn-chip" + (s.source === source ? " vn-on" : ""), onClick: function () { setSource(s.source); } },
            s.source ? (SOURCE[s.source] || s.source) : "все");
        })),
      error ? h(ErrorBanner, { text: error, retry: function () { load(null); } }) : null,
      items.length ? groupThoughts(items).map(function (g) { return h(Thought, { key: g.steps[0].id, g: g }); }) : h(Empty, { big: true, text: "Мыслей пока нет. Они появятся, когда она о чём-то подумает" }),
      next ? h("button", { className: "vn-btn vn-page", onClick: function () { load(next); } }, "Показать раньше") : null);
  }

  // ---------------------------------------------------------------- silence
  function Silence() {
    const st = useData("/silence?days=14");
    if (!st.data) return h(Loading, { state: st });
    const d = st.data;
    const heard = d.days.reduce(function (a, r) { return a + (r.heard || 0); }, 0);
    const said = d.days.reduce(function (a, r) { return a + (r.said || 0); }, 0);
    return h("div", null,
      h(Tiles, { items: [
        { label: "Услышала за 14 дней", value: num(heard) },
        { label: "Сказала сама", value: num(said) },
        { label: "Доля её слов", value: heard ? Math.round(100 * said / heard) + "%" : "—" },
      ] }),
      h(Section, { title: "По дням" }, h(Bars, { rows: d.days, series: [
        { key: "heard", label: "услышала", color: "var(--vn-heard)" },
        { key: "said", label: "сказала", color: "var(--vn-said)" },
      ] })),
      h("div", { className: "vn-cols" },
        h(Section, { title: "Почему молчала", hint: "решения фильтра" },
          h(Ranks, { empty: "Причины начнут копиться с этой версии", rows: d.reasons.filter(function (r) { return !r.replied; }).map(function (r) { return { label: r.reason, count: r.count, color: "var(--vn-ink-4)" }; }) })),
        h(Section, { title: "Почему ответила" },
          h(Ranks, { empty: "Пока нет", rows: d.reasons.filter(function (r) { return r.replied; }).map(function (r) { return { label: r.reason, count: r.count, color: "var(--vn-said)" }; }) }))),
      h(Section, { title: "Чаты" }, h(Ranks, { rows: d.chats.map(function (c) { return { label: c.title || "?", count: (c.heard || 0) + (c.said || 0) }; }) })),
      h(Section, { title: "Последние решения" },
        d.recent.length ? h("div", { className: "vn-list" }, d.recent.map(function (r, i) {
          return h("div", { key: i, className: "vn-row" },
            h("span", { className: "vn-badge " + (r.replied ? "vn-yes" : "vn-no") }, r.replied ? "ответила" : "молчала"),
            h("span", { className: "vn-who" }, (r.who || "?") + " · " + r.chat),
            h("span", { className: "vn-text" }, r.text),
            h("code", null, r.reason),
            h("time", { title: when(r.at) }, ago(r.at)));
        })) : h(Empty, { text: "Причины начнут копиться с этой версии" })));
  }

  // ---------------------------------------------------------------- plans
  function Plans() {
    const st = useData("/plans");
    if (!st.data) return h(Loading, { state: st });
    const d = st.data, m = d.marks || {};
    const items = []
      .concat(d.plans.map(function (p) { return { at: p.at, kind: "задумка", text: p.about }; }))
      .concat(d.posts.map(function (p) { return { at: p.next_run, kind: p.task ? "задача" : "пост", text: p.wish || p.text, extra: p.cron }; }))
      .concat(d.jobs.map(function (j) { return { at: Date.parse(j.next) / 1000 || null, kind: "расписание", text: j.name, extra: j.schedule }; }))
      .sort(function (a, b) { return (a.at || 9e12) - (b.at || 9e12); });
    return h("div", null,
      h(Tiles, { items: [
        { label: "следующее свободное время", value: m.free_time_next ? when(m.free_time_next) : "—" },
        { label: "последний раз гуляла", value: m.free_time_started ? ago(m.free_time_started) : "—" },
        { label: "последняя ночь", value: m.sleep_night ? String(m.sleep_night).replace(/(\d{4})(\d\d)(\d\d)/, "$3.$2.$1") : "—" },
      ] }),
      h(Section, { title: "Впереди" }, items.length ? h("div", { className: "vn-list" }, items.map(function (it, i) {
        return h("div", { key: i, className: "vn-row" },
          h("time", null, when(it.at)), h("span", { className: "vn-badge" }, it.kind),
          h("span", { className: "vn-text" }, it.text), it.extra ? h("code", null, it.extra) : null);
      })) : h(Empty, { text: "Ничего не задумано" })),
      h("div", { className: "vn-cols" },
        h(Section, { title: "Что начинала сама" }, d.initiatives.length ? h("div", { className: "vn-list" }, d.initiatives.map(function (x, i) {
          return h("div", { key: i, className: "vn-row" }, h("time", null, when(x.sent_at)), h("span", { className: "vn-badge" }, x.kind),
            h("span", { className: "vn-text" }, x.landed == null ? "ждёт отклика" : x.landed ? "зашло" : "не зашло"));
        })) : h(Empty, { text: "Пока ничего" })),
        h(Section, { title: "Не сказала", hint: "оставила на потом" }, d.unsaid.length ? h("div", { className: "vn-list" }, d.unsaid.map(function (x, i) {
          return h("div", { key: i, className: "vn-row" }, h("time", null, when(x.created_at)), h("span", { className: "vn-text" }, x.text));
        })) : h(Empty, { text: "Всё сказала" }))));
  }

  // ---------------------------------------------------------------- growth
  function Growth() {
    const st = useData("/growth");
    if (!st.data) return h(Loading, { state: st });
    const d = st.data;
    const hers = function (c) { return /vanessa/i.test(c.author); };
    const commits = function (list) {
      return list.length ? h("div", { className: "vn-list" }, list.map(function (c) {
        return h("div", { key: c.sha, className: "vn-row" }, h("time", null, when(c.at)),
          h("span", { className: "vn-badge " + (hers(c) ? "vn-yes" : "") }, hers(c) ? "она" : c.author.split(" ")[0]),
          h("code", null, c.sha), h("span", { className: "vn-text" }, c.subject));
      })) : h(Empty, { text: "Пока нет" });
    };
    return h("div", null,
      h(Tiles, { items: [
        { label: "её коммитов из последних 40", value: d.commits.filter(hers).length },
        { label: "знакомых людей", value: num((d.people[0] || {}).count) },
        { label: "заметок о людях и мире", value: num(d.kinds.reduce(function (a, k) { return a + k.count; }, 0)) },
      ] }),
      h(Section, { title: "Выкладки" }, d.deploys.length ? h(Limited, { rows: d.deploys, step: 10, render: function (x, i) {
        const cls = x.what === "confirmed" ? "vn-yes" : x.what === "rolled back" ? "vn-no" : "";
        const label = { installed: "поставила", confirmed: "проверила", "rolled back": "откатила" }[x.what];
        return h("div", { key: i, className: "vn-row" }, h("time", null, x.at.slice(5, 16)), h("span", { className: "vn-badge " + cls }, label), h("span", { className: "vn-text" }, x.detail));
      } }) : h(Empty, { text: "Выкладок ещё не было" })),
      h("div", { className: "vn-cols" },
        h(Section, { title: "Код" }, commits(d.commits.slice(0, 20))),
        h(Section, { title: "Личность", hint: "persona.md" }, commits(d.persona))),
      h(Section, { title: "Что узнала" }, d.notes.length ? h(Limited, { rows: d.notes, step: 15, render: function (n, i) {
        return h("div", { key: i, className: "vn-row" }, h("time", null, when(n.created_at)), h("span", { className: "vn-badge" }, n.kind),
          h("span", { className: "vn-who" }, n.about || ""), h("span", { className: "vn-text" }, (n.title ? n.title + ": " : "") + n.body));
      } }) : h(Empty, { text: "Пока ничего" })));
  }

  // ---------------------------------------------------------------- work
  function Work() {
    const st = useData("/stats?days=14");
    if (!st.data) return h(Loading, { state: st });
    const d = st.data;
    const sum = function (k) { return d.days.reduce(function (a, r) { return a + (r[k] || 0); }, 0); };
    return h("div", null,
      d.now.length ? h(Section, { title: "Сейчас" }, h("div", { className: "vn-list" }, d.now.map(function (n, i) {
        return h("div", { key: i, className: "vn-row vn-live" }, h("span", { className: "vn-dot" }), h("span", { className: "vn-badge" }, SOURCE[n.source] || n.source),
          h("span", { className: "vn-text" }, (n.title || "") + (n.doing ? " — " + n.doing : "")), h("time", null, ago(n.at)));
      }))) : null,
      h(Tiles, { items: [
        { label: "обращений к модели", value: num(sum("calls")) },
        { label: "вызовов инструментов", value: num(sum("tools")) },
        { label: "токенов на мысли", value: num(sum("tokens_thought")) },
        { label: "потрачено, $", value: sum("cost").toFixed(2) },
      ] }),
      h(Section, { title: "Обращения к модели по дням" }, h(Bars, { rows: d.days, series: [{ key: "calls", label: "обращения", color: "var(--vn-said)" }] })),
      h("div", { className: "vn-cols" },
        h(Section, { title: "Откуда работа" }, h(Ranks, { rows: d.sources.map(function (s) { return { label: SOURCE[s.source] || s.source, count: s.calls || 0 }; }) })),
        h(Section, { title: "Инструменты" }, h(Ranks, { rows: d.tools.map(function (t) { return { label: t.tool, count: t.count }; }) }))));
  }

  // ---------------------------------------------------------------- page
  const TABS = [
    { id: "thoughts", label: "Мысли", view: Thoughts },
    { id: "silence", label: "Молчание и ответы", view: Silence },
    { id: "plans", label: "Планы", view: Plans },
    { id: "growth", label: "Рост", view: Growth },
    { id: "work", label: "Работа", view: Work },
  ];
  function VanessaPage() {
    const [tab, setTab] = useState(function () { return localStorage.getItem("vn-tab") || "thoughts"; });
    const current = TABS.find(function (t) { return t.id === tab; }) || TABS[0];
    return h("div", { className: "vn-root", ref: tone },
      h("header", { className: "vn-head" },
        h("div", null, h("h2", null, "Ванесса"), h("p", null, "Что думает, когда молчит, что задумала и как меняется")),
        h("nav", { className: "vn-tabs", role: "tablist" }, TABS.map(function (t) {
          return h("button", { key: t.id, role: "tab", "aria-selected": t.id === current.id, className: "vn-tab" + (t.id === current.id ? " vn-on" : ""),
            onClick: function () { setTab(t.id); localStorage.setItem("vn-tab", t.id); } }, t.label);
        }))),
      h("main", { className: "vn-body" }, h(current.view, { key: current.id })));
  }

  window.__HERMES_PLUGINS__.register("vanessa", VanessaPage);
})();
