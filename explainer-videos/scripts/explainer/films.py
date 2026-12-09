"""One folder per finished film, with everything about that film inside, under the video's results folder:

    <results>/<slug>/<date>_<language>_<voice>[_<tag>]/
        video.mp4                the film to upload (`render <slug> final`)
        video.music.mp4          the same film with a music bed (`render <slug> music`)
        <name>.mp4               a round rendered with `--as <name>` (and its <name>.music.mp4)
        captions.srt, captions.vtt, description.txt, pinned-comment.txt
        thumbnail.jpg            the first thumbnail in thumbs.tsx; thumbnail-b.jpg, thumbnail-c.jpg … the others
        youtube/                 index.html (the copy page), thumbnail previews, earlier-thumbs/

<date> is the local date of the final render; <voice> the narrator's name (video.yaml's `films: {<code>: {voice:}}`,
else `voice: {name:}` without its description, else the voice's id); <tag> the language's optional
`films: {<code>: {tag:}}`, left out when unset. A final render on another day starts a new folder; every other
command uses the newest folder of the language, voice and tag that holds the film it needs.

Videos made before 0.2.0 keep their flat layout (<slug>[.<lang>].mp4 and youtube/<file>[.<lang>].<ext> in the
results folder): it is read and written as before until `tidy` moves it into film folders."""
import datetime as dt
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .errors import EVError
from .timeline import language
from .video import Video

FILM = "video"
PREVIEWS = (320, 168)          # widths of the thumbnail previews: a feed card and the side list
EARLIER = "earlier-thumbs"     # where `youtube thumbs` moves the previous round's thumbnails
KEYS_FILE = "thumbnail-keys.txt"  # in youtube/: which thumbs.tsx key each thumbnail-<x>.jpg was made from
MOVES = "MOVES.md"
FOLDER = re.compile(r"(\d{4}-\d{2}-\d{2})_([^_]+)_(.+)")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
THUMB = re.compile(r"thumbnail(?:-[a-z0-9]+)?\.jpg")


def today() -> dt.date:
    """The local date: a film rendered at 23:30 belongs to that evening's folder."""
    return dt.date.today()


def clean(text) -> str:
    """A voice's name or a tag as one part of a folder name: letters (accents kept), digits and single hyphens;
    spaces and underscores become hyphens, anything else is dropped."""
    s = unicodedata.normalize("NFC", str(text or "")).strip()
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"[^\w-]", "", s).replace("_", "")
    return re.sub(r"-{2,}", "-", s).strip("-")


def check_name(name: str | None) -> None:
    """An `--as` name is a file name in the film's folder, never a path out of it."""
    if name is not None and (not NAME.fullmatch(name) or ".." in name):
        raise EVError(f"--as '{name}' is not a film name: use letters, digits, dots, hyphens and underscores, "
                      "like round-3")


def _settings(video: Video, code: str) -> dict:
    raw = video.cfg.get("films") or {}
    if not isinstance(raw, dict) or not all(v is None or isinstance(v, dict) for v in raw.values()):
        raise EVError(f"{video.dir / 'video.yaml'}: `films:` maps a language to its settings, like "
                      "`films: {pt-BR: {voice: Lucas, tag: casual}}`")
    return raw.get(code) or {}


def voice_label(video: Video, code: str) -> str:
    own = _settings(video, code).get("voice")
    v = video.voice
    name = own or str(v.get("name") or "").split(" - ", 1)[0] or v.get("id") or ""
    return clean(name) or "voice"


def tag(video: Video, code: str) -> str:
    return clean(_settings(video, code).get("tag") or "")


def _tail(video: Video, code: str) -> str:
    return "_".join(filter(None, [clean(code), voice_label(video, code), tag(video, code)]))


def folder_name(video: Video, code: str, day: dt.date) -> str:
    return f"{day.isoformat()}_{_tail(video, code)}"


def _thumb_stem(i: int) -> str:
    return "thumbnail" if i == 0 else f"thumbnail-{chr(ord('a') + i)}" if i < 26 else f"thumbnail-{i + 1}"


