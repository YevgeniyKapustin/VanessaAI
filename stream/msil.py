#!/usr/bin/env python3
"""Play Мсилераднока by hand: a browser that stays open between commands.

  msil.py start            open the game (menu), the browser keeps running
  msil.py look [--wait S]  wait until it is my choice, print the whole table and numbered options
  msil.py do N [N ...]     click option N, then print what has happened, the table and the options, in short
  msil.py info N           full text of the card/unit behind option N (or u<uid>)
  msil.py esc              back out of a chosen card/unit or a sheet
  msil.py shot             screenshot to /root/.local/share/msileradnoka/state/shot.png
  msil.py open LINK        open a room link of the game
  msil.py deck ...         see, choose or build the deck: msil_decks.py
  msil.py stream on|off    turn the stream on the owner's computer on or off
  msil.py say "TEXT" [EMOTION]  say it aloud on the stream (only while the stream is on)
  msil.py show EMOTION     show it on the stream without a word
                           love greeting delight irritation thinking embarrassment whynot tease weary
  msil.py stop             close the browser

While the stream is on, every command goes to the table on the stream by itself.

Inside browser_exec, at the table open there: msil.here(globals(), "look" | "do" | "info" | "esc", ...)
"""
import asyncio
import base64
import glob
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

import msil_decks

URL = "https://cow-studio.com/msileradnoka/"
BASE = "/root/.local/share/msileradnoka"
# Playwright lives in its own environment; only the browser process needs it.
PYTHON = BASE + "/venv/bin/python"
HOME = os.environ.get("MSIL_HOME", BASE + "/state")
SOCK = HOME + "/sock"
STREAM = 2580  # an ssh tunnel to the table on the owner's computer; nobody listens while there is no stream
LIMIT = 64 * 1024 * 1024
MOODS = ("love", "greeting", "delight", "irritation", "thinking", "embarrassment", "whynot", "tease", "weary")

