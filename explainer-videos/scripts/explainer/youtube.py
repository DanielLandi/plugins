"""The YouTube package, written into the film's folder (films.py), beside the film it goes with: captions,
description, pinned comment, thumbnails and an offline page that lists them with Copy buttons.

    captions.srt, captions.vtt     cues from the language's own timeline (word timings), at most two lines each
    description.txt                what to paste: the text, chapters and credits (YouTube's rules are checked first)
    pinned-comment.txt             the comment to pin: every source in full, then the notes on simplifications
    thumbnail.jpg                  1280x720 under 2 MB, from the first element of thumbs.tsx; thumbnail-b.jpg … the
                                   others in order
    youtube/index.html             the page; youtube/<thumbnail>.320.jpg and .168.jpg the previews
    youtube/earlier-thumbs/        the previous round of thumbnails, moved aside by `thumbs` (named by their key)

A video of the flat layout (before 0.2.0, not tidied) keeps its package in the results folder's youtube/ with the
names it had: captions[.<lang>].srt, description[.<lang>].txt, pinned[.<lang>].txt, thumb-<key>[.<lang>].jpg.

The text comes from the video's youtube.md (`## Title options`, `## Description`, `## Notes on simplifications`; a
language other than the primary has its own `## <code>` section with the same three parts as `###` headings).
"""
import html
import json
import os
import re
from pathlib import Path

from . import engine, films, finish
from .build import engine_session
from .errors import EVError
from .scriptdoc import parse_sources
from .style import Style, load_style
from .timeline import language
from .video import TEMPLATE, Video

LIMIT = 5000        # the description, in characters and in UTF-8 bytes
PINNED_LIMIT = 10000
TITLE_LIMIT = 100
MIN_CHAPTERS, MIN_CHAPTER_SECONDS = 3, 10
THUMB_BYTES = 2_000_000
PREVIEWS = films.PREVIEWS
EARLIER = films.EARLIER
LABELS = {
    "en": {"chapters": "CHAPTERS", "credits": "CREDITS", "sources": "SOURCES", "notes": "NOTES ON SIMPLIFICATIONS"},
    "pt": {"chapters": "CAPÍTULOS", "credits": "CRÉDITOS", "sources": "FONTES", "notes": "NOTAS SOBRE SIMPLIFICAÇÕES"},
}


# Lines the template's youtube.md holds until the author writes the real text; a file that still has one is refused.
PLACEHOLDERS = ("What this film explains, in two or three sentences. Replace this text before you publish.",
                "One line per simplification the film made.")