@dataclass(frozen=True)
class Place:
    """Where one finished film and its YouTube package live: a film folder, or (flat) the results folder of 0.1.x."""
    video: Video
    code: str
    dir: Path
    flat: bool = False

    def film(self, name: str | None = None) -> Path:
        if self.flat:
            return self.video.flat_film(self.code, name)
        return self.dir / f"{name or FILM}.mp4"

    def music(self, name: str | None = None) -> Path:
        return self.film(name).with_suffix(".music.mp4")

    @property
    def youtube(self) -> Path:
        """The copy page, the thumbnail previews and earlier-thumbs/ (flat: the whole package)."""
        return self.dir / "youtube"

    def _package(self, stem: str, ext: str) -> Path:
        if self.flat:
            return self.youtube / f"{stem}{self.video.lang_suffix(self.code)}{ext}"
        return self.dir / f"{stem}{ext}"

    def captions(self, ext: str) -> Path:
        return self._package("captions", ext)

    @property
    def description(self) -> Path:
        return self._package("description", ".txt")

    @property
    def pinned(self) -> Path:
        return self._package("pinned" if self.flat else "pinned-comment", ".txt")

    def thumb(self, i: int, key: str) -> Path:
        """The i-th thumbnail (0: the recommended one), made from thumbs.tsx's element `key`."""
        return self._package(f"thumb-{key}", ".jpg") if self.flat else self.dir / f"{_thumb_stem(i)}.jpg"

    def preview(self, jpg: Path, width: int) -> Path:
        return self.youtube / f"{jpg.stem}.{width}.jpg"

    def thumb_keys(self) -> dict[str, str]:
        """{thumbnail file name: the thumbs.tsx key it was made from}."""
        if self.flat:
            pat = re.compile(r"thumb-([A-Za-z0-9-]+)" + re.escape(self.video.lang_suffix(self.code)) + r"\.jpg")
            return {f.name: m.group(1) for f in _files(self.youtube) if (m := pat.fullmatch(f.name))}
        f = self.youtube / KEYS_FILE
        lines = f.read_text(encoding="utf-8").splitlines() if f.is_file() else []
        return dict(line.split("\t", 1) for line in lines if "\t" in line)

    def thumbs(self) -> dict[str, list[Path]]:
        """{thumbnail file name: [the thumbnail, its previews]} of the current round."""
        widths = "|".join(map(str, PREVIEWS))
        if self.flat:
            pat = re.compile(r"(thumb-[A-Za-z0-9-]+" + re.escape(self.video.lang_suffix(self.code)) + r")"
                             + rf"(?:\.(?:{widths}))?\.jpg")
            out: dict[str, list[Path]] = {}
            for f in _files(self.youtube):
                if m := pat.fullmatch(f.name):
                    out.setdefault(f"{m.group(1)}.jpg", []).append(f)
            return out
        return {f.name: [f, *[p for w in PREVIEWS if (p := self.preview(f, w)).is_file()]]
                for f in _files(self.dir) if THUMB.fullmatch(f.name)}


def _files(folder: Path) -> list[Path]:
    return sorted(f for f in folder.iterdir() if f.is_file()) if folder.is_dir() else []


def key(video: Video, film: Path) -> str:
    """A film's name that tells it from every other film of the video: <folder>.<stem> for a film in a film folder,
    else its stem (the flat layout, a rough cut, a file elsewhere). Names its raw render, contact sheets and notes."""
    inside = film.parent.parent == video.results and FOLDER.fullmatch(film.parent.name)
    return f"{film.parent.name}.{film.stem}" if inside else film.stem


def folders(video: Video, code: str | None = None) -> list[Path]:
    """Every film folder of the video (or of one language, any voice and tag), newest first."""
    langs = {clean(c) for c in video.languages} if code is None else {clean(code)}
    found = [d for d in (video.results.iterdir() if video.results.is_dir() else [])
             if (m := FOLDER.fullmatch(d.name)) and m.group(2) in langs and d.is_dir()]
    return sorted(found, key=lambda d: d.name, reverse=True)


def places(video: Video, code: str) -> list[Place]:
    """The film folders of this language, voice and tag, newest first."""
    tail = "_" + _tail(video, code)
    return [Place(video, code, d) for d in folders(video, code) if d.name[10:] == tail]


def flat_place(video: Video, code: str) -> Place:
    return Place(video, code, video.results, flat=True)


def candidates(video: Video, code: str) -> list[Place]:
    return [*places(video, code), flat_place(video, code)]


