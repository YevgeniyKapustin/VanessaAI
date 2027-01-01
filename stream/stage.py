"""The stream on this computer. It waits here, and Vanessa turns it on and off herself.

She plays from her server. An SSH tunnel brings her commands to a local port; only the commands
of the stream are taken: the game, a video, web pages in the stream's own browser. Nothing else of this
computer can be reached through it.
"""
import argparse
import asyncio
import json
import sys
import time

import air
from films import Shelf
from record import Archive
from table import HERE, StreamTable

PORT = 2580
LIMIT = 32 * 1024 * 1024  # a spoken phrase comes in one line
FORGOTTEN = 30 * 60  # nobody has touched the table for so long: the match broke off, stop filming


class Stage:
    def __init__(self, profile):
        self.profile = profile
        self.shelf = Shelf()
        self.archive = Archive()
        self.table = self.air = None
        self.used = 0

    async def on(self):
        if self.table:
            return "Стрим уже идёт."
        if not air.target():
            return f"Нет адреса и ключа эфира, их вписывает владелец в {air.KEY.name}."
        table = StreamTable(self.profile, self.shelf)
        live = None
        try:
            await table.open()
            live = air.Air(table.ctx, table.pg, self.archive.begin())
            await live.start()
        except Exception as e:
            print(f"не включился: {e}", flush=True)
            await self.shut(table, live)
            self.archive.end(keep=False)
            return f"Стрим не включился: {str(e).splitlines()[0]}"
        self.table, self.air, self.used = table, live, time.monotonic()
        print("стрим включён", flush=True)
        return "Стрим включён, видео уходит в Telegram. Стол теперь там."

    async def off(self):
        if not self.table:
            return "Стрим и так выключен."
        table, live, self.table, self.air = self.table, self.air, None, None
        try:
            await self.shut(table, live)
        finally:
            self.archive.end()
        print("стрим выключен", flush=True)
        return "Стрим выключен. Запись сохраняется на компьютере, в stream/recordings."

    @staticmethod
    async def shut(table, live):
        try:
            if live:
                await live.stop()
        finally:  # a browser left open would not let the next one start
            await table.close()

    async def handle(self, cmd):
        op = cmd["op"]
        if op == "ping":  # an empty answer: there is no stream, she plays at her own table
            return "stream" if self.table else ""
        if op == "on":
            return await self.on()
        if op == "off":
            return await self.off()
        if op == "watch" and cmd["args"] == ["list"]:  # to choose before the stream begins
            return self.shelf.tell()
        if not self.table:
            return "Стрим выключен."
        self.used = time.monotonic()
        if op == "say":
            return f"Сказано, {await self.table.say(cmd):.1f} с."
        if op == "show":
            return "Показано." if await self.table.show(cmd["mood"]) else "Такой эмоции нет."
        return await self.table.handle(cmd)

    async def watch(self, turns):
        while True:
            await asyncio.sleep(5)
            if self.table and (self.table.closed.is_set() or time.monotonic() - self.used > FORGOTTEN):
                async with turns:
                    await self.off()


async def serve(stage, port):
    turns = asyncio.Lock()

    async def on_conn(reader, writer):
        try:
            cmd = json.loads(await reader.readline())
            if cmd["op"] in ("say", "show", "ping"):  # she may speak and move while the table is busy
                out = await stage.handle(cmd)
            else:
                async with turns:
                    out = await stage.handle(cmd)
        except Exception as e:  # report to the player, keep the table open
            out = f"Ошибка: {e}"
        try:
            writer.write(out.encode())
            await writer.drain()
            writer.close()
        except ConnectionError:
            pass

    await asyncio.start_server(on_conn, "127.0.0.1", port, limit=LIMIT)
    await stage.watch(turns)


async def tunnel(host, port):
    """Her server reaches the port above through this; comes back by itself when the network drops."""
    while True:
        ssh = await asyncio.create_subprocess_exec(
            "ssh", "-N", "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes", "-o", "ConnectTimeout=30",
            "-o", "ServerAliveInterval=20", "-R", f"127.0.0.1:{port}:127.0.0.1:{port}", host)
        print("туннель открывается", flush=True)
        try:
            await ssh.wait()
        finally:
            if ssh.returncode is None:
                ssh.terminate()
        print("туннель закрылся, пробую снова", flush=True)
        await asyncio.sleep(5)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="", help="her server as ssh knows it; empty: only this computer")
    ap.add_argument("--port", type=int, default=PORT)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    print("жду, когда она включит стрим", flush=True)
    stage = Stage(HERE / ".profile")
    jobs = [serve(stage, a.port), stage.shelf.watch(), stage.archive.watch()] + ([tunnel(a.host, a.port)] if a.host else [])
    await asyncio.gather(*jobs)


if __name__ == "__main__":
    asyncio.run(main())