READ_JS = r"""(() => {
  const T = e => (e ? e.innerText : '').replace(/\s+/g, ' ').trim();
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
  const overlay = q('#overlay.on'), picker = q('#picker.on'), stage = q('#stage.on');
  const me = q('#p0'), myTurn = !!(me && me.classList.contains('turn'));
  const out = { myTurn, mid: T(q('#mid')), round: T(q('.tb-medal b')), players: [], decks: [],
    board: [], hand: [], log: [], texts: {}, options: [], window: null };
  // The guest of a room plays side 1, but his own field is still the lower one. Rows are counted as on the cards.
  const own = q('#field0 [data-cell]'), my = own ? own.dataset.cell.split(':')[0] : '0';
  const place = at => { const [side, row, col] = at.split(':');
    return (side === my ? 'мой ряд ' : 'ряд соперника ') + (+row + 1) + (col == null ? '' : ', место ' + (+col + 1)); };
  const cards = Object.values((window.MSK || {}).CARDS || {});
  const explain = name => { const c = cards.find(c => c.name === name); if (c && c.text) out.texts[name] = `${name} ${'I'.repeat(c.lvl)} — ${c.text}`; };
  const clean = s => s.replace(/\s*\(клавиша[^)]*\)/g, '').replace(/\s*—\s*взять карту.*$/, '');
  for (const id of ['p1', 'p0']) {
    const p = q('#' + id); if (!p || !p.innerHTML) continue;
    const hand = p.querySelector('.p-hand'), first = p.querySelector('.first');
    out.players.push((id === 'p0' ? 'Я' : 'Соперник') + ': действий ' + p.querySelectorAll('.bolt.on').length
      + (hand ? ', карт в руке ' + T(hand.querySelector('span')) : '') + (first ? ', ходит первым' : ''));
  }
  for (const id of ['d1', 'd0']) {
    const ds = qa('#' + id + ' [data-deck], #' + id + ' [data-pile]'); if (!ds.length) continue;
    out.decks.push((id === 'd0' ? 'Мои колоды: ' : 'Колоды соперника: ')
      + ds.map(b => clean(b.title || '') + (b.dataset.deck ? ' ' + T(b.querySelector('b')) : '')).join(', '));
  }
  const unitText = u => {
    const n = T(u.querySelector('.u-name')), a = T(u.querySelector('.seal.atk')), h = T(u.querySelector('.seal.hp'));
    const marks = [...u.querySelectorAll('[title]')].map(x => x.title + (T(x) ? ' ' + T(x) : '')).join('; ');
    const cls = [...u.classList].filter(c => !/^(unit|f-.*|s[01])$/.test(c)).join(' ');
    return `${n} ${a}/${h}` + (cls ? ` [${cls}]` : '') + (marks ? ` (${marks})` : '');
  };
  for (const c of qa('[data-cell]')) {
    const [side, row, col] = c.dataset.cell.split(':'), u = c.querySelector('.unit');
    if (u) out.board.push({ side: side === my ? 0 : 1, row: +row + 1, col: +col + 1, text: unitText(u), uid: u.dataset.uid });
    if (u && side !== my) explain(T(u.querySelector('.u-name')));
  }
  for (const a of qa('[data-aura].has')) {
    const [side, row] = a.dataset.aura.split(':');
    out.board.push({ side: side === my ? 0 : 1, row: +row + 1, col: 0, text: 'Аура: ' + (T(a) || a.title) });
  }
  for (const h of qa('.hc')) {
    const name = T(h.querySelector('.c-name')), lv = T(h.querySelector('.c-lv')), sub = T(h.querySelector('.c-sub'));
    const a = T(h.querySelector('.seal.atk')), hp = T(h.querySelector('.seal.hp')), r = h.querySelector('.c-rng');
    const st = [...h.classList].filter(c => /playable|sel|mull|shown|dim|off/.test(c)).join(' ');
    out.hand.push({ key: h.dataset.hand, name, brief: `${name} ${lv}` + (a || hp ? ` ${a}/${hp}` : '') + (st ? ` [${st}]` : ''),
      text: `${name} ${lv} — ${sub}` + (a || hp ? ` — ${a}/${hp}` : '')
      + (r ? ` дальн. ${T(r)}` : '') + ` — ${T(h.querySelector('.c-text'))}` + (st ? ` [${st}]` : '') });
  }
  out.log = qa('#logList > *').map(e => e.textContent.replace(/\s+/g, ' ').trim()).filter(Boolean);
  for (const t of out.log) { const c = /^Противник [^«]*«([^»]+)»/.exec(t); if (c) explain(c[1]); }
  const opt = (sel, label) => out.options.push({ sel, label });
  if (overlay) {
    out.window = T(q('#sheet h1')) + ' — ' + T(q('#sheet')).slice(0, 400);
    for (const b of qa('#sheet button:not([disabled])')) {
      const k = b.dataset.o != null ? `[data-o="${b.dataset.o}"]` : b.dataset.esc != null ? '[data-esc]' : null;
      if (k) opt('#sheet ' + k, (b.classList.contains('on') || b.classList.contains('sel') ? '✓ ' : '') + T(b));
    }
  }
  if (picker) {
    out.window = T(q('#pickerSheet h1, #pickerSheet .st-title')) || 'Выбор';
    for (const b of qa('#pickerSheet [data-pick]')) opt(`#pickerSheet [data-pick="${b.dataset.pick}"]`, 'Выбрать: ' + T(b).slice(0, 200));
  }
  if (stage) for (const b of qa('#stage [data-btn]:not([disabled])')) opt(`#stage [data-btn="${b.dataset.btn}"]`, 'Кнопка: ' + T(b));
  for (const b of qa('#prompt [data-btn]:not([disabled])')) opt(`#prompt [data-btn="${b.dataset.btn}"]`, 'Кнопка: ' + T(b));
  for (const d of qa('#d0 [data-deck]')) if (d.querySelector('em')) opt(`[data-deck="${d.dataset.deck}"]`, 'Взять карту (1 действие): ' + clean(d.title));
  if (myTurn || stage) for (const h of qa('.hc')) if (/playable|sel/.test(h.className) || stage)
    opt(`[data-hand="${h.dataset.hand}"]`, (h.classList.contains('sel') ? 'Отменить/сыграть выбранную' : 'Карта') + ': ' + T(h.querySelector('.c-name')));
  for (const u of qa('.unit.can, .unit.cand, .unit.cand-atk, .unit.sel')) {
    const c = u.closest('[data-cell]'), where = c ? c.dataset.cell : '';
    const verb = u.classList.contains('cand-atk') ? 'Атаковать' : u.classList.contains('cand') ? 'Цель' : u.classList.contains('sel') ? 'Снять выбор' : 'Мой юнит (выбрать)';
    opt(`[data-uid="${u.dataset.uid}"]`, `${verb}: ${unitText(u)}` + (where ? ` — ${place(where)}` : ''));
  }
  for (const b of qa('.unit [data-abil]')) { const u = b.closest('[data-uid]'); opt(`[data-uid="${u.dataset.uid}"] [data-abil]`, 'Способность: ' + T(u.querySelector('.u-name')) + ' ' + (b.title || T(b))); }
  for (const c of qa('.cell.cand')) opt(`[data-cell="${c.dataset.cell}"]`, 'Клетка: ' + place(c.dataset.cell) + (c.querySelector('.unit') ? ' (занята)' : ''));
  for (const a of qa('.aura.cand')) opt(`[data-aura="${a.dataset.aura}"]`, 'Ряд для ауры: ' + place(a.dataset.aura));
  return JSON.stringify(out);
})()"""

