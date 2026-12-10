"""The notes page: every scene of a finished film on one page, and notes left on its frames.

The page (127.0.0.1 only) lays the film out by the scenes in the video's timeline: a strip with every scene to scale,
and a card per scene that plays just that scene. Opening a scene gives a large player with frame stepping, a
filmstrip (a frame a second) and a notes panel: a note takes the frame on screen (time, frame number, which film),
and can carry a drawing on that frame at full size.

Notes live with the video's code, in <video>/notes/: notes.json and the frame images (frames/n<N>.jpg). A note
belongs to the film it was left on (a fingerprint of the file's content); the page edits only the notes on the film
it shows and lists those on other films read-only. Note numbers never repeat within a video.
"""
import base64
import hashlib
import json
import math
import re
import shutil
import subprocess
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import films
from .errors import EVError
from .timeline import language
from .video import Video

PORT = 8656
TEMPLATE = Path(__file__).with_name("notes.html")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
THUMB_STEP = 1.0     # seconds between filmstrip frames
THUMB_WIDTH = 320
POSTER_WIDTH = 960
MAX_BODY = 40 * 1024 * 1024
NOTE_ID_RE = re.compile(r"n[0-9]+")                        # whole strings only: fullmatch, never `$`
NOTE_IMAGE_RE = re.compile(r"(frames/n[0-9]+(?:-marked)?\.jpg)")
KEY_BYTES = 1 << 20  # a film's fingerprint reads this much from each end of the file
FRAME_CACHE = 200          # full-size frames kept in the work folder (the newest)
KEEP_OTHER_ASSETS = 3     # other films' filmstrips kept
FRESH_ASSETS = 3600       # seconds: a folder this new may be a filmstrip another page is still making


def _note_id(nid) -> bool:
    return bool(NOTE_ID_RE.fullmatch(str(nid)))


def _note_image(path) -> str | None:
    """path when it names a note's frame image (frames/n<N>[-marked].jpg), else None."""
    return path if isinstance(path, str) and NOTE_IMAGE_RE.fullmatch(path) else None