def find(video: Video, lang: str | None, name: str | None = None) -> Place:
    """The newest folder of the language (its voice and tag as video.yaml names them) holding <name or video>.mp4;
    else the flat layout's <name or slug>[.<lang>].mp4."""
    code = language(video, lang)
    check_name(name)
    for p in candidates(video, code):
        if p.film(name).is_file():
            return p
    want = f"{name or FILM}.mp4"
    flag = (f" --lang {code}" if code != video.primary else "") + (f" --as {name}" if name else "")
    others = [d.name for d in folders(video, code) if d.name[10:] != "_" + _tail(video, code)]
    hint = (f" (folders of {code} with another voice or tag: {', '.join(others)}; `films:` and `voice:` in "
            "video.yaml name the one to use)") if others else ""
    raise EVError(f"no {want} for {code} ({_tail(video, code)}) in {video.results}: run `render {video.slug} final"
                  f"{flag}` first{hint}")


def published(video: Video) -> set[Path]:
    """Every published film of the video, in both layouts: video.mp4 and video.music.mp4 in each film folder, and the
    flat <slug>[.<lang>].mp4 and .music.mp4. Real paths, so a name that leads there by another way is caught."""
    out = {p for d in folders(video) for p in (d / f"{FILM}.mp4", d / f"{FILM}.music.mp4")}
    for code in video.languages:
        f = flat_place(video, code)
        out |= {f.film(), f.music()}
    return {p.resolve() for p in out}