# The game hides the preview but keeps its old text.
PREVIEW_JS = """(() => { const p = document.getElementById('preview');
  return p && p.style.display !== 'none' ? p.innerText : ''; })()"""


def chrome():
    """The newest Chromium of Hermes: the folder name changes with its updates."""
    found = glob.glob("/root/.hermes/tools/chromium-*/chrome-linux64/chrome")
    return max(found, key=lambda p: int(re.search(r"chromium-(\d+)", p)[1]))


def recent(log):
    """Where to begin: a new round tells all of the last one, later the newest lines are enough."""
    rounds = [i for i, line in enumerate(log) if re.match(r"Раунд \d+\.", line)]
    start = len(log) - 8
    if len(rounds) > 1 and len(log) - rounds[-1] < 6:
        start = min(start, rounds[-2])
    return max(0, start)


def render(s, seen, short=False):
    """``seen`` keeps what this match has already told her; ``short`` leaves that out."""
    log = s["log"]
    if not s["round"] or len(log) < seen.get("log", 0):  # another match
        seen.clear()
    told, known = seen.get("log", 0), seen.setdefault("cards", [])
    start = recent(log)
    if told:
        start = told if short else min(told, start)
    seen["log"] = len(log)

    lines = ["Что было: " + " | ".join(log[start:])] if short and log[start:] else []
    lines.append(f"Раунд {s['round'] or '-'} · {s['mid']}" + ("   ← ТВОЙ ВЫБОР" if s["myTurn"] else ""))
    lines += s["players"] + ([] if short else s["decks"])
    if s["window"]:
        lines.append("Окно: " + s["window"])
    for side, title in ((1, "Поле соперника"), (0, "Моё поле")):
        cells = sorted((b for b in s["board"] if b["side"] == side), key=lambda b: (b["row"], b["col"]))
        lines.append(title + ":" + ("" if cells else " пусто"))
        for b in cells:
            pos = f"ряд {b['row']}" + (f", место {b['col']}" if b["col"] else "")
            lines.append(f"  {pos}: {b['text']}" + (f" u{b['uid']}" if b.get("uid") else ""))
    new = [name for name in s["texts"] if name not in known]
    if new:
        lines += ["Новые карты соперника:"] + [f"  - {s['texts'][name]}" for name in new]
        known += new
    if s["hand"] and short:
        lines.append("Рука: " + "; ".join(h["brief"] for h in s["hand"]))
    elif s["hand"]:
        lines.append("Рука:")
    for h in s["hand"]:
        if not short or h["name"] not in known:
            lines.append(f"  - {h['text']}")
        if h["name"] not in known:
            known.append(h["name"])
    if log and not short:
        lines.append("Лог: " + " | ".join(log[start:]))
    lines.append("Варианты:" if s["options"] else "Вариантов нет (ждём соперника или анимацию).")
    lines += [f"  {i}. {o['label']}" for i, o in enumerate(s["options"], 1)]
    return "\n".join(lines)


