"""The table on air in Telegram: a second page films the table's tab, ffmpeg sends the film.

The address and the key of the live stream are the two lines of telegram-key.txt; Telegram shows
them to the admin who starts the stream "with another app". The key never goes to a log.
"""
import asyncio
import base64
from pathlib import Path

HERE = Path(__file__).parent
KEY = HERE / "telegram-key.txt"
STUDIO = "http://localhost/studio"  # answered by the browser itself, no server behind it
# The studio finds the table's tab by its title, once; after that it follows the tab through any page.
# The browser does not match a title in Russian, so the tab gets this one for the moment of the choice.
TAB = "vanessa-table"
FLAGS = [f"--auto-select-tab-capture-source-by-title={TAB}"]

FILM_JS = """(async () => {
  if (window.tab?.getVideoTracks()[0].readyState !== 'live') window.tab = await navigator.mediaDevices.getDisplayMedia({
    video: { frameRate: 30, width: 1920, height: 1080, cursor: 'never' },
    audio: { suppressLocalAudioPlayback: true, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  window.film?.state === 'recording' && window.film.stop();
  const film = window.film = new MediaRecorder(window.tab, {
    mimeType: 'video/webm;codecs=h264,opus', videoBitsPerSecond: 8000000, videoKeyFrameIntervalDuration: 2000 });
  const take = window.take = (window.take || 0) + 1;
  let last = Promise.resolve();
  film.ondataavailable = e => { last = last.then(async () => {
    const u = new Uint8Array(await e.data.arrayBuffer()); let s = '';
    for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768));
    await window.filmed(take, btoa(s)); }); };
  film.start(400);
  return { take, sound: window.tab.getAudioTracks().length, ...window.tab.getVideoTracks()[0].getSettings() };
})()"""


def target():
    """The two lines of the key file as one address; empty until the owner fills them in."""
    lines = [x.strip() for x in KEY.read_text(encoding="utf-8-sig").splitlines() if x.strip()] if KEY.exists() else []
    if len(lines) < 2 or not lines[0].startswith(("rtmp://", "rtmps://")):
        return ""
    return lines[0].rstrip("/") + "/" + lines[1]


def command(to):
    import imageio_ffmpeg
    return [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "warning", "-nostats", "-progress", "pipe:1",
            "-analyzeduration", "1000000", "-f", "matroska", "-i", "pipe:0",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30", "-g", "60", "-bf", "0",
            "-b:v", "3500k", "-maxrate", "3500k", "-bufsize", "7000k",
            "-af", "aresample=async=1000:first_pts=0", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-f", "flv", to]


class Air:
    def __init__(self, ctx, table, record):
        self.ctx = ctx
        self.table = table  # its page
        self.record = record
        self.sender = self.job = None
        self.take = 0
        self.going = asyncio.Event()

    async def open(self):
        self.page = await self.ctx.new_page()
        await self.page.route(STUDIO, lambda r: r.fulfill(content_type="text/html", body="<title>studio</title>"))
        await self.page.goto(STUDIO)
        await self.page.expose_function("filmed", self.filmed)
        self.cdp = await self.ctx.new_cdp_session(self.page)

    async def filmed(self, take, part):
        part = base64.b64decode(part)
        self.record.write(take, part)
        if take != self.take or self.sender is None or self.sender.returncode is not None:
            return
        try:
            self.sender.stdin.write(part)
            await self.sender.stdin.drain()
        except ConnectionError:
            pass  # the sender has gone, run() starts another one

    async def send(self, to):
        """One go: until the sender stops."""
        self.sender = await asyncio.create_subprocess_exec(
            *command(to), stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        self.take += 1
        # The browser lets a page film only after a person's click; this counts as one.
        await self.table.evaluate("t => { document.title = t }", TAB)
        try:
            r = await asyncio.wait_for(self.cdp.send("Runtime.evaluate", {
                "expression": FILM_JS, "awaitPromise": True, "returnByValue": True, "userGesture": True}), 15)
        except asyncio.TimeoutError:
            r = {"exceptionDetails": {"exception": {"description": "вкладка со столом не нашлась"}}}
        if "exceptionDetails" in r:
            self.sender.kill()
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", "не снимается"))
        got = r["result"]["value"]
        print(f"эфир: снимаю {got['width']}x{got['height']}, звук {'есть' if got['sound'] else 'НЕТ'}", flush=True)
        progress = asyncio.create_task(self.progress(self.sender))
        async for line in self.sender.stderr:
            print("ffmpeg:", line.decode(errors="replace").strip().replace(to, "<эфир>").replace(to.rsplit("/", 1)[-1], "<ключ>"), flush=True)
        await self.sender.wait()
        await progress

    async def progress(self, sender):
        """The sender reports how much has gone out: nothing goes with a wrong key or address."""
        async for line in sender.stdout:
            name, _, value = line.decode(errors="replace").strip().partition("=")
            if name == "total_size" and value.isdigit() and int(value) > 100_000:
                self.going.set()

    async def start(self):
        """Comes back when the film is really leaving."""
        await self.open()
        self.job = asyncio.create_task(self.run())
        try:
            await asyncio.wait_for(self.going.wait(), 25)
        except asyncio.TimeoutError:
            raise RuntimeError("Telegram не принимает видео, смотри журнал на ноутбуке") from None

    async def stop(self):
        if self.job:
            self.job.cancel()
            await asyncio.gather(self.job, return_exceptions=True)
        if self.sender and self.sender.returncode is None:
            self.take += 1  # what the page still sends is late
            self.sender.stdin.close()
            try:
                await asyncio.wait_for(self.sender.wait(), 4)
            except asyncio.TimeoutError:
                self.sender.kill()

    async def run(self):
        while True:
            try:
                await self.send(target())
            except Exception as e:  # the table must live on without the air
                print(f"эфир: {e}", flush=True)
            print("эфир прервался, пробую снова", flush=True)
            await asyncio.sleep(5)