def _take_voices(video: Video, code: str) -> set[str]:
    """The voice ids the language's timeline was cut from (its takes' .json), as far as they can be read."""
    try:
        tl = json.loads(video.timeline_path(code).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    ids = set()
    for sc in tl.get("scenes", []) if isinstance(tl, dict) else []:
        meta = (video.source / str(sc.get("audio") or "x")).with_suffix(".json")
        try:
            if vid := json.loads(meta.read_text(encoding="utf-8")).get("voice"):
                ids.add(str(vid))
        except (OSError, ValueError, AttributeError):
            continue
    return ids


def new_place(video: Video, code: str) -> Place:
    """Today's folder for a final render. When the language's takes were all recorded with another voice than the
    one video.yaml names, its own voice name must be given, or the folder would name the wrong narrator."""
    used, own = _take_voices(video, code), video.voice.get("id")
    if used and own and own not in used and not _settings(video, code).get("voice"):
        raise EVError(f"{code}'s takes were recorded with another voice ({', '.join(sorted(used))}) than video.yaml's "
                      f"`voice:`: add its name for the film's folder, as `films: {{{code}: {{voice: <its name>}}}}` in "
                      "video.yaml, then render again")
    return Place(video, code, video.results / folder_name(video, code, today()))


# ---- tidy: the flat layout into film folders ------------------------------------------------------------------------

def _flat_language(video: Video, stem: str) -> tuple[str, str] | None:
    """(language, stem without the language suffix) of a flat file's stem; None when it is a rough cut or a part."""
    if stem.endswith((".rough", ".part")) or ".part." in stem:
        return None
    others = [c for c in video.languages if c != video.primary]
    for c in sorted(others, key=len, reverse=True):
        if stem.endswith(f".{c}"):
            return c, stem[: -len(c) - 1]
    return video.primary, stem


def _film_dest(video: Video, base: str) -> str:
    """A flat film's name in its folder: <slug> -> video, <slug>.v<n> -> video.v<n>, any other --as name kept."""
    if base == video.slug:
        return FILM
    if m := re.fullmatch(re.escape(video.slug) + r"(\.v\d+)", base):
        return FILM + m.group(1)
    return base


def _plan(video: Video) -> tuple[list[tuple[Path, Path]], list[tuple[Path, str]]]:
    res, yt = video.results, video.results / "youtube"
    by_lang: dict[str, list[tuple[Path, str]]] = {}  # language -> [(file, its path inside the film folder)]
    for f in _files(res):
        if f.suffix != ".mp4":
            continue
        music = f.stem.endswith(".music")
        got = _flat_language(video, f.stem.removesuffix(".music"))
        if got:
            code, base = got
            by_lang.setdefault(code, []).append((f, _film_dest(video, base) + (".music" if music else "") + ".mp4"))
    widths = "|".join(map(str, PREVIEWS))
    for code in video.languages:
        sfx = re.escape(video.lang_suffix(code))
        mine = by_lang.setdefault(code, [])
        for f in _files(yt):
            if m := re.fullmatch(rf"(captions){sfx}\.(srt|vtt)|(description){sfx}\.txt|(pinned){sfx}\.txt", f.name):
                mine.append((f, {"captions": f"captions.{m.group(2)}", "description": "description.txt",
                                 "pinned": "pinned-comment.txt"}[m.group(1) or m.group(3) or m.group(4)]))
        keys = sorted({m.group(1) for f in _files(yt) if (m := re.fullmatch(rf"thumb-([A-Za-z0-9-]+){sfx}\.jpg", f.name))})
        for i, k in enumerate(keys):
            for f in _files(yt):
                if m := re.fullmatch(rf"thumb-{re.escape(k)}{sfx}(?:\.({widths}))?\.jpg", f.name):
                    stem = _thumb_stem(i)
                    mine.append((f, f"youtube/{stem}.{m.group(1)}.jpg" if m.group(1) else f"{stem}.jpg"))
        for f in _files(yt / EARLIER):
            if m := re.fullmatch(rf"(thumb-[A-Za-z0-9-]+){sfx}((?:\.(?:{widths}))?\.jpg)", f.name):
                mine.append((f, f"youtube/{EARLIER}/{m.group(1)}{m.group(2)}"))
    moves, kept = [], []
    for code, files in by_lang.items():
        if not files:
            continue
        # The folder's date is the flat film's (its render date); without one, the newest folder of the language a
        # tidy made before, else the newest of the files themselves.
        film, earlier = video.flat_film(code), places(video, code)
        if film.is_file() or not earlier:
            stamp = film.stat().st_mtime if film.is_file() else max(f.stat().st_mtime for f, _ in files)
            folder = res / folder_name(video, code, dt.date.fromtimestamp(stamp))
        else:
            folder = earlier[0].dir
        for f, rel in files:
            dst = folder / rel
            if dst.exists():
                kept.append((f, f"kept: {dst.relative_to(res).as_posix()} already exists"))
            else:
                moves.append((f, dst))
    return moves, kept


def tidy(video: Video, apply: bool = False) -> tuple[list[tuple[Path, Path]], list[tuple[Path, str]]]:
    """Move a flat (0.1.x) results folder into film folders: (moves, files kept where they are and why). Moves only,
    never over an existing file; rough cuts, _source/ and youtube/index.html stay. With apply, the moves are made and
    logged in MOVES.md in the results folder; without, nothing changes."""
    moves, kept = _plan(video)
    if not apply or not (moves or kept):
        return moves, kept
    res = video.results
    done = []
    for src, dst in moves:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():  # appeared since the plan: still never overwritten
            kept.append((src, f"kept: {dst.relative_to(res).as_posix()} already exists"))
            continue
        os.rename(src, dst)
        done.append((src, dst))
    for top in {d.relative_to(res).parts[0] for _, d in done}:
        _write_keys(Place(video, "", res / top), [(s, d) for s, d in done if d.relative_to(res).parts[0] == top])
    lines = [f"\n## tidy, {dt.datetime.now().isoformat(timespec='seconds')}\n"]
    lines += [f"- `{s.relative_to(res).as_posix()}` -> `{d.relative_to(res).as_posix()}`" for s, d in done]
    lines += [f"- `{s.relative_to(res).as_posix()}` {why}" for s, why in kept]
    log = res / MOVES
    head = "" if log.is_file() else "# Moves\n\nWhat `tidy` moved from the flat layout into film folders.\n"
    with open(log, "a", encoding="utf-8", newline="\n") as f:
        f.write(head + "\n".join(lines) + "\n")
    return done, kept


def _write_keys(place: Place, done: list[tuple[Path, Path]]) -> None:
    """Record which thumbs.tsx key each moved thumbnail came from (unless the folder already has a record)."""
    pairs = [(d.name, m.group(1)) for s, d in done
             if THUMB.fullmatch(d.name) and d.parent == place.dir and (m := re.match(r"thumb-([A-Za-z0-9-]+)", s.name))]
    f = place.youtube / KEYS_FILE
    if pairs and not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(f"{n}\t{k}\n" for n, k in sorted(pairs)), encoding="utf-8")