class Table:
    def __init__(self):
        self.pg = None
        self.options = []
        self.seen = {}

    async def open(self):
        from playwright.async_api import async_playwright
        self.pw = await async_playwright().start()
        ctx = await self.pw.chromium.launch_persistent_context(
            HOME + "/profile", executable_path=chrome(), args=["--no-sandbox"], viewport={"width": 1280, "height": 800})
        self.ctx = ctx
        self.pg = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await self.pg.goto(URL)
        await self.pg.wait_for_timeout(2000)

    async def read(self):
        return json.loads(await self.pg.evaluate(READ_JS))

    async def look(self, wait, short=False):
        end = time.time() + wait
        while True:
            s = await self.read()
            ready = s["myTurn"] or s["window"] or s["options"]
            if ready or time.time() >= end:
                break
            await self.pg.wait_for_timeout(700)
        await self.pg.wait_for_timeout(400)
        s = await self.read()
        self.options = s["options"]
        text = render(s, self.seen, short)
        if not s["options"]:
            text += "\nСоперник ещё думает: снова `look`."
        return text

    async def click(self, n):
        if not 1 <= n <= len(self.options):
            return f"Нет варианта {n}."
        o = self.options[n - 1]
        loc = self.pg.locator(o["sel"]).first
        try:
            await loc.click(timeout=2500)
        except Exception:
            await loc.evaluate("e => e.click()")
        await self.pg.wait_for_timeout(900)
        note = await self.pg.evaluate("(document.getElementById('note')||{}).innerText||''")
        return f"Нажал: {o['label']}" + (f"\nПодсказка игры: {note}" if note.strip() else "")

    async def info(self, arg):
        sel = f'[data-uid="{arg[1:]}"]' if arg.startswith("u") else self.options[int(arg) - 1]["sel"]
        await self.pg.locator(sel).first.hover()
        await self.pg.wait_for_timeout(1200)
        text = await self.pg.evaluate(PREVIEW_JS)
        await self.pg.mouse.move(5, 5)
        return " ".join(text.split()) or "Подсказки нет."

    async def handle(self, cmd):
        op, args = cmd["op"], cmd.get("args", [])
        if op == "look":
            return await self.look(float(cmd.get("wait", 45)))
        if op == "do":
            outs = [await self.click(int(a)) for a in args]
            return "\n".join(outs) + "\n\n" + await self.look(float(cmd.get("wait", 45)), short=True)
        if op == "info":
            return await self.info(args[0])
        if op == "js":
            return str(await self.pg.evaluate(" ".join(args)))
        if op == "esc":
            await self.pg.keyboard.press("Escape")
            return await self.look(3)
        if op == "shot":
            await self.pg.screenshot(path=HOME + "/shot.png")
            return HOME + "/shot.png"
        if op == "open":
            await self.pg.goto(args[0])
            return await self.look(5)
        if op == "deck":
            out = json.loads(await self.pg.evaluate(msil_decks.ask(args)))
            if out["changed"]:
                await self.pg.goto(URL, wait_until="domcontentloaded")
                await self.pg.wait_for_timeout(2000)
            return out["text"]
        if op == "stop":
            await self.ctx.close()
            asyncio.get_running_loop().call_later(0.2, sys.exit, 0)
            return "Браузер закрыт."
        return "Неизвестная команда."


class Here:
    """The same commands at a table already open in the tab of browser_exec."""

    def __init__(self, js, cdp):
        self.js, self.cdp, self.saved = js, cdp, HOME + "/here.json"

    def read(self):
        return json.loads(self.js(READ_JS))

    def look(self, wait, short=False):
        end = time.time() + wait
        while True:
            s = self.read()
            if s["myTurn"] or s["window"] or s["options"] or time.time() >= end:
                break
            time.sleep(0.7)
        time.sleep(0.4)
        s = self.read()
        seen = self.kept().get("seen", {})
        text = render(s, seen, short)
        # Every browser_exec call is a new process: the numbers must outlive it.
        with open(self.saved, "w") as f:
            json.dump({"options": s["options"], "seen": seen}, f)
        return text + ("" if s["options"] else "\nСоперник ещё думает: снова `look`.")

    def kept(self):
        if not os.path.exists(self.saved):
            return {}
        with open(self.saved) as f:
            kept = json.load(f)
        return kept if isinstance(kept, dict) else {}

    def options(self):
        return self.kept().get("options", [])

    def click(self, n):
        options = self.options()
        if not 1 <= n <= len(options):
            return f"Нет варианта {n}."
        o = options[n - 1]
        found = self.js("(() => { const e = document.querySelector(" + json.dumps(o["sel"])
                        + "); if (e) e.click(); return !!e; })()")
        if not found:
            return f"Уже нет на столе: {o['label']}"
        time.sleep(0.9)
        note = self.js("(document.getElementById('note')||{}).innerText||''")
        return f"Нажал: {o['label']}" + (f"\nПодсказка игры: {note}" if note.strip() else "")

    def info(self, arg):
        arg = str(arg)
        sel = f'[data-uid="{arg[1:]}"]' if arg.startswith("u") else self.options()[int(arg) - 1]["sel"]
        # A real mouse move hangs while the tab is in the background; the game only needs its event.
        over = "e.dispatchEvent(new MouseEvent('mouseover', {bubbles: true}))"
        if not self.js("(() => { const e = document.querySelector(" + json.dumps(sel) + "); if (e) " + over + "; return !!e; })()"):
            return "Этого уже нет на столе."
        time.sleep(1.5)
        text = self.js(PREVIEW_JS)
        self.js("(() => { const e = document.body; " + over + "; })()")
        return " ".join(text.split()) or "Подсказки нет: текст карт в руке уже есть в `look`."

    def esc(self):
        for kind in ("keyDown", "keyUp"):
            self.cdp("Input.dispatchKeyEvent", type=kind, key="Escape", code="Escape", windowsVirtualKeyCode=27)
        return self.look(3)