def _write(path: Path, text: str) -> Path:
    """Write through a temporary file and an atomic replace, in the usual file mode (not mkstemp's 0600)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return path


def _timeline(video: Video, lang: str | None) -> tuple[str, dict]:
    code = language(video, lang)
    f = video.timeline_path(code)
    if not f.is_file():
        raise EVError(f"no {f.name} yet: run `timeline {video.slug}" + (f" --lang {code}" if code != video.primary else "") + "`")
    return code, json.loads(f.read_text(encoding="utf-8"))


# ---- captions -------------------------------------------------------------------------------------------------------

def stamp_time(sec: float, sep: str) -> str:
    ms = max(0, round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _wrap(words: list[str], width: int) -> list[str] | None:
    """Two lines of at most `width` characters, or None if the words do not fit."""
    lines, cur = [], ""
    for w in words:
        if len(cur) + (1 if cur else 0) + len(w) <= width:
            cur = f"{cur} {w}".strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    lines.append(cur)
    return lines if len(lines) <= 2 else None


def cues(tl: dict, width: int) -> list[tuple[float, float, list[str]]]:
    """(start s, end s, lines): words are grouped until two lines are full, a paragraph ends, or a sentence ends after
    enough words to read."""
    fps = tl["fps"]
    out: list[tuple[float, float, list[str]]] = []
    for sc in tl["scenes"]:
        group: list[dict] = []

        def flush() -> None:
            if group:
                out.append(((sc["start"] + group[0]["f"]) / fps, (sc["start"] + group[-1]["e"]) / fps,
                            _wrap([g["w"] for g in group], width) or [" ".join(g["w"] for g in group)]))
                group.clear()

        for w in sc.get("words", []):
            if group and (_wrap([g["w"] for g in group] + [w["w"]], width) is None or w["p"] != group[-1]["p"]):
                flush()
            group.append(w)
            if re.search(r"[.?!]$", w["w"]) and sum(len(g["w"]) + 1 for g in group) > 20:
                flush()
        flush()
    fixed = []  # a caption stays up until the next one starts, but no longer than 1.2 s after its last word
    for i, (a, b, lines) in enumerate(out):
        nxt = out[i + 1][0] if i + 1 < len(out) else b + 1.2
        end = min(nxt - 0.04, b + 1.2)
        fixed.append((a, end if end > a else a + 0.04, lines))
    return fixed


def _style(video: Video) -> Style:
    f = video.dir / "style.md"
    return load_style(f) if f.is_file() else Style()


def captions(video: Video, lang: str | None) -> tuple[str, str]:
    """(srt, vtt) for the language, from its own timeline."""
    _, tl = _timeline(video, lang)
    items = cues(tl, _style(video).caption_chars)
    srt = "\n".join(f"{i}\n{stamp_time(a, ',')} --> {stamp_time(b, ',')}\n" + "\n".join(lines) + "\n"
                    for i, (a, b, lines) in enumerate(items, 1))
    vtt = "WEBVTT\n\n" + "\n".join(f"{stamp_time(a, '.')} --> {stamp_time(b, '.')}\n" + "\n".join(lines) + "\n"
                                   for a, b, lines in items)
    return srt, vtt


def write_captions(video: Video, lang: str | None) -> list[Path]:
    code = language(video, lang)
    place = films.find(video, code)
    srt, vtt = captions(video, code)
    return [_write(place.captions(".srt"), srt), _write(place.captions(".vtt"), vtt)]


# ---- youtube.md -----------------------------------------------------------------------------------------------------

LANG_HEADING = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")  # a language code starts in lower case (not ## FAQ)


def parse_youtube_md(text: str, lang: str, primary: str, languages=None) -> dict[str, str]:
    """The sections for one language, keyed by lower-case heading ('title options', 'description', 'notes on
    simplifications'). HTML comments are dropped. The primary language's sections are the top-level `##` ones (a
    `## <primary>` section overrides them); any other language's are the `###` ones under `## <lang>`. With
    `languages` (the video's), only those codes start a language section; any other `##` heading is a section."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    top: dict[str, list[str]] = {}
    per_lang: dict[str, dict[str, list[str]]] = {}
    scope, key = None, None  # scope: the language section we are in (None: top level)
    for line in text.splitlines():
        m = re.match(r"(#{2,3})\s+(.+?)\s*$", line)
        if m and m.group(1) == "##":
            name = m.group(2)
            if name in languages if languages is not None else LANG_HEADING.fullmatch(name):
                scope, key = name, None
            else:
                scope, key = None, name.lower()
                top[key] = []
            continue
        if m and m.group(1) == "###" and scope:
            key = m.group(2).lower()
            per_lang.setdefault(scope, {})[key] = []
            continue
        if key is not None:
            (per_lang[scope][key] if scope else top[key]).append(line)
    own = {k: "\n".join(v).strip() for k, v in per_lang.get(lang, {}).items()}
    if lang == primary:
        return {**{k: "\n".join(v).strip() for k, v in top.items()}, **own}
    return own


def _sections(video: Video, lang: str) -> dict[str, str]:
    f = video.dir / "youtube.md"
    if not f.is_file():
        raise EVError(f"no youtube.md in {video.dir}: copy the template's, or write one with ## Title options, ## Description and ## Notes on simplifications")
    raw = f.read_text(encoding="utf-8")
    if left := [p for p in PLACEHOLDERS if p in raw]:
        raise EVError(f'youtube.md still has the template\'s placeholder text ("{left[0][:40]}..."): write the real text first')
    sections = parse_youtube_md(raw, lang, video.primary, video.languages)
    where = "" if lang == video.primary else f" under `## {lang}` as `###`"
    for need in ("title options", "description"):
        if not sections.get(need):
            raise EVError(f"youtube.md has no `## {need.title()}`{where} (or it is empty)")
    if not _bullets(sections["title options"]):
        raise EVError(f"youtube.md's `## Title options`{where} has no `- ` line: write each title as `- <title>`")
    return sections


def _bullets(text: str) -> list[str]:
    return [m.group(1).strip() for line in text.splitlines() if (m := re.match(r"\s*[-*]\s+(.*\S)", line))]


def titles(video: Video, lang: str | None) -> list[str]:
    return _bullets(_sections(video, language(video, lang))["title options"])


# ---- the description ------------------------------------------------------------------------------------------------

def stamp(sec: int) -> str:
    h, rest = divmod(int(sec), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def chapters(tl: dict) -> list[tuple[int, str]]:
    """(second, name) per scene: its start rounded down to a whole second, named by the scene's title."""
    fps = tl["fps"]
    return [(sc["start"] // fps, sc.get("title") or f"Scene {sc['id']}") for sc in tl["scenes"]]


def source_ids(video: Video) -> list[str]:
    return list(parse_sources(video.dir / "sources.md"))


def _credits(video: Video) -> list[str]:
    f = video.source / "credits.json"
    if not f.is_file():
        return []
    try:
        items = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise EVError(f"{f} is not valid JSON ({e}): fix it, or the credits would be missing from the description") from None
    if not isinstance(items, list) or not all(isinstance(c, dict) for c in items):
        raise EVError(f"{f} must be a list of {{file, title, author, licence, source_url, kind}} objects")
    lines = []
    for c in items:
        who = ", ".join(x for x in (c.get("author"), c.get("licence")) if x)
        line = " - ".join(x for x in (c.get("title") or c.get("file"), who) if x)
        lines.append(f"{line}. {c['source_url']}" if c.get("source_url") else f"{line}.")
    return lines


def check_limits(desc: str, chapters: list[tuple[int, str]], total: float, titles=(), pinned: str | None = None,
                 source_ids=None) -> None:
    """Raise one EVError listing every problem with the YouTube text. `chapters` are (second, name); `total` is the
    film's length in seconds; `pinned` and `source_ids` (the ids sources.md lists) check the [S#] list."""
    problems = []
    if len(desc) > LIMIT:
        problems.append(f"the description is {len(desc)} characters (YouTube allows {LIMIT:,})")
    if len(desc.encode("utf-8")) > LIMIT:
        problems.append(f"the description is {len(desc.encode('utf-8'))} bytes in UTF-8 (keep it to {LIMIT:,} to be safe with the API's count)")
    if "<" in desc or ">" in desc:
        problems.append("the description has a < or > (YouTube refuses them)")
    for i, t in enumerate(titles, 1):
        if len(t) > TITLE_LIMIT:
            problems.append(f"title {i} is {len(t)} characters (at most {TITLE_LIMIT})")
        if "<" in t or ">" in t:
            problems.append(f"title {i} has a < or >")
    if len(chapters) < MIN_CHAPTERS:
        problems.append(f"{len(chapters)} chapter(s): YouTube needs at least three chapters")
    if chapters and chapters[0][0] != 0:
        problems.append(f"the first chapter starts at {stamp(chapters[0][0])}, not 0:00")
    if any(b[0] <= a[0] for a, b in zip(chapters, chapters[1:])):
        problems.append("the chapter times are not strictly ascending")
    for i, (start, name) in enumerate(chapters):
        end = chapters[i + 1][0] if i + 1 < len(chapters) else total
        if end - start < MIN_CHAPTER_SECONDS:
            which = "last chapter " if i == len(chapters) - 1 and i else f"chapter {i + 1} "
            problems.append(f'{which}"{name}" at {stamp(start)} lasts only {end - start:.0f} s (each needs at least {MIN_CHAPTER_SECONDS} s)')
    if pinned is not None:
        if len(pinned) > PINNED_LIMIT:
            problems.append(f"the pinned comment is {len(pinned)} characters (at most {PINNED_LIMIT:,})")
        if "<" in pinned or ">" in pinned:
            problems.append("the pinned comment has a < or >")
        if source_ids is not None:
            listed = set(re.findall(r"\[(S\d+)\]", pinned))
            for sid in sorted(set(source_ids) - listed, key=lambda s: int(s[1:])):
                problems.append(f"{sid} is in sources.md but not in the pinned comment")
            for sid in sorted(listed - set(source_ids), key=lambda s: int(s[1:])):
                problems.append(f"{sid} is in the pinned comment but not in sources.md")
    if problems:
        raise EVError("the YouTube text breaks YouTube's rules:\n- " + "\n- ".join(problems))


def _ended(text: str) -> str:
    """The text with a full stop, unless it already ends a sentence ("Why?" stays "Why?")."""
    return text if re.search(r"[.?!…]$", text) else f"{text}."


def description(video: Video, lang: str | None) -> tuple[str, str]:
    """(description text, pinned comment text). The sources and the notes go to the pinned comment, where they fit."""
    code, tl = _timeline(video, lang)
    sections = _sections(video, code)
    label = LABELS.get(code.split("-")[0].lower(), LABELS["en"])
    chap = chapters(tl)
    parts = [sections["description"].strip(),
             label["chapters"] + "\n" + "\n".join(f"{stamp(s)} {n}" for s, n in chap)]
    if credits := _credits(video):
        parts.append(label["credits"] + "\n" + "\n".join(credits))
    desc = "\n\n".join(parts) + "\n"
    sources = parse_sources(video.dir / "sources.md")
    pinned_parts = []
    if sources:
        pinned_parts.append(label["sources"] + "\n" + "\n".join(
            f"[{s.id}] {_ended(s.citation)} {s.url}" if s.url else f"[{s.id}] {_ended(s.citation)}" for s in sources.values()))
    if notes := _bullets(sections.get("notes on simplifications", "")):
        pinned_parts.append(label["notes"] + "\n" + "\n".join(f"- {n}" for n in notes))
    pinned = "\n\n".join(pinned_parts) + "\n" if pinned_parts else ""
    check_limits(desc, chap, tl["total"] / tl["fps"], _bullets(sections["title options"]), pinned, list(sources))
    return desc, pinned


def write_description(video: Video, lang: str | None) -> list[Path]:
    code = language(video, lang)
    place = films.find(video, code)
    desc, pinned = description(video, code)  # checked first: nothing is written when a rule is broken
    made = [_write(place.description, desc)]
    pin = place.pinned
    if pinned:
        made.append(_write(pin, pinned))
    else:
        pin.unlink(missing_ok=True)  # no sources and no notes: nothing to pin, and an old comment would mislead
    return made


# ---- thumbnails -----------------------------------------------------------------------------------------------------

def finish_thumb(png: Path, jpg: Path, previews: list[Path]) -> list[Path]:
    """A rendered PNG to `jpg` at 1280x720 (under 2 MB) and its previews (one path per width in PREVIEWS)."""
    w, h = _size(png)
    if abs(w * 9 - h * 16) > max(w, h) * 9 // 100:  # within 1 %: a thumbnail is never stretched to fit
        raise EVError(f"{png.name} is {w}x{h}, not 16:9: YouTube shows thumbnails at 1280x720, so make it 16:9")
    jpg.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = finish._ffmpeg()
    for q in (2, 4, 6, 9, 13, 18, 24, 31):  # quality steps, best first, until it is small enough
        finish._run([ffmpeg, "-y", "-loglevel", "error", "-i", str(png), "-vf", "scale=1280:720:flags=lanczos",
                     "-q:v", str(q), "-frames:v", "1", str(jpg)], "the thumbnail")
        if jpg.stat().st_size < THUMB_BYTES:
            break
    else:
        jpg.unlink(missing_ok=True)
        raise EVError(f"{jpg.name} is still over 2 MB at the lowest quality: simplify the picture")
    files = [jpg]
    for w, small in zip(PREVIEWS, previews):
        small.parent.mkdir(parents=True, exist_ok=True)
        finish._run([ffmpeg, "-y", "-loglevel", "error", "-i", str(jpg), "-vf", f"scale={w}:-2:flags=lanczos",
                     "-frames:v", "1", str(small)], "the thumbnail preview")
        files.append(small)
    return files


def _size(png: Path) -> tuple[int, int]:
    r = finish._run([finish._ffmpeg("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                     "stream=width,height", "-of", "json", str(png)], f"reading {png.name}")
    try:
        stream = json.loads(r.stdout)["streams"][0]
        return int(stream["width"]), int(stream["height"])
    except (ValueError, KeyError, IndexError, TypeError):
        raise EVError(f"{png.name} is not a picture ffprobe can read") from None


def film_frames(video: Video, lang: str | None, seconds: list[float]) -> list[str]:
    """Take frames of the finished film into _source/images/thumb-frame-<s>.png, so a thumbnail can use one as its
    `image` (Thumb image="images/thumb-frame-12.png"). Returns those public paths."""
    code = language(video, lang)
    try:
        film = films.find(video, code).film()
    except EVError as e:
        raise EVError(f"{e} (render the film first, then take frames of it)") from None
    ffmpeg, made = finish._ffmpeg(), []
    for s in seconds:
        rel = f"images/thumb-frame-{s:g}.png"
        dst = video.source / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        finish._run([ffmpeg, "-y", "-loglevel", "error", "-ss", f"{s:g}", "-i", str(film), "-frames:v", "1", str(dst)],
                    "the film frame")
        made.append(rel)
    return made


def _rendered(work: Path) -> list[Path]:
    """The rendered PNGs in thumbs.tsx's order (order.txt, written by the engine), any others after them by name."""
    pngs = {p.stem: p for p in work.glob("*.png")}
    f = work / "order.txt"
    order = [k for k in (f.read_text(encoding="utf-8").split() if f.is_file() else []) if k in pngs]
    return [pngs[k] for k in order] + [pngs[k] for k in sorted(pngs) if k not in order]


def thumbs(video: Video, lang: str | None, frames: list[float] = ()) -> list[Path]:
    """Render each Thumb-<key> composition of thumbs.tsx (needs the engine), then finish each as a JPG with previews
    beside the film: the first is thumbnail.jpg, the others thumbnail-b.jpg, -c … in thumbs.tsx's order. The previous
    round moves to youtube/earlier-thumbs/ (named thumb-<key>.jpg), unless a thumbnail of the same name and key
    replaces it. `frames` are seconds of the finished film to save first, for the thumbnails to use as pictures."""
    code = language(video, lang)
    place = films.find(video, code)  # the film the package goes with
    if frames:
        film_frames(video, code, list(frames))
    work = video.work / "thumbs" / code
    with engine_session(video, code) as (rt, _entry, env):
        cmd = [*engine.tool(rt, "tsx"), "tools/thumbs.mts", "--out", str(work)]
        if engine.run_node(cmd, rt, env):
            raise EVError("the thumbnails failed to render (the reason is above)")
    pngs = _rendered(work)
    if not pngs:
        raise EVError("no thumbnails were rendered: add elements to THUMBS in thumbs.tsx")
    stage = video.work / "thumbs" / f"{code}-finished"
    if stage.is_dir():
        for old in stage.rglob("*"):
            if old.is_file():
                old.unlink()
    staged: list[tuple[Path, Path]] = []  # (finished file in the stage, where it goes)
    new_keys: dict[str, str] = {}
    for i, png in enumerate(pngs):
        jpg = place.thumb(i, png.stem)
        previews = [place.preview(jpg, w) for w in PREVIEWS]
        made = finish_thumb(png, stage / jpg.name, [stage / "previews" / p.name for p in previews])
        staged += list(zip(made, [jpg, *previews]))
        new_keys[jpg.name] = png.stem
    old_keys = place.thumb_keys()
    for name, files in place.thumbs().items():  # the previous round, unless the same thumbnail takes its place
        k = old_keys.get(name)
        if k is not None and new_keys.get(name) == k:
            continue
        aside = place.youtube / EARLIER
        aside.mkdir(parents=True, exist_ok=True)
        for f in files:
            to = f.name if place.flat or k is None else f.name.replace(Path(name).stem, f"thumb-{k}", 1)
            os.replace(f, aside / to)
    for src, dst in staged:
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dst)
    if not place.flat:
        _write(place.youtube / films.KEYS_FILE, "".join(f"{n}\t{k}\n" for n, k in new_keys.items()))
    return [dst for _src, dst in staged]


# ---- the page -------------------------------------------------------------------------------------------------------

CSS = """body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1c2128;background:#fff}
h1{font-size:1.4rem}h2{font-size:1.1rem;margin-top:2rem;border-bottom:1px solid #d0d7de}
pre{white-space:pre-wrap;word-break:break-word;background:#f6f8fa;border:1px solid #d0d7de;border-radius:6px;padding:.75rem}
button{font:inherit;padding:.2rem .8rem;margin-left:.5rem;cursor:pointer}.file{font-weight:600}
.thumbs img{display:block;max-width:100%;border:1px solid #d0d7de;margin:.25rem 0}
@media(prefers-color-scheme:dark){body{background:#0d1117;color:#e6edf3}pre{background:#161b22;border-color:#30363d}h2{border-color:#30363d}}"""
SCRIPT = """function copyText(id,btn){var t=document.getElementById(id).textContent;
function done(){var o=btn.textContent;btn.textContent='Copied';setTimeout(function(){btn.textContent=o},1500)}
function fallback(){var a=document.createElement('textarea');a.value=t;a.style.position='fixed';a.style.opacity='0';
document.body.appendChild(a);a.select();try{document.execCommand('copy');done()}catch(e){btn.textContent='Select and copy by hand'}
document.body.removeChild(a)}
if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(done,fallback)}else{fallback()}}"""


def page(video: Video, lang: str | None = None) -> Path:
    """youtube/index.html beside the film: the title options, description and pinned comment (each with a Copy
    button), the caption files and the thumbnails with their previews. Offline: no script, font or picture from
    outside the film's folder. (The flat layout's page lists every language's package, as before.)"""
    code = language(video, lang)
    place = films.find(video, code)
    out = place.youtube
    if place.flat:
        files = sorted(p for p in out.glob("*") if p.is_file() and p.name != "index.html" and not p.name.endswith(".tmp")) if out.is_dir() else []
        texts = [f for f in files if re.fullmatch(r"(?:description|pinned)(?:\.[^.]+)?\.txt", f.name)]
        caps = [f for f in files if f.suffix in (".srt", ".vtt")]
        imgs = [f for f in files if f.suffix == ".jpg"]
        codes = video.languages
    else:
        texts = [f for f in (place.description, place.pinned) if f.is_file()]
        caps = [f for f in (place.captions(".srt"), place.captions(".vtt")) if f.is_file()]
        current = place.thumbs()  # thumbnail.jpg first, then -b, -c …
        imgs = [f for name in sorted(current, key=lambda x: (x != "thumbnail.jpg", x)) for f in current[name]]
        files = texts + caps + imgs
        codes = [code]
    if not files:
        raise EVError(f"nothing in {place.dir if not place.flat else out} yet: run `youtube {video.slug} captions`, "
                      "`description` or `thumbs` first")
    keys = place.thumb_keys() if not place.flat else {}
    esc, body, n = html.escape, [], 0

    def href(f: Path) -> str:
        return f.name if f.parent == out else f"../{f.name}"

    def block(heading: str, text: str, sub: str = "") -> str:
        nonlocal n
        n += 1
        return (f'<h2>{esc(heading)}</h2>{f"<p>{esc(sub)}</p>" if sub else ""}<p><button type="button" '
                f'onclick="copyText(\'t{n}\',this)">Copy</button></p><pre id="t{n}">{esc(text)}</pre>')

    for c in codes:
        try:
            options = titles(video, c)
        except EVError:
            continue
        body.append(block(f"Title options ({c})", "\n".join(options)))
    for f in texts:
        body.append(block(f.name, f.read_text(encoding="utf-8"), "Paste into YouTube." if f.name.startswith("description")
                          else "Pin this comment under the video."))
    if caps:
        body.append("<h2>Captions</h2><ul>" + "".join(f'<li><a class="file" href="{esc(href(f))}" download>{esc(f.name)}</a></li>' for f in caps) + "</ul>")
    if imgs:
        def label(f: Path) -> str:
            k = keys.get(f.name)
            return f"{f.name} ({k})" if k else f.name
        body.append('<h2>Thumbnails</h2><div class="thumbs">' + "".join(
            f'<p><span class="file">{esc(label(f))}</span><img src="{esc(href(f))}" alt="{esc(f.name)}"></p>' for f in imgs) + "</div>")
    heading = esc(video.cfg.get("title") or video.slug)
    where = "" if place.flat else f" ({esc(place.dir.name)})"
    doc = (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>{heading}: YouTube package</title>'
           f'<meta name="viewport" content="width=device-width,initial-scale=1"><style>{CSS}</style></head><body>'
           f"<h1>{heading}: YouTube package{where}</h1>" + "".join(body) + f"<script>{SCRIPT}</script></body></html>\n")
    return _write(out / "index.html", doc)
