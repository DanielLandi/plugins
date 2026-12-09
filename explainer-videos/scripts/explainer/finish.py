"""Render the film and finish it: Remotion render, two-pass loudness with a 4x-oversampled limiter, the optional
music bed (looped, quiet under the voice, rising where nobody speaks), contact sheets and a loudness measurement."""
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Literal

from . import engine, films
from .build import engine_session
from .errors import EVError
from .style import load_style
from .timeline import language
from .video import Video

# loudnorm's linear mode does not hold its true-peak target when a few peaks stand out: a limiter at -2 dBFS, run at
# 4x the sample rate so it catches the peaks between samples, follows it and ends the music mix.
LIMIT = "aresample=192000,alimiter=limit=0.794:attack=5:release=50:level=false,aresample=48000"
TRUE_PEAK = -1.5  # 0.5 dB of room: AAC encoding lifts the peak a little

SWELL_DB = 12.0                       # how much the bed rises where nobody speaks
SWELL_MIN = 2.5                       # s: shorter pauses keep the bed down
SWELL_AFTER, SWELL_UP = 0.3, 1.5      # s: the rise starts this long after the voice stops, and takes this long
SWELL_BEFORE, SWELL_DOWN = 0.3, 1.2   # s: the fall ends this long before the voice starts, and takes this long
BED_LUFS = -36
CROSSFADE = 8.0                       # s
BED_TAIL_CUT = 5.0                    # s of a bed's ending (usually a fade) left out of the loop
BED_MIN_KEPT = 2 * CROSSFADE          # a bed must keep more than this, or the crossfades eat it

Kind = Literal["rough", "final", "audio"]


def _ffmpeg(tool: str = "ffmpeg") -> str:
    found = shutil.which(tool)
    if not found:
        raise EVError(f"{tool} not found: install ffmpeg, then run `doctor`")
    return found


def _run(cmd: list[str], what: str) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        tail = (r.stderr.strip().splitlines() or ["no output"])[-1]
        raise EVError(f"{what} failed: {tail}")
    return r


