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
  function useData(path, deps) {
    const [state, setState] = useState({ data: null, error: null });
    const load = useCallback(function () {
      SDK.fetchJSON(API + path)
        .then(function (data) { setState({ data: data, error: null }); })
        .catch(function (e) { setState({ data: null, error: String(e.message || e) }); });
    }, [path]);
    useEffect(function () {
      load();
      const t = setInterval(load, 30000);
      return function () { clearInterval(t); };
    }, deps || [path]);
    return state;
  }
  function Loading(props) {
    if (props.state.error) return h("div", { className: "vn-empty" }, "Не загрузилось: " + props.state.error);
    return h("div", { className: "vn-empty" }, "Загружаю…");
  }
  function Section(props) {
    return h("section", { className: "vn-section" },
      h("h3", null, props.title, props.hint ? h("span", { className: "vn-hint" }, props.hint) : null),
      props.children);
  }
  function Empty(props) { return h("div", { className: "vn-empty" }, props.text); }
  const SOURCE = { telegram: "чат", cron: "сама по себе", api_server: "API", subagent: "помощник", oneshot: "разовое" };

  // ---------------------------------------------------------------- charts
  // Grouped bars: one category per day, series in fixed order, hover title per bar.
  function Bars(props) {
    const rows = props.rows || [];
    if (!rows.length) return h(Empty, { text: "Пока нет данных" });
    const series = props.series;
    const max = Math.max(1, ...rows.flatMap(function (r) { return series.map(function (s) { return r[s.key] || 0; }); }));
    const W = 640, H = 160, pad = 18, band = (W - pad) / rows.length;
    const bw = Math.max(3, Math.min(18, (band - 6) / series.length - 2));
    return h("div", { className: "vn-chart" },
      h("div", { className: "vn-legend" }, series.map(function (s) {
        return h("span", { key: s.key }, h("i", { style: { background: s.color } }), s.label);
      })),
      h("svg", { viewBox: "0 0 " + W + " " + (H + 22), role: "img" },
        h("line", { x1: pad, x2: W, y1: H, y2: H, className: "vn-axis" }),
        rows.map(function (r, i) {
          const x0 = pad + i * band + (band - series.length * (bw + 2)) / 2;
          return h("g", { key: r.day || i },
            series.map(function (s, j) {
              const v = r[s.key] || 0, bh = Math.max(v ? 2 : 0, (v / max) * (H - 8));
              return h("rect", { key: s.key, x: x0 + j * (bw + 2), y: H - bh, width: bw, height: bh, rx: 3, fill: s.color },
                h("title", null, (r.day || "") + " · " + s.label + ": " + num(v)));
            }),
            (rows.length <= 16 || i % Math.ceil(rows.length / 12) === 0)
              ? h("text", { x: pad + i * band + band / 2, y: H + 16, className: "vn-tick" }, String(r.day || "").slice(5))
              : null);
        })));
  }
  // Horizontal bars for a ranked list, one hue.
  function Ranks(props) {
    const rows = props.rows || [];
    if (!rows.length) return h(Empty, { text: props.empty || "Пока нет данных" });
    const max = Math.max(1, ...rows.map(function (r) { return r.count; }));
    return h("div", { className: "vn-ranks" }, rows.map(function (r, i) {
      return h("div", { key: i, className: "vn-rank", title: r.label + ": " + num(r.count) },
        h("span", { className: "vn-rank-label" }, r.label),
        h("span", { className: "vn-rank-bar" }, h("i", { style: { width: (100 * r.count / max) + "%", background: r.color || "var(--vn-s1)" } })),
        h("span", { className: "vn-rank-n" }, num(r.count)));
    }));
  }
  function Tiles(props) {
    return h("div", { className: "vn-tiles" }, props.items.map(function (t) {
      return h("div", { key: t.label, className: "vn-tile" },
        h("div", { className: "vn-tile-n" }, t.value), h("div", { className: "vn-tile-l" }, t.label));
    }));
  }

  // ---------------------------------------------------------------- thoughts
  function Thought(props) {
    const t = props.t;
    const [open, setOpen] = useState(false);
    const long = t.thought.length > 420;
    return h("article", { className: "vn-thought" },
      h("header", null,
        h("span", { className: "vn-badge vn-src-" + t.source }, SOURCE[t.source] || t.source),
        h("span", { className: "vn-title" }, t.title),
        h("time", { title: when(t.at) }, ago(t.at))),
      t.heard && t.source !== "cron" ? h("div", { className: "vn-heard" }, "↳ ", t.heard.slice(0, 280)) : null,
      h("div", { className: "vn-think" + (open || !long ? "" : " vn-clamp") }, t.thought),
      long ? h("button", { className: "vn-more", onClick: function () { setOpen(!open); } }, open ? "свернуть" : "дальше") : null,
      t.tools.length ? h("div", { className: "vn-tools" }, t.tools.map(function (n, i) { return h("code", { key: i }, n); })) : null,
      t.said ? h("div", { className: "vn-said" }, t.said) : null);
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
      error ? h(Empty, { text: "Не загрузилось: " + error }) : null,
      items.length ? items.map(function (t) { return h(Thought, { key: t.id, t: t }); }) : h(Empty, { text: "Мыслей пока нет" }),
      next ? h("button", { className: "vn-more vn-page", onClick: function () { load(next); } }, "ещё раньше") : null);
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
        { label: "услышала за 14 дней", value: num(heard) },
        { label: "сказала сама", value: num(said) },
        { label: "доля слов", value: heard ? Math.round(100 * said / heard) + "%" : "—" },
      ] }),
      h(Section, { title: "По дням" }, h(Bars, { rows: d.days, series: [
        { key: "heard", label: "услышала", color: "var(--vn-s1)" },
        { key: "said", label: "сказала", color: "var(--vn-s2)" },
      ] })),
      h("div", { className: "vn-cols" },
        h(Section, { title: "Почему молчала", hint: "решения фильтра" },
          h(Ranks, { empty: "Причины начнут копиться с этой версии", rows: d.reasons.filter(function (r) { return !r.replied; }).map(function (r) { return { label: r.reason, count: r.count, color: "var(--vn-mute)" }; }) })),
        h(Section, { title: "Почему ответила" },
          h(Ranks, { empty: "Пока нет", rows: d.reasons.filter(function (r) { return r.replied; }).map(function (r) { return { label: r.reason, count: r.count, color: "var(--vn-s2)" }; }) }))),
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
      h(Section, { title: "Выкладки" }, d.deploys.length ? h("div", { className: "vn-list" }, d.deploys.slice(0, 30).map(function (x, i) {
        const cls = x.what === "confirmed" ? "vn-yes" : x.what === "rolled back" ? "vn-no" : "";
        const label = { installed: "поставила", confirmed: "проверила", "rolled back": "откатила" }[x.what];
        return h("div", { key: i, className: "vn-row" }, h("time", null, x.at.slice(5, 16)), h("span", { className: "vn-badge " + cls }, label), h("span", { className: "vn-text" }, x.detail));
      })) : h(Empty, { text: "Выкладок ещё не было" })),
      h("div", { className: "vn-cols" },
        h(Section, { title: "Код" }, commits(d.commits.slice(0, 20))),
        h(Section, { title: "Личность", hint: "persona.md" }, commits(d.persona))),
      h(Section, { title: "Что узнала" }, d.notes.length ? h("div", { className: "vn-list" }, d.notes.map(function (n, i) {
        return h("div", { key: i, className: "vn-row" }, h("time", null, when(n.created_at)), h("span", { className: "vn-badge" }, n.kind),
          h("span", { className: "vn-who" }, n.about || ""), h("span", { className: "vn-text" }, (n.title ? n.title + ": " : "") + n.body));
      })) : h(Empty, { text: "Пока ничего" })));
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
      h(Section, { title: "Обращения к модели по дням" }, h(Bars, { rows: d.days, series: [{ key: "calls", label: "обращения", color: "var(--vn-s1)" }] })),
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
    return h("div", { className: "vn-root" },
      h("header", { className: "vn-head" },
        h("div", null, h("h2", null, "Ванесса"), h("p", null, "что думает, когда молчит, что задумала и как меняется")),
        h("nav", { className: "vn-tabs" }, TABS.map(function (t) {
          return h("button", { key: t.id, className: "vn-tab" + (t.id === current.id ? " vn-on" : ""),
            onClick: function () { setTab(t.id); localStorage.setItem("vn-tab", t.id); } }, t.label);
        }))),
      h(current.view, { key: current.id }));
  }

  window.__HERMES_PLUGINS__.register("vanessa", VanessaPage);
})();
