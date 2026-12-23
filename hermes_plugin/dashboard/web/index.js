(function () {
  "use strict";
  // Vanessa tab for the Hermes dashboard: plain JS against the host plugin SDK.
  // Built from the dashboard's own components (Card, Tabs, Badge, Button,
  // Input), so it looks like every other page. Two pages: Now (what she is
  // doing, one feed of everything she did, numbers, what is ahead) and Memory.
  const SDK = window.__HERMES_PLUGIN_SDK__;
  if (!SDK || !window.__HERMES_PLUGINS__) return;
  const React = SDK.React;
  const h = React.createElement;
  const { useState, useEffect, useCallback } = SDK.hooks;
  const C = SDK.components;
  const API = "/api/plugins/vanessa";
  const DAYS = 14;
  const LOCALE = "en-GB";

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
  function hm(sec) { return new Date(sec * 1000).toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" }); }
  function dayName(sec) {
    const now = Date.now() / 1000, key = dayKey(sec);
    if (key === dayKey(now)) return "Today";
    if (key === dayKey(now - 86400)) return "Yesterday";
    if (key === dayKey(now + 86400)) return "Tomorrow";
    return new Date(sec * 1000).toLocaleDateString(LOCALE, { day: "numeric", month: "long" });
  }
  function whenLabel(sec) {
    if (!sec) return "when the time comes";
    const key = dayKey(sec), now = Date.now() / 1000;
    if (key === dayKey(now)) return hm(sec);
    if (key === dayKey(now + 86400)) return "tomorrow " + hm(sec);
    return new Date(sec * 1000).toLocaleDateString(LOCALE, { day: "numeric", month: "short" }) + ", " + hm(sec);
  }
  function ago(sec) {
    const s = Math.round(Date.now() / 1000 - sec);
    if (s < 60) return "just now";
    if (s < 3600) return Math.round(s / 60) + " min ago";
    if (s < 86400) return Math.round(s / 3600) + " h ago";
    return Math.round(s / 86400) + " d ago";
  }
  const num = function (n) { return (n || 0).toLocaleString("en-US"); };
  const compact = function (n) {
    return n >= 10000 ? new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 }).format(n) : num(n);
  };
  const plural = function (n, one, many) { return n === 1 ? one : many; };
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

  // ---------------------------------------------------------------- data
  const SOURCE = { telegram: "chat", cron: "on her own", api_server: "API", subagent: "helper", oneshot: "one-off", tui: "terminal" };
  const sourceName = function (s) { return SOURCE[s] || s; };
  const KIND = { moment: "moment", event: "event", fact: "fact", glossary: "word", quote: "quote", recommendation: "advice" };
  const INITIATIVE = { free_time: "free time" };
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
  const JOBS = [[/^vanessa-free-time/, "Free time"], [/^vanessa-task-/, "Her own task"], [/^vanessa-sleep|night/i, "Night"]];
  function runTitle(g) {
    if (g.source === "telegram") return "Conversation";
    const t = cleanTitle(g.title), hit = JOBS.find(function (j) { return j[0].test(t); });
    return hit ? hit[1] : t.replace(/^vanessa-/, "") || sourceName(g.source);
  }
  const SILENT_RE = /^\s*\[SILENT\]\s*$/;

  // ---------------------------------------------------------------- small parts, all on host components
  function Empty(props) { return h("p", { className: "vn-empty" }, props.text); }
  function Panel(props) {
    return h(C.Card, { className: "vn-card " + (props.cls || "") },
      props.title ? h(C.CardHeader, { className: "vn-card-head" }, h(C.CardTitle, null, props.title), props.extra || null) : null,
      h(C.CardContent, { className: props.bodyCls || "" }, props.children));
  }
  function ErrorBanner(props) {
    return h(C.Card, { className: "vn-error", role: "alert" },
      h(C.CardContent, { className: "vn-error-body" },
        h(C.Badge, { tone: "destructive" }, "Error"),
        h("span", null, props.text),
        props.retry ? h(C.Button, { size: "sm", ghost: true, onClick: props.retry }, "Retry") : null));
  }
  function Tabs(props) {
    return h(C.TabsList, { className: "vn-tabs " + (props.cls || ""), role: "tablist", "aria-label": props.label }, props.items.map(function (c) {
      const on = c.id === props.value;
      return h(C.TabsTrigger, { key: c.id, value: c.id, active: on, role: "tab", "aria-selected": on, onClick: function () { props.onPick(c.id); } }, c.label);
    }));
  }
  function Said(props) { return h("div", { className: "vn-said" }, h(Icon, { name: "reply", size: 14 }), props.children); }

  // ---------------------------------------------------------------- now
  function Now(props) {
    const live = (props.stats && props.stats.now) || [], m = (props.plans && props.plans.marks) || {};
    const busy = live[0];
    return h(Panel, { cls: "vn-now" + (busy ? " vn-live" : ""), bodyCls: "vn-now-body" },
      h("span", { className: "vn-dot" }),
      h("strong", null, busy ? "Busy: " + sourceName(busy.source) : "Quiet"),
      h("span", { className: "vn-now-meta" }, busy
        ? (busy.doing || cleanTitle(busy.title) || "")
        : (m.free_time_next ? "Free time " + whenLabel(m.free_time_next) : "")));
  }

  // ---------------------------------------------------------------- numbers: tiles and chart
  const sumKey = function (rows, k) { return rows.reduce(function (a, r) { return a + (r[k] || 0); }, 0); };
  const METRICS = [
    { id: "talk", label: "Heard", key: "heard", from: "silence", fmt: num,
      series: [{ key: "heard", label: "heard", color: "var(--vn-heard)" }, { key: "said", label: "said", color: "var(--vn-said)" }] },
    { id: "cost", label: "Spend", key: "cost", from: "stats", fmt: function (v) { return "$" + v.toFixed(2); },
      series: [{ key: "cost", label: "spend", color: "var(--vn-said)" }] },
  ];
  function delta(rows, key) {
    const a = sumKey(rows.slice(0, rows.length >> 1), key), b = sumKey(rows.slice(rows.length >> 1), key);
    return a ? b / a : null;
  }
  // growth against the week before: a percent, or "xN" once it is more than tripled
  function deltaText(r) {
    if (r == null) return DAYS + " days";
    if (r >= 3) return "▲ ×" + r.toFixed(r >= 10 ? 0 : 1) + " in 7 days";
    const p = Math.round(100 * (r - 1));
    return (p >= 0 ? "▲ " : "▼ ") + Math.abs(p) + "% in 7 days";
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
    const m = METRICS.find(function (x) { return x.id === pick; });
    const data = { silence: fillDays((props.silence || {}).days, DAYS), stats: fillDays((props.stats || {}).days, DAYS) };
    const said = sumKey(data.silence, "said"), heard = sumKey(data.silence, "heard");
    return h(Panel, { title: "Last " + DAYS + " days", cls: "vn-p-nums" },
      h("div", { className: "vn-tiles", role: "group", "aria-label": "Metric" }, METRICS.map(function (t) {
        const d = delta(data[t.from], t.key), total = sumKey(data[t.from], t.key);
        return h("button", { key: t.id, type: "button", className: "vn-tile" + (t.id === pick ? " vn-on" : ""), "aria-pressed": t.id === pick,
          onClick: function () { setPick(t.id); } },
          h("span", { className: "vn-label" }, t.label),
          h("span", { className: "vn-tile-n" }, props[t.from] ? t.fmt(total) : "—"),
          h("span", { className: "vn-tile-d", title: d == null ? "" : "last 7 days against the 7 before" }, props[t.from] ? deltaText(d) : "did not load"));
      })),
      m.series.length > 1 ? h("div", { className: "vn-legend" }, m.series.map(function (s) {
        return h("span", { key: s.key }, h("i", { style: { background: s.color } }), s.label);
      }), h("span", { className: "vn-legend-note" }, heard ? "said " + Math.round(100 * said / heard) + "% of " + num(heard) : "")) : null,
      h(Columns, { rows: data[m.from], series: m.series, fmt: m.fmt }));
  }

  // ---------------------------------------------------------------- ahead
  function Ahead(props) {
    const d = props.plans, m = d.marks || {};
    const items = []
      .concat(m.free_time_next ? [{ at: m.free_time_next, kind: "Free time", text: "" }] : [])
      .concat(d.plans.map(function (p) { return { at: p.at, kind: "Plan", text: p.about }; }))
      .concat(d.posts.map(function (p) { return { at: p.next_run, kind: p.task ? "Task" : "Post", text: p.wish || p.text }; }))
      .concat(d.jobs.filter(function (j) { return !CHECK_RE.test(j.name); }).map(function (j) { return { at: toSec(j.next), kind: runTitle({ title: j.name }), text: "" }; }))
      .sort(function (a, b) { return (a.at || 9e12) - (b.at || 9e12); });
    return h(Panel, { title: "Ahead", cls: "vn-p-next" },
      items.length ? h("ul", { className: "vn-agenda" }, items.map(function (it, i) {
        return h("li", { key: i },
          h("time", null, whenLabel(it.at)),
          h("span", null, h("b", null, it.kind), it.text ? h("span", { className: "vn-clamp2" }, it.text) : null));
      })) : h(Empty, { text: "Nothing planned" }),
      d.unsaid.length ? h("div", { className: "vn-sub" },
        h("h4", { className: "vn-label" }, "Saved for later"),
        h("ul", { className: "vn-agenda" }, d.unsaid.map(function (x, i) { return h("li", { key: i }, h("time", null, ago(x.created_at)), h("span", { className: "vn-clamp2" }, x.text)); }))) : null);
  }

  function Knows(props) {
    const d = props.growth, notes = d.kinds.reduce(function (a, k) { return a + k.count; }, 0);
    return h(Panel, { title: "What she knows", cls: "vn-p-nums" },
      h("div", { className: "vn-pair" },
        h("div", null, h("b", null, num((d.people[0] || {}).count)), h("span", { className: "vn-label" }, "people")),
        h("div", null, h("b", null, num(notes)), h("span", { className: "vn-label" }, "notes"))));
  }

  // ---------------------------------------------------------------- feed
  const hers = function (c) { return /vanessa/i.test(c.author); };
  const RELEASE = { installed: ["ship", "checking", "outline"], confirmed: ["check", "works", "success"], "rolled back": ["back", "rolled back", "destructive"] };
  const FILTERS = [{ id: "all", label: "All" }, { id: "talk", label: "Talks" }, { id: "self", label: "On her own" }, { id: "work", label: "Versions" }, { id: "learn", label: "Learned" }];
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
  function buildEvents(blocks, thoughts, filter) {
    const out = [], gr = blocks.growth, s = blocks.silence, p = blocks.plans;
    const groups = groupThoughts(thoughts.items), rel = releases(gr, groups);
    groups.forEach(function (g) {
      if (CHECK_RE.test(cleanTitle(g.title))) return;
      out.push({ key: "t" + g.steps[0].id, kind: "thought", group: g.source === "telegram" ? "talk" : "self", at: g.steps[0].at, g: g });
    });
    Object.keys(rel).forEach(function (sha) { if (sha && rel[sha].commit) out.push({ key: "r" + sha, kind: "release", at: rel[sha].at, r: rel[sha] }); });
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
      long ? h("button", { className: "vn-link", onClick: function () { setFull(!full); } }, full ? "Less" : "More") : null);
  }
  // How she got there: every step, oldest first, folded by default.
  function Steps(props) {
    const [open, setOpen] = useState(false);
    const steps = props.steps.filter(function (t) { return (t.thought || "").trim() || t.said; }).slice().reverse();
    if (!steps.length) return null;
    return h("div", { className: "vn-run" },
      h("button", { className: "vn-link", "aria-expanded": open, onClick: function () { setOpen(!open); } },
        h(Icon, { name: "down", size: 12 }), (open ? "Hide thinking" : "Thinking") + ", " + steps.length + " " + plural(steps.length, "step", "steps")),
      open ? h("ol", { className: "vn-steps" }, steps.map(function (t, i) {
        const last = i === steps.length - 1;
        return h("li", { key: t.id }, h("time", null, hm(t.at)),
          h("div", null, (t.thought || "").trim() ? h(Clamp, { text: t.thought, max: 500 }) : null,
            t.said && !(last && props.hideLast) && !SILENT_RE.test(t.said) ? h(Said, null, h("span", null, t.said)) : null));
      })) : null);
  }
  // A chat turn or a run of her own: what started it, what she said, then the way there.
  function Run(props) {
    const g = props.g, first = g.steps[g.steps.length - 1];
    const answer = g.steps.find(function (t) { return t.said; });
    const quiet = !answer || SILENT_RE.test(answer.said);
    return h("div", null,
      g.source === "telegram" && first.heard ? h("p", { className: "vn-heard" }, first.heard) : null,
      quiet ? h("p", { className: "vn-think vn-quiet" }, g.source === "telegram" ? "Kept quiet" : "Said nothing")
        : h(Said, null, h(Clamp, { text: answer.said, cls: "vn-said-text", max: 420 })),
      h(Steps, { steps: g.steps, hideLast: true }));
  }
  const REASON = {
    look_failed: "her model did not answer",
    hers: "her own call", owner_only: "owner's private chat", addressing: "spoken to", classifier_no: "did not want to",
    prefilter_side_talk: "not talking to her", bot_depth: "bot: chain too long", bot_cooldown: "bot: pause", bot_hourly: "bot: enough for the hour",
  };
  const reasonName = function (r) { return REASON[r] || String(r || "").replace(/_/g, " "); };
  // What one feed entry shows: its mark, title, badge and body.
  function describe(e) {
    if (e.kind === "thought") {
      const g = e.g;
      return { mark: g.source === "telegram" ? "reply" : "thought", title: runTitle(g), body: h(Run, { g: g }) };
    }
    if (e.kind === "release") {
      const r = e.r, st = RELEASE[r.state] || ["ship", r.check ? "checked" : "", "outline"];
      return { mark: st[0], title: "New version", tag: st[1], tone: st[2], body: h("p", { className: "vn-think" }, r.commit.subject) };
    }
    if (e.kind === "decision") {
      const r = e.r;
      return { mark: r.replied ? "reply" : "silent", title: (r.who || "?") + " · " + r.chat, tag: r.replied ? "replied" : "quiet", tone: r.replied ? "success" : "outline",
        body: h("div", null, h("p", { className: "vn-think vn-clamp2" }, r.text), h("span", { className: "vn-meta" }, reasonName(r.reason))) };
    }
    if (e.kind === "initiative") {
      const x = e.x;
      return { mark: "flag", title: "Wrote first · " + x.chat, tag: x.landed == null ? INITIATIVE[x.kind] || x.kind : x.landed ? "answered" : "no answer",
        tone: x.landed ? "success" : "outline", body: x.text ? h(Said, null, x.text) : null };
    }
    if (e.kind === "commit") {
      return { mark: "code", title: e.own ? "Changed herself" : "Code", tag: e.own ? "her" : e.c.author.split(" ")[0], tone: e.own ? "success" : "outline",
        body: h("p", { className: "vn-think" }, e.c.subject) };
    }
    const n = e.n;
    return { mark: "note", title: "Learned" + (n.about ? ": " + n.about : ""), tag: KIND[n.kind] || n.kind, tone: "outline",
      body: h("div", null, n.title ? h("b", { className: "vn-note-t" }, n.title) : null, h("p", { className: "vn-think vn-clamp2" }, n.body)) };
  }
  function Event(props) {
    const e = props.e, d = describe(e);
    const start = e.kind === "thought" ? e.g.steps[e.g.steps.length - 1].at : e.at;
    const when = e.at - start > 90 ? hm(start) + "–" + hm(e.at) : hm(e.at);
    return h("li", { className: "vn-ev" },
      h("span", { className: "vn-mark" }, h(Icon, { name: d.mark, size: 14 })),
      h("div", { className: "vn-ev-main" },
        h("div", { className: "vn-ev-head" }, h("b", null, d.title),
          d.tag ? h(C.Badge, { tone: d.tone }, d.tag) : null,
          h("time", { title: new Date(e.at * 1000).toLocaleString(LOCALE) }, when)),
        d.body));
  }

  function Feed(props) {
    const [filter, setFilter] = useState("all");
    const [shown, setShown] = useState(20);
    const th = props.thoughts;
    const events = buildEvents(props.blocks, th, filter);
    const visible = events.slice(0, shown);
    const canMore = events.length > shown || filter !== "learn" && filter !== "work" && th.next;
    const nodes = [];
    let lastDay = "";
    visible.forEach(function (e) {
      const key = dayKey(e.at);
      if (key !== lastDay) { lastDay = key; nodes.push(h("li", { key: "day" + key, className: "vn-daysep vn-label" }, dayName(e.at))); }
      nodes.push(h(Event, { key: e.key, e: e }));
    });
    return h(Panel, { title: "Activity", cls: "vn-p-feed",
      extra: h(Tabs, { label: "Show", value: filter, items: FILTERS, onPick: function (v) { setFilter(v); setShown(20); } }) },
      th.error ? h(ErrorBanner, { text: th.error, retry: th.reload }) : null,
      nodes.length ? h("ol", { className: "vn-timeline" }, nodes)
        : h(Empty, { text: th.loaded ? "Nothing here yet" : "Loading…" }),
      canMore ? h("div", { className: "vn-page" }, h(C.Button, { size: "sm", outlined: true, onClick: function () {
        if (events.length > shown) setShown(shown + 20); else { th.more(); setShown(shown + 20); }
      } }, "Earlier")) : null);
  }

  // ---------------------------------------------------------------- memory: like an Obsidian vault
  // Left: her notes and three special places: what is always in mind, the
  // people she knows and the facts. Right: the open note; [[links]] open the
  // next one, backlinks below.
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
        out.push(h("a", { key: k, href: "#", className: "vn-wikilink" + (missing ? " vn-missing" : ""), title: missing ? "No such note yet" : null, onClick: function (e) { e.preventDefault(); open(target); } }, m[2] || m[1]));
      } else if (m[3]) out.push(h("code", { key: k }, m[3]));
      else out.push(h("b", { key: k }, m[4]));
      last = re.lastIndex;
    }
    if (last < text.length) out.push(text.slice(last));
    return out;
  }
  // A table: the header row, the |---| row, then the body rows.
  const SEPARATOR = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;
  function cells(line) {
    return line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(function (c) { return c.trim(); });
  }
  function Table(rows, key, props) {
    const row = function (cols, tag, r) {
      return h("tr", { key: r }, cols.map(function (c, i) { return h(tag, { key: i }, inline(c, props.open, key + "-" + r + "-" + i, props.has)); }));
    };
    return h("div", { key: key, className: "vn-table" }, h("table", null,
      h("thead", null, row(cells(rows[0]), "th", 0)),
      h("tbody", null, rows.slice(2).map(function (l, r) { return row(cells(l), "td", r + 1); }))));
  }
  // A small Markdown reader: headings, lists, quotes, code, tables, paragraphs.
  function Markdown(props) {
    const lines = (props.text || "").replace(/^---\n[\s\S]*?\n---\n/, "").split("\n");
    const blocks = [];
    let list = null, para = [], code = null, rows = null;
    function flush() {
      if (para.length) { blocks.push(h("p", { key: blocks.length }, inline(para.join(" "), props.open, "p" + blocks.length, props.has))); para = []; }
      if (list) { blocks.push(h("ul", { key: blocks.length }, list)); list = null; }
      if (rows) { blocks.push(Table(rows, blocks.length, props)); rows = null; }
    }
    lines.forEach(function (line, n) {
      if (code !== null) {
        if (/^```/.test(line)) { blocks.push(h("pre", { key: blocks.length }, code.join("\n"))); code = null; } else code.push(line);
        return;
      }
      if (/^```/.test(line)) { flush(); code = []; return; }
      if (rows && /^\s*\|/.test(line)) { rows.push(line); return; }
      if (/^\s*\|/.test(line) && SEPARATOR.test(lines[n + 1] || "")) { flush(); rows = [line]; return; }
      if (rows) flush();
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
    if (n.error) return h(Empty, { text: "No such note: " + props.name });
    if (!n.data) return h(Skeleton);
    return h("article", { className: "vn-note" },
      h("h1", null, n.data.name.split("/").pop()),
      props.stamp ? h("p", { className: "vn-meta vn-note-lead" }, "Changed " + ago(props.stamp)) : null,
      h(Markdown, { text: n.data.text.replace(/^#\s+.*\n/, ""), open: props.open, has: props.has }),
      n.data.backlinks.length ? h("footer", { className: "vn-backlinks" }, h("h4", { className: "vn-label" }, "Linked from"),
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
        "aria-label": props.title + ": used" },
        h("i", { style: { width: Math.min(100, Math.round(share * 100)) + "%" } })),
      h("p", { className: "vn-meta" }, num(used) + " of " + num(props.limit) + " characters · " + entries.length + " " + plural(entries.length, "entry", "entries")),
      entries.length ? h("ul", { className: "vn-entries" }, entries.map(function (e, i) {
        return h("li", { key: i }, h(Markdown, { text: e, open: props.open }));
      })) : h(Empty, { text: "Empty" }));
  }
  function MindView(props) {
    const limits = props.data.limits || {};
    return h("article", { className: "vn-note" },
      h("h1", null, "Always in mind"),
      h(HeadPart, { title: "Herself and the world", text: props.data.mind, limit: limits.mind, open: props.open }),
      h(HeadPart, { title: "You", text: props.data.user, limit: limits.user, open: props.open }));
  }
  function FactsView(props) {
    const facts = props.data.facts || [];
    return h("article", { className: "vn-note" },
      h("h1", null, "Facts"),
      props.data.fact_count > facts.length ? h("p", { className: "vn-meta vn-note-lead" }, "Latest " + facts.length + " of " + num(props.data.fact_count)) : null,
      facts.length ? h("ul", { className: "vn-facts" }, facts.map(function (f) {
        return h("li", { key: f.id }, h("span", null, f.content),
          h("span", { className: "vn-meta" }, h(C.Badge, { tone: "outline" }, f.category), " ", f.updated_at ? whenLabel(toSec(f.updated_at)) : ""));
      })) : h(Empty, { text: "No facts yet" }));
  }
  function PeopleView(props) {
    const people = props.data.people || [];
    return h("article", { className: "vn-note" },
      h("h1", null, "People"),
      people.length ? people.map(function (p) {
        return h("section", { key: p.id, className: "vn-person" },
          h("h2", null, p.name, p.aliases.length ? h("small", null, " · " + p.aliases.join(", ")) : null),
          p.portrait ? h("p", null, p.portrait) : h("p", { className: "vn-meta" }, "No portrait yet"),
          p.notes.length ? h("ul", { className: "vn-facts" }, p.notes.map(function (n) {
            return h("li", { key: n.id }, h("span", null, n.body));
          })) : null);
      }) : h(Empty, { text: "She does not remember anyone yet" }));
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
  // her diary folder: she names it herself, in her own language
  const DIARY = /^Diary\//;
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
    function item(id, label, icon, extra) {
      return h("li", { key: id }, h("button", { type: "button", className: "vn-file" + (id === open ? " vn-on" : ""), "aria-current": id === open,
        onClick: function () { setOpen(id); } }, h(Icon, { name: icon, size: 14 }),
        h("span", null, label), extra ? h("small", null, extra) : null));
    }
    const days = d.notes.filter(function (x) { return DIARY.test(x.name); }).sort(function (a, b) { return a.name < b.name ? 1 : -1; });
    const shownDays = allDays ? days : days.slice(0, 5);
    let lastDir = "";
    const files = [];
    d.notes.filter(function (x) { return !DIARY.test(x.name); })
      .sort(function (a, b) { return (a.name.indexOf("/") >= 0) - (b.name.indexOf("/") >= 0) || a.name.localeCompare(b.name); })
      .forEach(function (x) {
        const parts = x.name.split("/"), dir = parts.slice(0, -1).join("/");
        if (dir !== lastDir) { lastDir = dir; files.push(h("li", { key: "dir" + dir, className: "vn-dir-sub vn-meta" }, dir)); }
        files.push(item(x.name, parts[parts.length - 1], "note", ago(x.at)));
      });
    const searching = query.trim() !== "";
    let view;
    if (open === MIND) view = h(MindView, { data: d, open: go });
    else if (open === FACTS) view = h(FactsView, { data: d });
    else if (open === PEOPLE) view = h(PeopleView, { data: d });
    else view = h(NoteView, { name: open, stamp: (d.notes.find(function (x) { return x.name === open; }) || {}).at, open: go, has: has });
    const section = function (title, body) { return [h("div", { key: "t" + title, className: "vn-dir vn-label" }, title), body]; };
    return h("div", { className: "vn-vault" },
      h(C.Card, { className: "vn-files" }, h(C.CardContent, { className: "vn-files-body" },
        h(C.Input, { type: "search", placeholder: "Search notes", value: query, "aria-label": "Search notes",
          onChange: function (e) { setQuery(e.target.value); } }),
        searching ? h("ul", { className: "vn-found" }, found.found.length ? found.found.map(function (x) {
          return h("li", { key: x.name }, h("button", { type: "button", className: "vn-file vn-file-found" + (x.name === open ? " vn-on" : ""),
            onClick: function () { setOpen(x.name); } }, h("b", null, x.name.split("/").pop()), x.snippet ? h("span", null, x.snippet) : null));
        }) : h(Empty, { text: found.q === query.trim() ? "Nothing found" : "Searching…" })) : null,
        searching ? null : section("In her head", h("ul", { key: "head" }, item(MIND, "Always in mind", "thought"),
          item(PEOPLE, "People", "person", num((d.people || []).length)), item(FACTS, "Facts", "check", num(d.fact_count)))),
        searching || !days.length ? null : section("Diary", h("ul", { key: "diary" }, shownDays.map(function (x) {
          return item(x.name, dayName(toSec(x.name.split("/").pop() + " 12:00")), "note");
        }), days.length > 5 ? h("li", { key: "more" }, h("button", { className: "vn-link vn-more", onClick: function () { setAllDays(!allDays); } },
          allDays ? "Fewer" : "All " + days.length + " days")) : null)),
        searching ? null : section("Notebook", files.length ? h("ul", { key: "files" }, files) : h(Empty, { key: "files", text: "Empty" })))),
      h(C.Card, { className: "vn-pane" }, h(C.CardContent, { className: "vn-pane-body" }, view)));
  }

  // ---------------------------------------------------------------- page
  const PAGES = [{ id: "now", label: "Now" }, { id: "memory", label: "Memory" }];
  const VIEWS = [{ id: "feed", label: "Activity" }, { id: "next", label: "Ahead" }, { id: "nums", label: "Numbers" }];
  function Skeleton() {
    return h("div", { className: "vn-skel", "aria-busy": "true", "aria-label": "Loading" }, h("i"), h("i"), h("i"));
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
    return h("div", { className: "vn-root", "data-view": view },
      h(Tabs, { label: "Page", value: page, onPick: setPage, items: PAGES, cls: "vn-pages" }),
      page === "memory" ? h(MemoryPage) : null,
      page === "memory" ? null : errors.length ? h(ErrorBanner, { text: errors[0], retry: blocks.reload }) : null,
      page === "memory" ? null : h("div", { className: "vn-layout" },
        h("div", { className: "vn-left" },
          h(Now, { stats: b.stats, plans: b.plans }),
          h(Tabs, { label: "Section", value: view, onPick: setView, items: VIEWS, cls: "vn-views" }),
          h(Feed, { blocks: b, thoughts: thoughts })),
        h("div", { className: "vn-right" },
          b.silence || b.stats ? h(Pulse, { silence: b.silence, stats: b.stats }) : h(Skeleton),
          b.plans ? h(Ahead, { plans: b.plans }) : null,
          b.growth ? h(Knows, { growth: b.growth }) : null)));
  }

  window.__HERMES_PLUGINS__.register("vanessa", VanessaPage);
})();