def _duration(f: Path) -> float:
    r = _run([_ffmpeg("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "json", str(f)],
             f"reading {f.name}")
    return float(json.loads(r.stdout)["format"]["duration"])


def _timeline(video: Video, lang: str | None) -> tuple[str, dict]:
    code = language(video, lang)
    f = video.timeline_path(code)
    if not f.is_file():
        raise EVError(f"no {f.name} yet: run `timeline {video.slug}" + (f" --lang {code}" if code != video.primary else "")
                      + "` first")
    return code, json.loads(f.read_text(encoding="utf-8"))


def _target(video: Video) -> float:
    style = video.dir / "style.md"
    return load_style(style).loudness if style.is_file() else -14.0


def _rough_path(video: Video, lang: str | None, name: str | None) -> Path:
    """A rough cut is not a finished film: it stays in the results folder itself, <name>[.<lang>].rough.mp4."""
    return video.flat_film(lang, name).with_suffix(".rough.mp4")


def _ffmpeg_to(cmd: list[str], dst: Path, what: str) -> None:
    """Run ffmpeg with its output (the last argument) as <dst>.part.mp4, renamed to dst only when it succeeded:
    a failure never touches a film that is already there."""
    part = dst.with_suffix(".part.mp4")
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        _run([*cmd, str(part)], what)
        try:
            os.replace(part, dst)
        except PermissionError as e:  # Windows: the film is open in a player or the notes page
            raise EVError(f"cannot write {dst.name} in {dst.parent}: it is open in another program (a player or the "
                          f"notes page); close it and run the command again") from e
    finally:
        part.unlink(missing_ok=True)


def _refuse_published(video: Video, out: Path, code: str, replace: bool, how: str) -> None:
    """A published film is overwritten only with --replace, whatever --as name led to it."""
    if replace or not out.exists() or out.resolve() not in films.published(video):
        return
    lang = f" --lang {code}" if code != video.primary else ""
    if how == "final":
        way = f"run `render {video.slug} final{lang} --as <new name>` to keep it and write a new file"
    else:  # audio redoes an earlier render of that name, music goes under <name>.mp4: a new --as name has neither
        way = "rename it aside first (to the next free .v<n> name, as in the finish reference's rename steps)"
    raise EVError(f"{out.name} is already published in {out.parent}: {way}, or add --replace to overwrite it")


def _raw_path(video: Video, out: Path, code: str, name: str | None, kind: str) -> Path:
    """The unprocessed render of one film (its folder, name and language), kept for `render audio`."""
    if kind == "rough":
        return video.work / f"rough-raw.{video.flat_film(code, name).stem}.mp4"
    return video.work / f"final-raw.{films.key(video, out)}.mp4"


# ---- loudness -------------------------------------------------------------------------------------------------------

def _loudnorm_stats(src: Path, target: float) -> dict:
    r = subprocess.run([_ffmpeg(), "-hide_banner", "-i", str(src), "-af",
                        f"loudnorm=I={target}:TP={TRUE_PEAK}:LRA=11:print_format=json", "-vn", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if r.returncode or not m:
        raise EVError(f"measuring the loudness of {src.name} failed: {(r.stderr.strip().splitlines() or ['no output'])[-1]}")
    return json.loads(m.group(0))


def loudnorm(src: Path, dst: Path, target: float) -> None:
    """Two passes: measure, then a linear correction to the target and the limiter; the video is copied."""
    m = _loudnorm_stats(src, target)
    if not math.isfinite(float(m["input_i"])):
        raise EVError(f"{src.name} has no sound to set the loudness of: check that every scene's narration plays "
                      "(the takes, the timeline) and render again")
    af = (f"loudnorm=I={target}:TP={TRUE_PEAK}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
          f"{LIMIT}")
    _ffmpeg_to([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(src), "-c:v", "copy", "-af", af, "-c:a", "aac",
                "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart"], dst, "the loudness pass")


def measure(mp4: Path) -> tuple[float, float]:
    """(integrated loudness in LUFS, true peak in dBTP) of a file's audio."""
    mp4 = Path(mp4)
    if not mp4.is_file():
        raise EVError(f"{mp4} does not exist")
    r = subprocess.run([_ffmpeg(), "-hide_banner", "-nostats", "-i", str(mp4), "-af", "ebur128=peak=true", "-vn",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8")
    summary = r.stderr.split("Summary:")[-1]
    lufs = re.search(r"\bI:\s*(-?[\d.]+|-inf)\s*LUFS", summary)
    peak = re.search(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS", summary)
    if r.returncode or not lufs or not peak:
        raise EVError(f"measuring {mp4.name} failed: {(r.stderr.strip().splitlines() or ['no output'])[-1]}")
    return float(lufs.group(1)), float(peak.group(1))


# ---- render ---------------------------------------------------------------------------------------------------------

def render(video: Video, kind: Kind, lang: str | None, name: str | None, replace: bool = False) -> Path:
    """rough: half size, CRF 28 (<name>[.<lang>].rough.mp4 in the results folder); final: full size, CRF 18, into
    today's film folder as video.mp4 (or <name>.mp4); audio: the loudness pass again on the newest final render of
    that name. Every one ends with the loudness pass; the unprocessed render goes to the work folder. final and audio
    refuse to overwrite a published film unless `replace`."""
    code, _tl = _timeline(video, lang)
    if kind not in ("rough", "final", "audio"):
        raise EVError(f"render what? rough, final or audio (not '{kind}')")
    films.check_name(name)
    if kind == "rough":
        out = _rough_path(video, code, name)
    elif kind == "final":
        out = films.new_place(video, code).film(name)
    else:  # the newest folder (or the flat layout) whose film of that name has its raw render
        films_of_name = [p.film(name) for p in films.candidates(video, code)]
        out = next((f for f in films_of_name if _raw_path(video, f, code, name, kind).is_file()), None)
        if out is None:
            raise EVError(f"no earlier render to redo the sound of: run `render {video.slug} final"
                          + (f" --lang {code}" if code != video.primary else "") + (f" --as {name}" if name else "")
                          + "` first")
    raw = _raw_path(video, out, code, name, kind)
    if kind != "rough":
        _refuse_published(video, out, code, replace, kind)
    if kind != "audio":
        raw.parent.mkdir(parents=True, exist_ok=True)
        part = raw.with_suffix(".part.mp4")  # renamed to raw only when the render succeeded
        try:
            with engine_session(video, code) as (rt, _entry, env):
                cmd = [*engine.tool(rt, "tsx"), "tools/render.mts", "--out", str(part),
                       "--crf", "28" if kind == "rough" else "18", "--scale", "0.5" if kind == "rough" else "1"]
                if engine.run_node(cmd, rt, env):
                    raise EVError("the render failed (the reason is above)")
            part.replace(raw)
        finally:
            part.unlink(missing_ok=True)
    made = not out.parent.exists()
    try:
        loudnorm(raw, out, _target(video))
    except BaseException:
        if made and out.parent.is_dir() and not any(out.parent.iterdir()):
            out.parent.rmdir()  # a failed first film leaves no empty folder
        raise
    return out


# ---- contact sheets -------------------------------------------------------------------------------------------------

def sheets(mp4: Path, out_dir: Path | None = None, prefix: str | None = None) -> list[Path]:
    """One frame every 10 s (the first at 0:05, or at 0:00 in a film under 15 s), tiled 4 x 3 to a sheet:
    <prefix>-NN.png."""
    mp4 = Path(mp4)
    if not mp4.is_file():
        raise EVError(f"{mp4} does not exist")
    out_dir = Path(out_dir) if out_dir else mp4.parent
    prefix = prefix or mp4.stem
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{prefix}-[0-9][0-9].png"):
        old.unlink()
    _run([_ffmpeg(), "-y", "-loglevel", "error", "-ss", "5" if _duration(mp4) > 15 else "0", "-i", str(mp4), "-vf",
          "select='isnan(prev_selected_t)+gte(t-prev_selected_t,10)',scale=640:-1,tile=4x3:padding=6:margin=6:color=0x30363d",
          "-fps_mode", "passthrough", str(out_dir / f"{prefix}-%02d.png")],
         "the contact sheets")
    return sorted(out_dir.glob(f"{prefix}-[0-9][0-9].png"))


# ---- music ----------------------------------------------------------------------------------------------------------

def voice_gaps(tl: dict) -> list[tuple[float, float]]:
    """(from, to) in seconds of every stretch of the film with no narration lasting SWELL_MIN s or more, from the
    timeline's paragraphs (their audio, not just their text, so a word's tail is never under a swell); the film's
    head and tail included."""
    fps = tl["fps"]
    spans = sorted(((s["start"] + p["audioFrom"]) / fps, (s["start"] + max(p["end"], p["audioFrom"] + p["audioFrames"])) / fps)
                   for s in tl["scenes"] for p in s["paras"])
    merged: list[list[float]] = []
    for a, b in spans:  # spans can overlap (a held paragraph): merge them, so a gap is never under speech
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    edges = [0.0] + [x for span in merged for x in span] + [tl["total"] / fps]
    return [(a, b) for a, b in zip(edges[0::2], edges[1::2]) if b - a >= SWELL_MIN]


def swell_filter(gaps: list[tuple[float, float]]) -> str:
    """An ffmpeg volume filter whose gain in dB is SWELL_DB in each gap, eased in and out (smoothstep ramps), 0
    under the voice."""
    terms = []
    for a, b in gaps:
        up0, down1 = a + SWELL_AFTER, b - SWELL_BEFORE
        rise = min(SWELL_UP, (down1 - up0) / 2)
        fall = min(SWELL_DOWN, (down1 - up0) / 2)
        x = f"clip(min((t-{up0:.3f})/{rise:.3f},({down1:.3f}-t)/{fall:.3f}),0,1)"
        terms.append(f"{x}*{x}*(3-2*{x})")
    db = f"{SWELL_DB}*({'+'.join(terms) or '0'})"
    return f"volume='pow(10,{db}/20)':eval=frame"


def _bed_start(bed: Path) -> float:
    """Seconds of silence at the start of the bed (0 when it begins at once)."""
    r = subprocess.run([_ffmpeg(), "-hide_banner", "-t", "30", "-i", str(bed), "-af", "silencedetect=noise=-50dB:d=0.2",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8")
    first = re.search(r"silence_start: (-?[\d.]+)[^\n]*\n[^\n]*silence_end: ([\d.]+)", r.stderr)
    if first and float(first.group(1)) <= 0.05:
        return float(first.group(2))
    return 0.0


def music(video: Video, bed: Path, lang: str | None, name: str | None, replace: bool = False) -> Path:
    """The finished film again with a quiet music bed: <name>.music.mp4 beside it, in the newest folder holding that
    film. The bed skips its opening silence and its ending, is looped with 8 s equal-power (qsin) crossfades, sits at
    -36 LUFS under the voice and rises by 12 dB where nobody speaks for 2.5 s or more (eased in and out), then fades in
    and out; the mix ends in the limiter."""
    code, tl = _timeline(video, lang)
    bed = Path(bed)
    if not bed.is_file():
        raise EVError(f"the music bed {bed} does not exist")
    place = films.find(video, code, name)
    src, dst = place.film(name), place.music(name)
    _refuse_published(video, dst, code, replace, "music")
    dur = _duration(src)
    start = _bed_start(bed)
    total = _duration(bed)
    length = total - start - (BED_TAIL_CUT if total - start > 30 else 0.0)
    if length <= BED_MIN_KEPT:
        raise EVError(f"{bed.name} is too short to loop ({total:.1f} s, {length:.1f} s usable): use a longer bed")
    n = 2
    while n * length - (n - 1) * CROSSFADE < dur + 2:
        n += 1
    ins = sum([["-ss", f"{start:.2f}", "-t", f"{length:.2f}", "-i", str(bed)] for _ in range(n)], [])
    chain, last = "", "[1]"
    for i in range(2, n + 1):
        chain += f"{last}[{i}]acrossfade=d={CROSSFADE:g}:c1=qsin:c2=qsin[x{i}];"
        last = f"[x{i}]"
    chain += (f"{last}atrim=0:{dur:.2f},loudnorm=I={BED_LUFS}:TP=-9:LRA=7,aresample=48000,asetnsamples=n=480,"
              f"{swell_filter(voice_gaps(tl))},alimiter=limit=0.5:level=false,afade=t=in:d=3,"
              f"afade=t=out:st={max(0.0, dur - 6):.2f}:d=6[m];"
              f"[0:a][m]amix=inputs=2:normalize=0:duration=first,{LIMIT}[out]")
    _ffmpeg_to([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(src), *ins, "-filter_complex", chain, "-map", "0:v",
                "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"], dst,
               "the music mix")
    return dst