def clock(t: float) -> str:
    """m:ss.s, as the page shows times."""
    t = max(0.0, t)
    m = int(t // 60)
    return f"{m}:{t - m * 60:04.1f}"


def trusted_host(header: str | None) -> bool:
    """Only this computer's own names: a site whose domain points here (DNS rebinding) cannot drive the page."""
    if not header:
        return False
    host = header.rsplit(":", 1)[0] if not header.endswith("]") else header
    return host in LOCAL_HOSTS


def _tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise EVError(f"{name} not found: install ffmpeg, then run `doctor`")
    return found


def _run(cmd: list[str], what: str) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        tail = (r.stderr.strip().splitlines() or ["no output"])[-1]
        raise EVError(f"{what} failed: {tail}")
    return r


# --- the film and its scenes ---------------------------------------------------------------------------------------

def pick_film(video: Video, lang: str | None, mp4: Path | None) -> Path:
    """The given film, else the newest of this language, by modification time: any film in any of the language's
    film folders (video.mp4, video.music.mp4, an `--as` round), and in the results folder itself its rough cuts and
    the flat layout's films (<name>[.<lang>][.music|.rough].mp4). A render still being written (.part.mp4) is never
    shown."""
    if mp4 is not None:
        file = Path(mp4).expanduser().resolve()
        if not file.is_file():
            raise EVError(f"{file} does not exist")
        return file
    code = language(video, lang)
    suffix = video.lang_suffix(code)
    others = [f".{c}" for c in video.languages if c != code]
    found = []
    for f in video.results.glob(f"{video.slug}*.mp4") if video.results.is_dir() else []:
        if f.stem.endswith(".part"):
            continue
        stem = f.stem.removesuffix(".music").removesuffix(".rough")
        if not f.is_file() or (suffix and not stem.endswith(suffix)):
            continue
        if not suffix and any(stem.endswith(o) for o in others):
            continue
        found.append(f)
    for folder in films.folders(video, code):
        found += [f for f in folder.glob("*.mp4") if f.is_file() and not f.stem.endswith(".part")]
    if not found:
        raise EVError(f"no film of {video.slug} yet in {video.results}: run `render {video.slug} final"
                      + (f" --lang {code}" if suffix else "") + "`, or pass --video <film.mp4>")
    return max(found, key=lambda f: (f.stat().st_mtime, f.name))


def render_key(file: Path) -> str | None:
    """A fingerprint of a film's content: its size and its first and last MiB (where an MP4 keeps its index), so a
    film keeps its key when moved or touched and gets a new one when rendered again. None when the file is gone."""
    try:
        size = file.stat().st_size
        h = hashlib.sha1(str(size).encode())
        with file.open("rb") as f:
            h.update(f.read(KEY_BYTES))
            if size > 2 * KEY_BYTES:
                f.seek(size - KEY_BYTES)
            h.update(f.read(KEY_BYTES))
    except OSError:
        return None
    return h.hexdigest()[:12]


def film_facts(file: Path) -> dict:
    r = _run([_tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(file)],
             f"reading {file.name}")
    info = json.loads(r.stdout)
    video = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if video is None:
        raise EVError(f"{file.name} has no video stream")
    num, den = (int(x) for x in video.get("avg_frame_rate", "30/1").split("/"))
    return {"duration": round(float(info["format"]["duration"]), 3), "fps": round(num / den, 3) if den else 30.0,
            "size": [int(video["width"]), int(video["height"])]}


def scenes_from_timeline(video: Video, lang: str | None, duration: float) -> list[dict]:
    """[{id, title, from, to}] in seconds: each scene runs to the next one's start, the last to the end of the film;
    only what the film shows."""
    code = language(video, lang)
    f = video.timeline_path(code)
    if not f.is_file():
        raise EVError(f"no {f.name} yet: run `timeline {video.slug}" + (f" --lang {code}" if code != video.primary else "")
                      + "` first")
    try:
        tl = json.loads(f.read_text(encoding="utf-8"))
        fps = float(tl["fps"])
        starts = [(sc["id"], str(sc.get("title") or ""), int(sc["start"]) / fps) for sc in tl["scenes"]]
    except (ValueError, KeyError, TypeError) as e:
        raise EVError(f"{f}: not a valid timeline ({e})") from None
    out = []
    for i, (sid, title, start) in enumerate(starts):
        end = starts[i + 1][2] if i + 1 < len(starts) else duration
        a, b = start, min(end, duration)
        if b - a > 0.05:
            out.append({"id": sid, "title": title or f"Scene {sid}", "from": round(a, 3), "to": round(b, 3)})
    if not out:
        raise EVError(f"the film shows none of the scenes in {f.name}: is it the film of this language?")
    return out


# --- the filmstrip -------------------------------------------------------------------------------------------------

def prune_assets(folder: Path, key: str, now: float | None = None) -> None:
    """Delete old films' filmstrips, keeping this one, the KEEP_OTHER_ASSETS newest others and any made in the last
    hour (another page, such as a second language of the same video, may be using or still making it)."""
    now = time.time() if now is None else now
    others = sorted((d for d in folder.iterdir() if d.is_dir() and d.name != key),
                    key=lambda d: d.stat().st_mtime, reverse=True)
    for old in others[KEEP_OTHER_ASSETS:]:
        if now - old.stat().st_mtime > FRESH_ASSETS:
            shutil.rmtree(old, ignore_errors=True)


def build_assets(folder: Path, file: Path, sections: list[dict]) -> dict:
    """The filmstrip (a frame every THUMB_STEP s of the film) and a poster per scene, made once per film."""
    stat = file.stat()
    key = hashlib.sha1(f"{file}|{stat.st_size}|{stat.st_mtime_ns}|{[s['from'] for s in sections]}".encode()).hexdigest()[:10]
    out = folder / key
    done = out / "ready.json"
    if done.is_file():
        return json.loads(done.read_text(encoding="utf-8"))
    if out.exists():
        shutil.rmtree(out)
    (out / "thumbs").mkdir(parents=True)
    (out / "posters").mkdir()
    ffmpeg = _tool("ffmpeg")
    _run([ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-i", str(file), "-an",
          "-vf", f"fps=1/{THUMB_STEP},scale={THUMB_WIDTH}:-2", "-q:v", "5", str(out / "thumbs" / "%05d.jpg")],
         f"filmstrip for {file.name}")
    thumbs = sorted(p.name for p in (out / "thumbs").glob("*.jpg"))
    for i, s in enumerate(sections):
        mid = (s["from"] + s["to"]) / 2
        _run([ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-ss", f"{mid:.3f}", "-i", str(file), "-frames:v", "1",
              "-vf", f"scale={POSTER_WIDTH}:-2", "-q:v", "4", str(out / "posters" / f"{i + 1:02d}.jpg")],
             f"poster for scene {s['id']}")
    # the addresses carry the key: a filmstrip of another film never answers for this one from the browser's cache
    assets = {"key": key, "thumbs": [{"t": round(k * THUMB_STEP, 3), "src": f"a/{key}/thumbs/{name}"}
                                     for k, name in enumerate(thumbs)],
              "posters": [f"a/{key}/posters/{i + 1:02d}.jpg" for i in range(len(sections))]}
    done.write_text(json.dumps(assets), encoding="utf-8")
    prune_assets(folder, key)
    return assets


def grab_frame(file: Path, n: int, fps: float, out: Path) -> Path:
    """Frame n of the film, full size, as PNG (the first frame at or after a quarter frame before n's time)."""
    if not out.is_file():
        out.parent.mkdir(parents=True, exist_ok=True)
        at = max(0.0, (n - 0.25) / fps)
        _run([_tool("ffmpeg"), "-nostdin", "-loglevel", "error", "-y", "-ss", f"{at:.4f}", "-i", str(file),
              "-frames:v", "1", str(out)], f"frame {n} of {file.name}")
    return out


# --- the notes -----------------------------------------------------------------------------------------------------

def read_notes(video: Video) -> list[dict]:
    """Every note of the video, from <video>/notes/notes.json ([] when there is none)."""
    return Notes(video.dir / "notes").all()


class Notes:
    """<video>/notes/notes.json and its frame images."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.file = folder / "notes.json"
        self.lock = threading.Lock()

    def _data(self) -> dict:
        if not self.file.is_file():
            return {}
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))
        except ValueError as e:
            raise EVError(f"{self.file}: not valid JSON ({e})") from None

    def all(self) -> list[dict]:
        return self._data().get("notes", [])

    def _next(self, notes: list[dict]) -> int:
        """Past every number used here: in notes.json, in any frame image left under notes/, and past the stored
        counter (so a deleted note's number is not reused)."""
        seen = [int(x.get("n") or 0) for x in notes] + [int(self._data().get("next") or 1) - 1]
        seen += [int(m[1]) for f in self.folder.rglob("n*.jpg") if (m := re.match(r"^n([0-9]+)", f.name))]
        return 1 + max(seen, default=0)

    def _write(self, notes: list[dict], next_n: int | None = None) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        stored = int(self._data().get("next") or 1)
        next_n = max(next_n or 1, stored, 1 + max((int(x.get("n") or 0) for x in notes), default=0))
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"notes": notes, "next": next_n}, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.file)

    @staticmethod
    def _decoded(data_url) -> bytes | None:
        """The JPEG bytes of a data URL (None when there is none); raises on anything else."""
        if not data_url:
            return None
        head, _, b64 = str(data_url).partition(",")
        if head != "data:image/jpeg;base64":
            raise EVError("a frame image must be a JPEG data URL")
        try:
            return base64.b64decode(b64, validate=True)
        except ValueError:
            raise EVError("a frame image must be a JPEG data URL") from None

    def _image(self, name: str, data: bytes | None) -> str | None:
        if data is None:
            return None
        (self.folder / "frames").mkdir(parents=True, exist_ok=True)
        (self.folder / "frames" / name).write_bytes(data)
        return f"frames/{name}"

    def _grabbed(self, nid: str, frame: int, grab) -> str:
        """The frame alone, full size, as JPEG (grab(n) gives its PNG)."""
        (self.folder / "frames").mkdir(parents=True, exist_ok=True)
        out = self.folder / "frames" / f"{nid}.jpg"
        _run([_tool("ffmpeg"), "-nostdin", "-loglevel", "error", "-y", "-i", str(grab(frame)), "-q:v", "3", str(out)],
             f"frame image for note {nid}")
        return f"frames/{nid}.jpg"

    def add(self, body: dict, source: dict, fps: float, sections: list[dict], grab=None) -> dict:
        """A note on the frame `body["frame"]` of source ({file, label, key}: the film on the page)."""
        text = str(body.get("text") or "").strip()
        drawing = body.get("drawing") or []
        if not isinstance(drawing, list):
            raise EVError("a note's drawing must be a list of strokes")
        if not text and not drawing:
            raise EVError("a note needs words or a drawing")
        frame = int(body["frame"])
        if frame < 0:
            raise EVError("frame must be 0 or more")
        marked = self._decoded(body.get("marked"))  # checked before the frame is grabbed: no orphan image
        when = round(frame / fps, 3)
        section = next((s for s in sections if s["from"] <= when < s["to"]), sections[-1])
        with self.lock:
            notes = self.all()
            n = self._next(notes)
            nid = f"n{n}"
            note = {"id": nid, "n": n, "at": datetime.now().isoformat(timespec="seconds"), "section": section["id"],
                    "title": section["title"], "time": when, "frame": frame, "fps": fps, "render": source["label"],
                    "render_file": Path(source["file"]).name, "key": source.get("key"), "text": text,
                    "drawing": drawing, "image": self._grabbed(nid, frame, grab) if grab else None,
                    "marked": self._image(f"{nid}-marked.jpg", marked)}
            notes.append(note)
            self._write(notes, n + 1)
        return note

    def _find(self, notes: list[dict], nid: str) -> dict:
        note = next((x for x in notes if x.get("id") == nid), None) if _note_id(nid) else None
        if note is None:
            raise EVError(f"no note {nid!r}")
        return note

    def edit(self, nid: str, text: str) -> dict:
        with self.lock:
            notes = self.all()
            note = self._find(notes, nid)
            if not str(text).strip() and not note["drawing"]:
                raise EVError("a note needs words or a drawing")
            note["text"] = str(text).strip()
            self._write(notes)
        return note

    def delete(self, nid: str) -> None:
        with self.lock:
            notes = self.all()
            note = self._find(notes, nid)
            # the file names come from the note's id (checked by _find), never from paths stored in notes.json
            for name in (f"{note['id']}.jpg", f"{note['id']}-marked.jpg"):
                (self.folder / "frames" / name).unlink(missing_ok=True)
            self._write([x for x in notes if x["id"] != nid])