def here(tab, op, *args, wait=40):
    """``tab`` is ``globals()`` of browser_exec: its ``js`` and ``cdp`` drive the open tab."""
    os.makedirs(HOME, exist_ok=True)
    table = Here(tab["js"], tab["cdp"])
    if not str(table.js("location.href")).startswith(URL):
        out = "В этой вкладке игра не открыта."
    elif op == "look":
        out = table.look(wait)
    elif op == "do":
        out = "\n".join([table.click(int(a)) for a in args]) + "\n\n" + table.look(wait, short=True)
    elif op == "info":
        out = table.info(args[0])
    elif op == "esc":
        out = table.esc()
    else:
        out = "Неизвестная команда."
    print(out)


async def serve():
    table = Table()
    await table.open()
    lock = asyncio.Lock()

    async def on_conn(reader, writer):
        cmd = json.loads(await reader.readline())
        async with lock:
            try:
                out = await table.handle(cmd)
            except Exception as e:  # report to the player, keep the table open
                out = f"Ошибка: {e}"
        writer.write(out.encode())
        await writer.drain()
        writer.close()

    if os.path.exists(SOCK):
        os.unlink(SOCK)
    server = await asyncio.start_unix_server(on_conn, SOCK)
    async with server:
        await server.serve_forever()


async def ask(way, cmd):
    reader, writer = await way
    writer.write((json.dumps(cmd) + "\n").encode())
    await writer.drain()
    return (await reader.read()).decode()


async def streaming():
    """The tunnel can outlive the table behind it, so only an answer counts; over a bad network it takes seconds."""
    try:
        return bool(await asyncio.wait_for(ask(asyncio.open_connection("127.0.0.1", STREAM), {"op": "ping"}), 20))
    except (OSError, asyncio.TimeoutError):
        return False


live = False  # the last command went to the stream


async def send(cmd):
    global live
    import msil_seat
    if why := msil_seat.refused(cmd):
        return why
    live = await streaming()
    if live:
        return await ask(asyncio.open_connection("127.0.0.1", STREAM, limit=LIMIT), cmd)
    return await ask(asyncio.open_unix_connection(SOCK), cmd)


def voice_key():
    with open("/root/.hermes/.env") as f:
        return re.search(r"^ELEVENLABS_API_KEY=[\"']?([^\"'\n]+)", f.read(), re.M)[1]


SPEED = 1.2  # her speech on the stream goes a fifth faster than in a chat; ElevenLabs speed is ignored for this voice


def faster(sound, speed=SPEED):
    """The same voice, quicker: atempo keeps the pitch."""
    out = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-filter:a", f"atempo={speed}",
         "-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3", "pipe:1"],
        input=sound, capture_output=True, timeout=60)
    return out.stdout if out.returncode == 0 and out.stdout else sound


