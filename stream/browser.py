"""Any page of the web on the stream: she opens it, reads it, clicks and types, the viewers see it all.

The pages open in the stream's own browser: nobody is signed in there, and the owner's browser is not touched.
"""
import asyncio
import base64
import ipaddress
import json
import re
import socket
import time
from urllib.parse import urlsplit

from films import ffmpeg

SCALE = 1.5  # the picture she gets is 1280x720, the page is 1920x1080
OWN_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")]

LOOK_JS = r"""() => {
  const T = s => (s || '').replace(/\s+/g, ' ').trim();
  const shown = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 3 && r.height > 3 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth && s.visibility !== 'hidden' && +s.opacity > .05; };
  const covered = e => { const r = e.getBoundingClientRect(), x = Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), y = Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2));
    const top = document.elementFromPoint(x, y); return top && !e.contains(top) && !top.contains(e); };
  const name = e => T(e.getAttribute('aria-label') || (e.type === 'password' ? '' : e.value) || e.innerText || e.placeholder || e.title || (e.querySelector('img[alt]') || {}).alt).slice(0, 90);
  const kind = e => { const t = e.tagName.toLowerCase(), role = e.getAttribute('role');
    return t === 'a' || role === 'link' ? 'ссылка' : t === 'select' ? 'список' : t === 'video' ? 'видео' : t === 'textarea' || e.isContentEditable ? 'поле'
      : t === 'input' ? ({ checkbox: 'галочка', radio: 'выбор', submit: 'кнопка', button: 'кнопка' })[e.type] || 'поле' : 'кнопка'; };
  const all = [...document.querySelectorAll('a[href], button, input:not([type=hidden]), textarea, select, summary, video, [role=button], [role=link], [role=tab], [role=menuitem], [role=checkbox], [role=option], [contenteditable=true], [onclick]')];
  const found = all.filter(e => shown(e) && !covered(e)), kept = new Set(found);
  const twin = e => { for (let p = e.parentElement; p; p = p.parentElement) if (kept.has(p)) return name(p) === name(e); return false; };
  const list = window.vanessaSees = found.filter(e => !twin(e)).slice(0, 70);
  const words = [], walk = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT); let size = 0;
  for (let n; size < 3000 && (n = walk.nextNode());) { const t = T(n.data), p = n.parentElement; if (!t || !p || /^(SCRIPT|STYLE|NOSCRIPT)$/.test(p.tagName) || !shown(p)) continue; words.push(t); size += t.length; }
  const page = document.scrollingElement || document.documentElement, left = page.scrollHeight - page.scrollTop - innerHeight;
  return { title: T(document.title), url: location.href.slice(0, 300), words: words.join(' · '), more: left > 40 ? Math.ceil(left / innerHeight) : 0,
    list: list.map(e => `${kind(e)}: ${name(e) || 'без подписи'}` + (e.checked ? ' ✓' : '') + (e === document.activeElement ? ' (курсор здесь)' : '')) };
}"""
# The film has no mouse pointer of its own: the viewers must see where she goes.
POINT_JS = """([x, y]) => { let p = window.vanessaPointer;
  if (!p) { p = window.vanessaPointer = document.createElement('div'); p.style.cssText = 'position:fixed;left:50vw;top:50vh;width:26px;height:26px;margin:-13px;border-radius:50%;'
    + 'background:rgba(255,80,140,.55);border:3px solid #fff;box-shadow:0 0 8px #0008;pointer-events:none;z-index:2147482999;transition:left .35s, top .35s, opacity .6s'; }
  if (!p.isConnected) document.documentElement.append(p); p.getBoundingClientRect(); p.style.opacity = 1; p.style.left = x + 'px'; p.style.top = y + 'px';
  clearTimeout(window.vanessaPointerOff); window.vanessaPointerOff = setTimeout(() => { p.style.opacity = 0; }, 2500); }"""


def inside(url):
    """This computer, the home network and the owner's work are not for the viewers."""
    at = urlsplit(url)
    if at.scheme not in ("http", "https"):
        return at.scheme != "about"
    try:
        found = {ipaddress.ip_address(a[4][0]) for a in socket.getaddrinfo(at.hostname, None)}
    except (OSError, ValueError):
        return False  # no such address: the browser will say so
    return any(ip.is_loopback or ip.is_link_local or ip.is_unspecified or any(ip in net for net in OWN_NETS) for ip in found)


