"""The videos: whatever lands in videos/ becomes, by itself, something the stream's browser can play.

A file is taken when it has come whole. One the browser cannot play gets a copy in videos/.ready, which goes away
together with the file. What she sends out of a chat lies in videos/from-chat for the time of the show.
"""
import asyncio
import base64
import re
import subprocess
from pathlib import Path

VIDEOS = Path(__file__).parent / "videos"
CHAT = VIDEOS / "from-chat"
READY = VIDEOS / ".ready"
TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm"}
KINDS = {*TYPES, ".mkv", ".avi", ".wmv", ".flv", ".ts", ".m2ts", ".mpg", ".mpeg", ".3gp", ".ogv"}
COMING = {".part", ".crdownload", ".download", ".tmp"}  # what browsers call a file until it is whole


def clock(t):
    return f"{int(t) // 60}:{int(t) % 60:02d}"


async def run(*args, data=None):
    """One go of ffmpeg, after everything else the computer has to do: the stream must not stutter."""
    import imageio_ffmpeg
    p = await asyncio.create_subprocess_exec(
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", *map(str, args),
        stdin=asyncio.subprocess.PIPE if data else asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    try:
        out, told = await p.communicate(data)
    finally:
        if p.returncode is None:
            p.kill()
    return p.returncode, out, told.decode(errors="replace")


async def ffmpeg(*args, data=None):
    """What it writes to its output; empty when there is nothing to take, a silent video for one."""
    return base64.b64encode((await run("-loglevel", "error", *args, "pipe:1", data=data))[1]).decode()


async def sheet(path, start, length):
    """Twelve moments of the piece in one picture, each with its time."""
    step = max(1, length / 12)
    now = f"floor(t+{start:.2f})"
    label = rf"%{{eif\:floor({now}/60)\:d}}\:%{{eif\:mod({now}\,60)\:d\:2}}"
    return await ffmpeg(
        "-ss", f"{start:.2f}", "-t", f"{length:.2f}", "-i", path, "-an", "-vf",
        f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{step - 0.02:.2f})',"
        "scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2,"
        rf"drawtext=fontfile='C\:/Windows/Fonts/arialbd.ttf':text='{label}':x=5:y=h-25:fontsize=20:fontcolor=white:box=1:boxcolor=black:boxborderw=4,"
        "tile=3x4", "-frames:v", "1", "-fps_mode", "vfr", "-c:v", "mjpeg", "-q:v", "4", "-f", "image2pipe")


async def sound(path, start, length):
    return await ffmpeg("-ss", f"{start:.2f}", "-t", f"{length:.2f}", "-i", path,
                        "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", "-f", "mp3")


async def inside(path):
    """The picture's codec, whether a browser plays it, the sound's codec, the length in seconds."""
    told = (await run("-i", path))[2]
    video = re.search(r"Stream #.*?: Video: (\w+)(.*)", told)
    sound_in = re.search(r"Stream #.*?: Audio: (\w+)", told)
    at = re.search(r"Duration: (\d+):(\d\d):(\d\d)", told)
    kind = video[1] if video else ""
    plays = kind in ("vp8", "vp9", "av1") or kind == "h264" and bool(re.search(r"\byuvj?420p\b", video[2]))
    return kind, plays, sound_in[1] if sound_in else "", int(at[1]) * 3600 + int(at[2]) * 60 + int(at[3]) if at else 0


async def fit(path, copy):
    """The same film in a form the browser plays: the file itself or ``copy``; nothing when it is no video."""
    kind, plays, sound_in, length = await inside(path)
    if not kind:
        return None, 0
    if plays and length and path.suffix.lower() in TYPES and sound_in in ("", "aac", "mp3", "opus", "vorbis"):
        return path, length
    copy.parent.mkdir(parents=True, exist_ok=True)
    half = copy.with_name(copy.name + ".part")
    picture = ["-c:v", "copy"] if plays and kind != "vp8" else [
        "-vf", "scale=-2:'min(1080,trunc(ih/2)*2)'", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p"]
    voice = ["-c:a", "copy"] if sound_in in ("aac", "mp3", "opus") else ["-c:a", "aac", "-ac", "2", "-b:a", "160k"]
    code, _, told = await run("-loglevel", "error", "-y", "-i", path, "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn",
                              *picture, *voice, "-movflags", "+faststart", "-f", "mp4", half)
    if code:
        print(f"{path.name}: {told.strip().splitlines()[-1] if told.strip() else code}", flush=True)
        half.unlink(missing_ok=True)
        return None, 0
    half.replace(copy)
    return copy, (await inside(copy))[3]


class Shelf:
    """The owner's folder, looked over every few seconds."""

    def __init__(self):
        self.films = {}  # by name: what is known of it
        self.coming = []

    async def watch(self):
        while True:
            try:
                await self.scan()
            except Exception as e:  # one bad file must not take the stream down
                print(f"папка с роликами: {e}", flush=True)
            await asyncio.sleep(5)

    async def scan(self):
        VIDEOS.mkdir(exist_ok=True)
        here = {p.name: p for p in VIDEOS.iterdir() if p.is_file()}
        self.coming = [n for n, p in here.items() if p.suffix.lower() in COMING]
        self.films = {n: film for n, film in self.films.items() if n in here}
        for copy in READY.glob("*"):
            if copy.name.removesuffix(".mp4") not in here:
                try:
                    copy.unlink()
                except PermissionError:  # it is on the stream right now
                    pass
        for name, path in here.items():
            if path.suffix.lower() not in KINDS:
                continue
            st = path.stat()
            film = self.films.get(name)
            if not film or film["size"] != st.st_size:  # still growing, perhaps
                self.films[name] = {"size": st.st_size, "came": st.st_ctime, "state": "докачивается", "path": None, "length": 0}
            elif film["state"] == "докачивается":
                await self.take(path, film, st)

    async def take(self, path, film, st):
        film["state"] = "готовится"
        copy = READY / (path.name + ".mp4")
        if copy.exists() and copy.stat().st_mtime >= st.st_mtime:  # made before the program started anew
            film["path"], film["length"] = copy, (await inside(copy))[3]
        else:
            film["path"], film["length"] = await fit(path, copy)
        film["state"] = "готов" if film["path"] else "не открывается"
        print(f"ролик {film['state']}: {path.name}", flush=True)

    def names(self):
        return sorted(self.films, key=lambda n: -self.films[n]["came"])

    def tell(self):
        lines = [f"{i}. {n} — {clock(self.films[n]['length']) + ', ' if self.films[n]['length'] else ''}{self.films[n]['state']}"
                 for i, n in enumerate(self.names(), 1)]
        lines += [f"Ещё качается: {n}" for n in self.coming]
        return "\n".join(["На компьютере, новые сверху:", *lines]) if lines else "На компьютере роликов нет."

    def find(self, which):
        """By its number in the list, its name or a part of the name."""
        names = self.names()
        if which.isdigit() and 1 <= int(which) <= len(names):
            return names[int(which) - 1]
        return next((n for n in names if n == which), None) or next((n for n in names if which.casefold() in n.casefold()), None)