def describe(notes: list[dict], folder: Path) -> str:
    """The notes as Claude reads them: scene, time, frame of which film, the words, the images."""
    out = []
    for x in notes:  # notes.json may have been edited by hand: every field may be missing
        try:
            when = clock(float(x.get("time") or 0))
        except (TypeError, ValueError):
            when = "?"
        out.append(f"{x.get('id', '?')} · scene {x.get('section', '?')} {x.get('title', '')} · {when} · frame "
                   f"{x.get('frame', '?')} of {x.get('render', '?')} ({x.get('render_file', '?')})")
        out.append(f"  {json.dumps(x['text'], ensure_ascii=False)}" if x.get("text") else "  (a drawing, no words)")
        if x.get("marked"):
            out.append(f"  drawn on: {folder / x['marked']}")
        if x.get("image"):
            out.append(f"  the frame: {folder / x['image']}")
    return "\n".join(out)


# --- the server ----------------------------------------------------------------------------------------------------

class NotesPage:
    def __init__(self, video: Video, lang: str | None, mp4: Path | None = None, log=print):
        self.video = video
        self.lang = language(video, lang)
        file = pick_film(video, self.lang, mp4)
        self.source = {"file": file, "label": films.key(video, file), "key": render_key(file)}
        self.facts = film_facts(file)
        self.sections = scenes_from_timeline(video, self.lang, self.facts["duration"])
        self.build = video.work / "notes-page"
        log(f"preparing the filmstrip of {file.name} ({len(self.sections)} scenes)…")
        self.assets = build_assets(self.build, file, self.sections)
        self.notes = Notes(video.dir / "notes")

    def _shown(self, note: dict) -> dict | None:
        """A note as the page shows it: `src` is its picture's address, which changes whenever the picture does.
        notes.json may have been edited by hand: the numbers the page writes into its markup are coerced, and a note
        whose id is not n<N> is left out."""
        if not _note_id(note.get("id")):
            return None
        for k, cast in (("frame", int), ("time", float), ("fps", float), ("n", int), ("section", int)):
            try:
                value = cast(note.get(k) or 0)
                note = {**note, k: value if math.isfinite(value) else 0}  # Infinity / NaN would break the page's JSON
            except (TypeError, ValueError, OverflowError):
                note = {**note, k: 0}
        img = note.get("marked") or note.get("image")
        src = None
        if _note_image(img):
            file = self.notes.folder / img
            src = f"/notes/{img}?v={file.stat().st_mtime_ns if file.is_file() else 0}"
        return {**note, "src": src}

    def my_notes(self) -> list[dict]:
        return [y for x in self.notes.all() if x.get("key") == self.source["key"] and (y := self._shown(x))]

    def earlier(self) -> list[dict]:
        """Notes on other films of this video, read-only."""
        return [y for x in self.notes.all() if x.get("key") != self.source["key"] and (y := self._shown(x))]

    def state(self) -> dict:
        return {"id": self.video.slug, "title": str(self.video.cfg.get("title") or self.video.slug),
                "render": self.source["label"], "key": self.source["key"], **self.facts, "sections": self.sections,
                "thumbs": self.assets["thumbs"], "posters": self.assets["posters"], "notes": self.my_notes(),
                "earlier": self.earlier()}

    def page(self) -> str:
        title = str(self.video.cfg.get("title") or self.video.slug).replace("&", "&amp;").replace("<", "&lt;")
        return TEMPLATE.read_text(encoding="utf-8").replace("{{TITLE}}", title)

    def frame(self, n: int) -> Path:
        if not 0 <= n <= round(self.facts["duration"] * self.facts["fps"]):
            raise EVError(f"no frame {n} in {self.source['label']}")
        folder = self.build / self.assets["key"] / "frames"
        out = grab_frame(self.source["file"], n, self.facts["fps"], folder / f"{n}.png")
        keep = sorted((f for f in folder.glob("*.png")), key=lambda f: f.stat().st_mtime, reverse=True)
        for old in keep[FRAME_CACHE:]:
            if old != out:
                old.unlink(missing_ok=True)
        return out

    def act(self, body: dict) -> dict:
        action = body.get("action")
        if body.get("page") and body["page"] != self.source["key"]:
            raise EVError(f"this page was opened on another film; the page now shows {self.source['label']} (reload it)")
        if action in ("edit", "delete") and not any(x["id"] == body.get("id") and x.get("key") == self.source["key"]
                                                    for x in self.notes.all()):
            raise EVError(f"note {body.get('id')!r} is not on {self.source['label']}: it can be read here, not changed")
        if action == "add":
            note = self.notes.add(body, self.source, self.facts["fps"], self.sections, grab=self.frame)
            return {"note": self._shown(note), "notes": self.my_notes()}
        if action == "edit":
            self.notes.edit(body.get("id"), body.get("text", ""))
        elif action == "delete":
            self.notes.delete(body.get("id"))
        else:
            raise EVError(f"unknown action {action!r}")
        return {"notes": self.my_notes()}