class Browser:
    def __init__(self, table):
        self.table = table
        self.on = False

    async def popup(self, page):
        """What a page opens in a new tab opens in hers: the stream films one tab."""
        if not self.on or await page.opener() != self.table.pg:
            return
        try:
            await page.wait_for_url(lambda url: url != "about:blank", timeout=5000)
            url = page.url
        except Exception:  # an empty tab is worth nothing
            url = ""
        await page.close()
        if url and not await asyncio.to_thread(inside, url):
            await self.table.pg.goto(url, wait_until="domcontentloaded")

    async def hushed(self):
        """A new page cuts her phrase off, so a step waits for its end."""
        await asyncio.sleep(max(0, self.table.quiet_at - time.monotonic() - 0.2))

    async def settle(self):
        await asyncio.sleep(1)
        try:
            await self.table.pg.wait_for_load_state("domcontentloaded", timeout=10000)
        except Exception as e:  # she sees what has come so far
            print(f"страница: {str(e).splitlines()[0]}", flush=True)
        await asyncio.sleep(0.5)

    async def look(self, note=""):
        pg = self.table.pg
        for left in (2, 1, 0):  # the page may be changing right now
            if pg.url.startswith("chrome-error"):
                return "Страница не открылась. Можно back или open."
            try:
                if await asyncio.to_thread(inside, pg.url):
                    await self.table.home()
                    return "Это адрес самого компьютера или его сети, на стриме он не открывается. На стриме снова игра."
                await pg.evaluate("vanessa.ready")
                s = await pg.evaluate(LOOK_JS)
                shot = await pg.screenshot(type="jpeg", quality=85)
                break
            except Exception:
                if not left:
                    raise
                await asyncio.sleep(1.5)
        small = await ffmpeg("-f", "mjpeg", "-i", "pipe:0", "-vf", "scale=1280:720", "-c:v", "mjpeg", "-q:v", "6", "-f", "image2pipe", data=shot)
        text = [note] if note else []
        text += [f"{s['title']} — {s['url']}", s["words"]]
        text += [f"  {i}. {x}" for i, x in enumerate(s["list"], 1)]
        if s["more"]:
            text.append(f"Ниже ещё экранов: {s['more']}.")
        return json.dumps({"text": "\n".join(text), "shot": small}, ensure_ascii=False)

    async def point(self, x, y):
        await self.table.pg.evaluate(POINT_JS, [x, y])
        await asyncio.sleep(0.4)

    async def click(self, args):
        """A number from the last look, or a place on the picture: x y."""
        pg = self.table.pg
        if len(args) > 1:
            x, y = (float(a) * SCALE for a in args[:2])
            await self.point(x, y)
            await pg.mouse.click(x, y)
            return ""
        e = (await pg.evaluate_handle("i => (window.vanessaSees || [])[i]", int(args[0]) - 1)).as_element()
        if not e:
            return f"Варианта {args[0]} нет, страница изменилась."
        box = await e.bounding_box()
        if box:
            await self.point(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        try:
            await e.click(timeout=3000)
        except Exception:  # something lies over it
            await e.evaluate("e => e.click()")
        return ""

    async def type(self, text):
        await self.table.pg.keyboard.type(text, delay=min(70, 4000 / max(1, len(text))))

    async def handle(self, cmd):
        op, *args = cmd["args"]
        pg = self.table.pg
        if op == "stop":
            await self.table.home()
            return "Страница закрыта, на стриме снова игра."
        if op == "open":
            url = args[0] if re.match(r"[a-z]+:", args[0]) and "://" in args[0] else "https://" + args[0]
            if await asyncio.to_thread(inside, url):
                return "Это адрес самого компьютера или его сети, на стриме он не открывается."
            await self.hushed()
            await self.table.cinema.close()
            self.on = True
            try:
                await pg.goto(url, wait_until="domcontentloaded", timeout=25000)
            except Exception as e:
                if "Timeout" not in str(e):  # a slow page shows what has come so far
                    await self.table.home()
                    return f"Не открылось: {str(e).splitlines()[0]}. На стриме снова игра."
            await self.settle()
            return await self.look()
        if not self.on:
            return "Страница не открыта: сначала open."
        note = ""
        if op == "click":
            await self.hushed()
            note = await self.click(args)
        elif op == "type":
            await self.type(" ".join(args))
        elif op == "key":
            await self.hushed()
            for _ in range(min(int(args[1]) if len(args) > 1 else 1, 100)):
                await pg.keyboard.press(args[0])
                await asyncio.sleep(0.06)
        elif op == "drag":
            x, y, to_x, to_y = (float(a) * SCALE for a in args[:4])
            await self.point(x, y)
            await pg.mouse.move(x, y)
            await pg.mouse.down()
            await self.point(to_x, to_y)
            await pg.mouse.move(to_x, to_y, steps=15)
            await pg.mouse.up()
        elif op == "scroll":
            await pg.mouse.move(900, 540)
            screens = float(args[1]) if len(args) > 1 else 0.8
            for _ in range(20):  # slowly enough to read along
                await pg.mouse.wheel(0, (-1 if args[:1] == ["up"] else 1) * screens * 1080 / 20)
                await asyncio.sleep(0.03)
        elif op == "back":
            await self.hushed()
            await pg.go_back(wait_until="domcontentloaded")
        elif op != "look":
            return "Такой команды нет."
        if op != "look":
            await self.settle()
        return await self.look(note)
