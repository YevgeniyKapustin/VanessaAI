"""Every stream is kept: recordings/<day and time>.mp4 on this computer.

While the stream goes on, the film from the browser is only written down as it is, which costs next to nothing.
After the stream it is pressed into one mp4, in the background. What a sudden stop of the program has left
is pressed at its next start. Old recordings are never deleted here.
"""
import asyncio
import shutil
import time
from pathlib import Path

from films import run

KEPT = Path(__file__).parent / "recordings"
RAW = KEPT / ".raw"
ROOM = 15 * 1024 ** 3  # with less free space on the disk nothing is written


class Record:
    """One stream. Every time the sending starts anew, the browser begins a new film: a file for each."""

    def __init__(self):
        self.dir = None
        self.files = {}

    def start(self):
        KEPT.mkdir(exist_ok=True)
        if shutil.disk_usage(KEPT).free < ROOM:
            print("запись: на диске мало места, этот стрим не сохраняю", flush=True)
            return
        self.dir = RAW / time.strftime("%Y-%m-%d %H-%M-%S")
        self.dir.mkdir(parents=True)

    def write(self, take, data):
        if not self.dir:
            return
        try:
            if take not in self.files:
                self.files[take] = open(self.dir / f"{take:03d}.webm", "wb")
            self.files[take].write(data)
        except OSError as e:  # the stream matters more
            print(f"запись прервалась: {e}", flush=True)
            self.stop()

    def stop(self):
        self.dir = None
        for f in self.files.values():
            f.close()
        self.files = {}


class Archive:
    """Presses what the streams have left, one after another."""

    def __init__(self):
        self.now = None  # the record of the stream that is on

    def begin(self):
        self.now = Record()
        self.now.start()
        return self.now

    def end(self, keep=True):
        old, self.now = self.now, None
        if not old:
            return
        left = old.dir
        old.stop()
        if left and not keep:  # the stream has not begun: nobody has seen it
            shutil.rmtree(left, ignore_errors=True)

    async def watch(self):
        while True:
            for left in sorted(RAW.glob("*")):
                if self.now and left == self.now.dir:
                    continue
                try:
                    await self.press(left)
                except Exception as e:  # it stays where it is, the stream goes on
                    print(f"запись {left.name}: {e}", flush=True)
                    await asyncio.sleep(60)
            await asyncio.sleep(5)

    async def press(self, left):
        takes = [p for p in sorted(left.glob("*.webm")) if p.stat().st_size]
        if not takes:
            shutil.rmtree(left)
            return
        parts = left / "parts.txt"
        parts.write_text("".join(f"file '{p.name}'\n" for p in takes), encoding="utf-8")
        done, half = KEPT / f"{left.name}.mp4", left / "whole.part"
        code, _, told = await run(
            "-loglevel", "error", "-y", "-fflags", "+genpts", "-f", "concat", "-i", parts,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-r", "30",
            "-af", "aresample=async=1000:first_pts=0", "-c:a", "aac", "-b:a", "128k", "-ac", "2",
            "-movflags", "+faststart", "-f", "mp4", half)
        if code:
            raise RuntimeError(told.strip().splitlines()[-1] if told.strip() else code)
        size = half.stat().st_size
        half.replace(done)
        shutil.rmtree(left)
        print(f"запись готова: {done.name}, {size / 1024 ** 2:.0f} МБ", flush=True)