def _range_of(header: str | None, size: int) -> tuple[int, int] | None:
    m = re.match(r"bytes=(\d*)-(\d*)$", header or "")
    if not m or (not m[1] and not m[2]):
        return None
    if m[1]:
        a, b = int(m[1]), int(m[2]) if m[2] else size - 1
    else:
        a, b = max(0, size - int(m[2])), size - 1
    return (a, min(b, size - 1)) if a < size and a <= b else None  # a backwards range is ignored: the whole file


def send_file(handler: BaseHTTPRequestHandler, file: Path, kind: str, cache: str = "no-store") -> None:
    """A file, in byte ranges when asked (players seek with them). Only addresses that can never mean another file
    (the filmstrip's, which carry the film's key) are cached."""
    if not file.is_file():
        return handler.send_error(404)
    size = file.stat().st_size
    span = _range_of(handler.headers.get("Range"), size)
    a, b = span if span else (0, size - 1)
    handler.send_response(206 if span else 200)
    handler.send_header("Content-Type", kind)
    handler.send_header("Accept-Ranges", "bytes")
    handler.send_header("Content-Length", str(b - a + 1))
    if span:
        handler.send_header("Content-Range", f"bytes {a}-{b}/{size}")
    handler.send_header("Cache-Control", cache)
    handler.end_headers()
    try:
        with file.open("rb") as f:
            f.seek(a)
            left = b - a + 1
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                handler.wfile.write(chunk)
                left -= len(chunk)
    except (BrokenPipeError, ConnectionResetError):
        pass   # the player moved on and dropped the request