def voiced(text, speed=SPEED):
    """Her own voice from the Hermes settings: the sound and when each letter of it ends."""
    with open("/root/.hermes/config.yaml") as f:
        tts = re.search(r"^tts:\n((?:[ #].*\n|\n)+)", f.read(), re.M)[1]
    voice, model = (re.search(rf"^ +{name}: *(\S+)", tts, re.M)[1] for name in ("voice_id", "model_id"))
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
        json.dumps({"text": text, "model_id": model}).encode(),
        {"xi-api-key": voice_key(), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    a = d.get("alignment") or {}
    letters = "".join(a.get("characters") or [])
    sound = base64.b64decode(d["audio_base64"])
    ends = a.get("character_end_times_seconds") if letters else None
    if speed != 1.0:
        sound = faster(sound, speed)
        ends = [t / speed for t in ends] if ends else ends
    return {"sound": base64.b64encode(sound).decode(), "text": letters or text, "ends": ends}


def turn_stream(where):
    if where not in ("on", "off"):
        return "Нужно `stream on` или `stream off`."
    try:
        out = asyncio.run(ask(asyncio.open_connection("127.0.0.1", STREAM), {"op": where}))
    except OSError:
        out = ""
    return out or "Компьютер со стримом выключен или не на связи."


def say(words):
    """The last word may name an emotion: say "TEXT" tease."""
    mood = words[-1] if len(words) > 1 and re.fullmatch("[a-z]+", words[-1]) else None
    if mood and mood not in MOODS:
        return f"Эмоции {mood} нет, есть: {', '.join(MOODS)}."
    text = " ".join(words[:-1] if mood else words)
    if not text.strip():
        return "Нечего сказать: нужен текст."
    if not asyncio.run(streaming()):  # do not pay for a voice nobody hears
        return "Стрим не идёт, вслух говорить некуда."
    import msil_talk
    msil_talk.busy(30)
    said = None
    try:
        out = asyncio.run(send({"op": "say", "mood": mood, **voiced(text)}))
        said = re.match(r"Сказано, ([\d.]+)", out)
        return out
    except urllib.error.HTTPError as e:
        return f"Голос не ответил: {e.code} {e.read().decode(errors='replace')[:300]}"
    except OSError as e:
        return f"Голос не ответил: {e}"
    finally:
        msil_talk.busy(float(said[1]) if said else 0)


def show(mood):
    if mood not in MOODS:
        return f"Есть эмоции: {', '.join(MOODS)}."
    if not asyncio.run(streaming()):
        return "Стрим не идёт, показывать некому."
    return asyncio.run(send({"op": "show", "mood": mood}))


def alive():
    try:
        asyncio.run(send({"op": "ping"}))
        return True
    except OSError:
        return False


def main(argv):
    os.makedirs(HOME, exist_ok=True)
    op = argv[0] if argv else "look"
    if op == "serve":
        asyncio.run(serve())
        return
    if op == "stream":
        print(turn_stream(argv[1] if len(argv) > 1 else ""))
        return
    if op == "say":
        print(say(argv[1:]))
        return
    if op == "take":
        import msil_seat
        print(msil_seat.take())
        return
    if op == "talk":
        import msil_talk
        print(msil_talk.go() if argv[1:] == ["--go"] else msil_talk.talk(argv[1:], asyncio.run(streaming())))
        return
    if op == "show":
        print(show(argv[1] if len(argv) > 1 else ""))
        return
    if op == "start":
        if not alive():
            log = open(HOME + "/serve.log", "a")
            subprocess.Popen([PYTHON, os.path.abspath(__file__), "serve"],
                             stdout=log, stderr=log, start_new_session=True)
            for _ in range(60):
                time.sleep(0.5)
                if alive():
                    break
        op, argv = "look", ["look", "--wait", "1"]
    wait = argv[argv.index("--wait") + 1] if "--wait" in argv else 45
    args = [a for a in argv[1:] if a != "--wait" and a != str(wait)]
    try:
        out = asyncio.run(send({"op": op, "args": args, "wait": wait}))
        if op == "shot" and not out.startswith(("/", "Ошибка")):  # the picture itself, from the stream
            with open(HOME + "/shot.png", "wb") as f:
                f.write(base64.b64decode(out))
            out = HOME + "/shot.png"
        import msil_seat
        if op in ("look", "do") and out and not out.startswith(msil_seat.TAKEN):
            import msil_talk
            seat = msil_seat.note()
            out = (seat or (msil_talk.note() if live else "")) + out
        print(out)
    except OSError:
        print("Стол не открыт: сначала `msil.py start`. Если шёл стрим, пропала связь с компьютером: партия там цела, "
              "через полминуты повтори команду.")


if __name__ == "__main__":
    main(sys.argv[1:])
