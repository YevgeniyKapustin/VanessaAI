"""A video on the stream: she sees each minute of it ahead of the viewers and speaks at the moments she chose.

Where the videos come from and how they are made playable: films.
"""
import asyncio
import base64
import json
import re
import time

from films import CHAT, TYPES, clock, fit, sheet, sound

PIECE = 60  # seconds she gets at once
LEAD = 45  # and so long before the viewers come to them

PAGE = """<!doctype html><meta charset="utf-8"><title>video</title>
<style>html, body { margin: 0; height: 100%; background: #000 } video { width: 100vw; height: 100vh; object-fit: contain; display: block }</style>
<video id="film" src="/film" preload="auto" playsinline></video><script>document.getElementById("film").volume = 0.6</script>"""
OPENED_JS = """() => new Promise(done => { const v = document.getElementById('film');
  const tell = () => { if (v.error) done(0); else if (v.readyState > 0) done(v.videoWidth ? v.duration : 0); else setTimeout(tell, 100); };
  setTimeout(() => done(0), 15000); tell(); })"""
WHERE_JS = "() => { const v = document.getElementById('film'); return { t: v.currentTime, ended: v.ended }; }"


class Cinema:
    def __init__(self, table, shelf):
        self.table = table
        self.shelf = shelf
        self.path = self.server = self.job = None
        self.clear()

    def clear(self):
        self.length = self.told = 0
        self.playing = self.held = False
        self.remarks = []

    async def page(self, script, arg=None):
        return await self.table.pg.evaluate(script, arg)

    async def serve(self, reader, writer):
        """The page and the one video that is on now; the player asks for it part by part."""
        try:
            head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1")
            if not head.startswith("GET /film "):
                body = PAGE.encode()
                writer.write(f"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)
                await writer.drain()
                return
            size = self.path.stat().st_size
            part = re.search(r"^range: *bytes=(\d+)-(\d*)", head, re.I | re.M)
            start = int(part[1]) if part else 0
            end = min(int(part[2]) if part and part[2] else size - 1, size - 1)
            state = f"206 Partial Content\r\nContent-Range: bytes {start}-{end}/{size}" if part else "200 OK"
            writer.write(f"HTTP/1.1 {state}\r\nContent-Type: {TYPES[self.path.suffix.lower()]}\r\nAccept-Ranges: bytes\r\n"
                         f"Content-Length: {max(0, end - start + 1)}\r\nConnection: close\r\n\r\n".encode())
            with open(self.path, "rb") as f:
                f.seek(start)
                while start <= end and (chunk := f.read(min(end - start + 1, 262144))):
                    writer.write(chunk)
                    await writer.drain()
                    start += len(chunk)
        except (ConnectionError, asyncio.IncompleteReadError):
            pass  # the player has jumped to another part
        finally:
            writer.close()

    async def open(self, name, data):
        if data:
            name = re.sub(r'[<>:"|?*]', "_", re.split(r"[\\/]", name)[-1])
        else:
            name = self.shelf.find(name)
            film = self.shelf.films.get(name)
            if not film or not film["path"]:
                return (f"«{name}» пока {film['state']}." if film else "Такого нет.") + "\n" + self.shelf.tell()
        await self.close()
        self.table.browser.on = False
        if data:
            CHAT.mkdir(parents=True, exist_ok=True)
            (CHAT / name).write_bytes(base64.b64decode(data))
            path, _ = await fit(CHAT / name, CHAT / (name + ".mp4"))
            if not path:
                self.sweep()
                return "В этом файле нет видео, которое можно показать."
        self.path = path if data else film["path"]
        self.server = await asyncio.start_server(self.serve, "127.0.0.1", 0)
        port = self.server.sockets[0].getsockname()[1]
        await self.table.pg.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
        self.length = await self.page(OPENED_JS) or 0
        if not self.length:
            await self.table.home()
            return "Браузер стрима не умеет играть этот файл."
        await self.page("vanessa.ready")
        self.job = asyncio.create_task(self.run())
        return await self.piece(f"«{name}», {clock(self.length)}. Стоит на начале, пустить: play.")

    async def piece(self, note=""):
        """The next minute: pictures and sound of it; her own computer turns the sound into words."""
        start = self.told
        length = min(PIECE, self.length - start)
        if self.length - start < PIECE * 1.25:  # no tiny tail
            length = self.length - start
        self.told = start + length
        pictures, words = await asyncio.gather(sheet(self.path, start, length), sound(self.path, start, length))
        last = " Дальше конец." if self.told >= self.length else ""
        return json.dumps({"text": f"{note}\nКусок {clock(start)}–{clock(self.told)}.{last}".strip(), "start": start,
                           "sheet": pictures, "sound": words}, ensure_ascii=False)

    async def next(self):
        end = time.monotonic() + 45
        while True:
            now = await self.page(WHERE_JS)
            if now["ended"] or self.told >= self.length:
                return "Ролик кончился." if now["ended"] else f"Ты видела всё до конца, зрители сейчас на {clock(now['t'])} из {clock(self.length)}."
            if not self.playing or now["t"] >= self.told - LEAD:
                break
            if time.monotonic() > end:
                return f"Рано: ролик на {clock(now['t'])}, следующий кусок будет к {clock(self.told - LEAD)}. Снова next."
            await asyncio.sleep(0.5)
        if now["t"] <= self.told:
            return await self.piece()
        missed, self.told = self.told, min(now["t"] + 5, self.length - 1)
        return await self.piece(f"Ты отстала: {clock(missed)}–{clock(self.told)} прошло без тебя.")

    async def plan(self, cmd):
        """A remark for its moment; without a time it is for now."""
        now = (await self.page(WHERE_JS))["t"]
        cmd["at"] = now if cmd.get("at") is None else min(cmd["at"], self.length)
        self.remarks = sorted([*self.remarks, cmd], key=lambda r: r["at"])
        return f"{clock(cmd['at'])} скажу" + (" на паузе" if cmd.get("pause") else "")

    async def run(self):
        while True:
            await asyncio.sleep(0.15)
            try:
                now = await self.page(WHERE_JS)
                if self.remarks and (now["ended"] or now["t"] >= self.remarks[0]["at"] - 0.1):
                    await self.speak(self.remarks.pop(0), now)
            except Exception as e:  # one lost remark must not stop the show
                if self.table.closed.is_set():
                    return
                print(f"ролик: {str(e).splitlines()[0]}", flush=True)
                await asyncio.sleep(1)

    async def speak(self, remark, now):
        self.held = bool(remark.get("pause"))
        try:
            if self.held:
                await self.page("() => document.getElementById('film').pause()")
            await asyncio.sleep(await self.table.say(remark) + 0.2)
        finally:
            self.held = False
            more = self.remarks and self.remarks[0].get("pause") and self.remarks[0]["at"] <= now["t"] + 1
            if self.playing and not more and not now["ended"]:
                await self.page("() => document.getElementById('film').play()")

    async def handle(self, cmd):
        op, *args = cmd["args"]
        if op == "list":
            return self.shelf.tell()
        if op == "open":
            return await self.open(args[0], cmd.get("data"))
        if not self.path:
            return "Ролик не открыт."
        if op == "next":
            return await self.next()
        if op == "now":
            return json.dumps((await self.page(WHERE_JS))["t"])
        if op == "say":
            return await self.plan(cmd)
        if op in ("play", "pause"):
            self.playing = op == "play"
            t = (await self.page(WHERE_JS))["t"]
            if self.playing and (self.held or any(r.get("pause") and r["at"] <= t for r in self.remarks)):
                return "Пойдёт, как договоришь."
            await self.page(f"() => document.getElementById('film').{op}()")
            return "Идёт." if self.playing else "Стоит."
        if op == "seek":
            t = min(float(args[0]), self.length - 1)
            self.remarks, self.told = [r for r in self.remarks if r["at"] >= t], t
            await self.page("t => { document.getElementById('film').currentTime = t; }", t)
            return f"Теперь {clock(t)}, next покажет отсюда."
        if op == "stop":
            await self.table.home()
            return "Ролик закрыт, на стриме снова игра."
        return "Такой команды нет."

    async def close(self):
        if self.job:
            self.job.cancel()
        if self.server:
            self.server.close()
        self.path = self.server = self.job = None
        self.clear()
        self.sweep()

    @staticmethod
    def sweep():
        """What came out of a chat does not stay on this computer."""
        for old in CHAT.glob("*"):
            try:
                old.unlink()
            except PermissionError:  # the player still holds it; the next time takes it away
                pass
