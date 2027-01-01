"""The game table on this computer with Vanessa over it, in a browser without a window.

A video (cinema) or any web page (browser) can take the table's place.
"""
import asyncio
import base64
import time
from pathlib import Path

import air
import msil
from browser import Browser
from cinema import Cinema
from puppet.overlay import overlay

HERE = Path(__file__).parent
TAKES_UP = ("Карта: ", "Мой юнит", "Снять выбор")  # only a choice, nothing happens on the table yet
# The sound of a page is four times lower while she speaks.
HUSH_JS = """down => { for (const v of document.querySelectorAll('video, audio')) { if (!down && v.full === undefined) continue;
  v.full ??= v.volume; const to = down ? v.full / 4 : v.full; clearInterval(v.fade);
  v.fade = setInterval(() => { const d = to - v.volume; if (Math.abs(d) < .03) { v.volume = to; clearInterval(v.fade); if (!down) delete v.full; }
    else v.volume += Math.sign(d) * .03; }, 15); } }"""


class StreamTable(msil.Table):
    def __init__(self, profile, shelf):
        super().__init__()
        self.profile = profile
        self.closed = asyncio.Event()
        self.quiet_at = 0  # when her phrase ends
        self.cinema = Cinema(self, shelf)
        self.browser = Browser(self)
        self.hushing, self.hushes = None, 0

    async def open(self):
        from playwright.async_api import async_playwright
        self.pw = await async_playwright().start()
        self.ctx = await self.pw.chromium.launch_persistent_context(
            str(self.profile), channel="msedge", headless=True, viewport={"width": 1920, "height": 1080},
            bypass_csp=True, accept_downloads=False,  # some pages forbid the pictures she is made of
            ignore_default_args=["--enable-automation", "--mute-audio"],
            args=["--autoplay-policy=no-user-gesture-required", "--hide-crash-restore-bubble", *air.FLAGS])
        self.ctx.on("close", lambda *_: self.closed.set())
        self.ctx.on("page", self.browser.popup)
        await self.ctx.add_init_script(script=overlay())
        self.pg = self.ctx.pages[0] if self.ctx.pages else await self.ctx.new_page()
        await self.pg.goto(msil.URL, wait_until="domcontentloaded")
        await self.pg.evaluate("vanessa.ready")
        await self.pg.wait_for_timeout(1500)

    async def close(self):
        await self.cinema.close()
        if getattr(self, "ctx", None):
            await self.ctx.close()
        self.cinema.sweep()
        await self.pw.stop()

    async def say(self, cmd):
        length = await self.pg.evaluate(
            "([sound, text, ends, mood]) => vanessa.say(sound, text, ends, mood)",
            [cmd["sound"], cmd["text"], cmd.get("ends"), cmd.get("mood")])
        self.quiet_at = time.monotonic() + length
        self.hushing = asyncio.create_task(self.hush(length))
        return length

    async def hush(self, length):
        self.hushes += 1
        mine = self.hushes
        await self.sound(down=True)
        await asyncio.sleep(length + 0.4)
        if mine == self.hushes:
            await self.sound(down=False)

    async def sound(self, down):
        """A page may be made of many frames, and one of them may never answer."""
        await asyncio.wait([asyncio.create_task(self.quiet_frame(f, down)) for f in self.pg.frames], timeout=2)

    @staticmethod
    async def quiet_frame(frame, down):
        try:
            await frame.evaluate(HUSH_JS, down)
        except Exception:  # it has gone meanwhile
            pass

    async def home(self):
        """Back to the game, whatever was on."""
        await self.pg.goto(msil.URL, wait_until="domcontentloaded")
        await self.cinema.close()
        self.browser.on = False

    async def click(self, n):
        """She takes a card up while she speaks, the move itself lands on her last words."""
        if 1 <= n <= len(self.options) and not self.options[n - 1]["label"].startswith(TAKES_UP):
            await asyncio.sleep(max(0, self.quiet_at - time.monotonic() - 0.3))
        return await super().click(n)

    async def show(self, mood):
        return await self.pg.evaluate("mood => vanessa.show(mood)", mood)

    async def handle(self, cmd):
        op, args = cmd["op"], cmd.get("args", [])
        if op == "watch":
            return await self.cinema.handle(cmd)
        if op == "browse":
            return await self.browser.handle(cmd)
        if (self.cinema.path or self.browser.on) and op in ("look", "do", "info", "esc", "deck", "open"):
            return "Сейчас на стриме ролик или страница, игра вернётся после `msil.py stop`."
        if op in ("look", "do", "info", "esc", "deck"):
            return await super().handle(cmd)
        if op == "open":  # a room link: this game and nothing else
            if not str(args[0]).startswith(msil.URL):
                return "На стриме открывается только Мсилераднока."
            await self.pg.goto(args[0], wait_until="domcontentloaded")
            await self.pg.wait_for_timeout(1500)
            return await self.look(5)
        if op == "shot":
            return base64.b64encode(await self.pg.screenshot(type="png")).decode()
        if op == "stop":
            await self.home()
            return "Партия закрыта, стрим идёт дальше. Выключить его: `stream off`."
        return "На стриме такой команды нет."