def make_handler(app: NotesPage):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            # a page of another site must not make this one work (ffmpeg, disk): only this page, or a typed address
            if not trusted_host(self.headers.get("Host")) or self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
                return self.send_error(403)
            route, _, query = self.path.partition("?")
            q = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            try:
                if route == "/":
                    return self.send_bytes(app.page().encode("utf-8"), "text/html; charset=utf-8")
                if route == "/api/state":
                    return self.send_json(app.state())
                if route == "/api/render":         # the page checks it when it comes back into view
                    return self.send_json({"render": app.source["label"], "key": app.source["key"]})
                if route == "/video":
                    if q.get("r") != app.source["key"]:
                        return self.send_error(409, "this page was opened on another film (reload it)")
                    return self.send_file(app.source["file"], "video/webm" if app.source["file"].suffix == ".webm"
                                          else "video/mp4")
                if route == "/frame":
                    if q.get("r") != app.source["key"]:
                        raise EVError("this page was opened on another film (reload it)")
                    return self.send_file(app.frame(int(q.get("n", "-1"))), "image/png")
                m = re.match(r"^/a/([0-9a-f]+)/(thumbs|posters)/([0-9]+\.jpg)$", route)
                if m and m[1] == app.assets["key"]:
                    return self.send_file(app.build / m[1] / m[2] / m[3], "image/jpeg", "max-age=3600, immutable")
                img = _note_image(route.removeprefix("/notes/")) if route.startswith("/notes/") else None
                if img:
                    return self.send_file(app.notes.folder / img, "image/jpeg", "no-cache")
            except (EVError, ValueError) as e:
                return self.send_json({"error": str(e)}, 400)
            self.send_error(404)

        def do_POST(self):
            if not trusted_host(self.headers.get("Host")) or self.path != "/api/notes":
                return self.send_error(403)
            port = self.server.server_address[1]
            if self.headers.get("Origin") not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
                return self.send_error(403)
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0:  # never read to the end of a connection the browser keeps open
                return self.send_json({"error": "a request needs its Content-Length"}, 400)
            if length > MAX_BODY:
                return self.send_json({"error": "too large"}, 413)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise EVError("expected a JSON object")
                answer, status = app.act(body), 200
            except (EVError, ValueError, KeyError, TypeError) as e:
                answer, status = {"error": str(e)}, 400
            self.send_json(answer, status)

        def send_json(self, data, status: int = 200) -> None:
            self.send_bytes(json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json", status)

        def send_file(self, file: Path, kind: str, cache: str = "no-store") -> None:
            send_file(self, file, kind, cache)

        def send_bytes(self, body: bytes, kind: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return Handler


def make_server(app: NotesPage, port: int = PORT) -> ThreadingHTTPServer:
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    except OSError as e:
        raise EVError(f"port {port} is busy ({e.strerror}): pass --port <another>") from e
    server.daemon_threads = True
    return server


def serve(video: Video, lang: str | None, mp4: Path | None, port: int = PORT, open_browser: bool = False) -> None:
    app = NotesPage(video, lang, mp4)
    server = make_server(app, port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"notes page for {app.source['file'].name}: {url} (Ctrl-C stops it)", flush=True)
    print(f"notes go to {app.notes.folder}", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
