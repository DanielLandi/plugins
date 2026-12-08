"""Narration: the text of each scene, paid takes from ElevenLabs, and the checks on them."""
import base64
import binascii
import json
import re
import subprocess
from pathlib import Path
from typing import Callable

import yaml

from . import http, keys, prices
from .errors import EVError
from .scriptdoc import parse_script
from .spend import Ledger, claim, effective_cap, release
from .style import Style, load_style
from .video import Video

ROOT = "https://api.elevenlabs.io/v1"
MODEL = "eleven_multilingual_v2"
SETTINGS = {"stability": 0.55, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": True}
TAKE = re.compile(r"scene-(\d+)\.take-(\d+)\.mp3")
QUIET_DB = -30.0  # a mean volume below this is too quiet to hear over music
CLIP_DB = -0.5    # a peak above this clips


def _lang(video: Video, lang: str | None) -> str:
    return lang or video.primary


def _text(paras: list[str]) -> str:
    return "\n\n".join(paras)


def extract(video: Video, lang: str | None) -> Path:
    """Write narration[.<lang>].json: [{id, title, paragraphs}] for every scene of the script."""
    script = parse_script(video.script_path(lang))
    out = video.dir / f"narration{video.lang_suffix(lang)}.json"
    data = [{"id": s.n, "title": s.title, "paragraphs": s.paras} for s in script.scenes]
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def _scene(video: Video, n: int, lang: str | None):
    for s in parse_script(video.script_path(lang)).scenes:
        if s.n == n:
            return s
    raise EVError(f"{video.script_path(lang).name} has no scene {n}")


def voices() -> list[tuple[str, str, dict]]:
    """The account's voice library: (id, name, labels). Free."""
    data = _json(http.request("GET", f"{ROOT}/voices", headers={"xi-api-key": keys.get("ELEVENLABS_API_KEY")}, timeout=60))
    return [(v["voice_id"], v.get("name", ""), v.get("labels") or {}) for v in data.get("voices", [])]


def _json(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise EVError("ElevenLabs sent an answer that is not JSON") from None
    if not isinstance(data, dict):
        raise EVError("ElevenLabs sent an unexpected answer")
    return data


def takes_of(video: Video, n: int, lang: str | None) -> list[Path]:
    found = []
    for p in video.takes_dir(lang).glob(f"scene-{n:02d}.take-*.mp3"):
        if m := TAKE.fullmatch(p.name):
            found.append((int(m.group(2)), p))
    return [p for _, p in sorted(found)]


def _take_number(p: Path) -> int:
    return int(TAKE.fullmatch(p.name).group(2))


def _next_take(video: Video, n: int, lang: str | None) -> int:
    """The next free take number of scene n; a take still being made (its `.part` claim) counts as taken."""
    taken = [int(m.group(2)) for p in video.takes_dir(lang).glob(f"scene-{n:02d}.take-*")
             if (m := re.fullmatch(r"scene-(\d+)\.take-(\d+)\.mp3(?:\.part)?", p.name))]
    return max(taken, default=0) + 1


def pinned(video: Video, n: int, lang: str | None) -> int | None:
    by_lang = (video.cfg.get("takes") or {}).get(_lang(video, lang)) or {}
    k = by_lang.get(n, by_lang.get(str(n)))
    return int(k) if k is not None else None


def chosen_take(video: Video, n: int, lang: str | None) -> Path | None:
    """The pinned take of scene n, else the newest."""
    ts = takes_of(video, n, lang)
    if (k := pinned(video, n, lang)) is not None:
        return next((p for p in ts if _take_number(p) == k), None)
    return ts[-1] if ts else None


def _voice_settings(video: Video, speed: float | None) -> dict:
    vcfg = video.voice
    settings = dict(SETTINGS, **(vcfg.get("settings") or {}))
    sp = speed if speed is not None else vcfg.get("speed")
    if isinstance(sp, (int, float)) and not isinstance(sp, bool) and sp != 1.0:
        settings["speed"] = sp
    return settings


def _respell(text: str, table: dict[str, str]) -> str:
    """Every listed spelling replaced in one pass (longest first, whole words when it starts and ends with a letter
    or digit, case as written): a respelling's output is never respelled again."""
    words = [w for w in sorted(table, key=len, reverse=True) if w]
    if not words:
        return text
    alts = [rf"(?<!\w){re.escape(w)}(?!\w)" if re.fullmatch(r"\w.*\w|\w", w) else re.escape(w) for w in words]
    groups = {f"w{i}": w for i, w in enumerate(words)}
    pat = re.compile("|".join(f"(?P<w{i}>{a})" for i, a in enumerate(alts)))
    return pat.sub(lambda m: table[groups[m.lastgroup]], text)


def _speak(video: Video, ledger: Ledger, voice: str, voice_name: str, text: str, what: str | Callable[[], str],
           settings: dict) -> dict:
    """One paid text-to-speech call: the ledger row is open before the request and closed after it. A callable
    `what` runs under the ledger's lock (see Ledger.begin)."""
    key = keys.get("ELEVENLABS_API_KEY")
    row = ledger.begin("ElevenLabs", lambda: f"{what() if callable(what) else what} ({voice_name or voice})",
                      f"{len(text)} characters", prices.cost_of("elevenlabs", len(text)))
    try:
        raw = http.request("POST", f"{ROOT}/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
                           headers={"xi-api-key": key},
                           json={"text": text, "model_id": MODEL, "voice_settings": settings}, timeout=300)
        data = _json(raw)
        audio = base64.b64decode(data["audio_base64"], validate=True)
    except (KeyError, binascii.Error, EVError) as e:
        ledger.close(row, "failed")
        if isinstance(e, EVError):
            raise
        raise EVError("ElevenLabs sent an answer without audio") from None
    except BaseException:
        ledger.close(row, "failed")
        raise
    ledger.close(row, "done")
    data["audio"] = audio
    return data


def _voice(video: Video, voice: str | None) -> tuple[str, str]:
    vcfg = video.voice
    vid = voice or vcfg.get("id") or ""
    if not vid:
        raise EVError("no voice yet: pick one with `narration voices` and `narration sample`, then put its id under "
                      "`voice:` in video.yaml (or pass --voice)")
    return vid, (vcfg.get("name") or "") if vid == vcfg.get("id") else ""


def _write_new(path: Path, data: bytes) -> None:
    try:
        with path.open("xb") as f:
            f.write(data)
    except FileExistsError:
        raise EVError(f"{path} exists; a take is never overwritten") from None


def record(video: Video, n: int, lang: str | None, *, voice: str | None = None, speed: float | None = None,
           respell: bool = False, cap: float | None = None) -> Path:
    """One paid take of scene n. Never overwrites: the next free take number is used."""
    scene = _scene(video, n, lang)
    if not scene.paras:
        raise EVError(f"scene {n} has no narration to record")
    text = _text(scene.paras)
    sent = _respell(text, parse_script(video.script_path(lang)).pronunciation) if respell else text
    vid, vname = _voice(video, voice)
    settings = _voice_settings(video, speed)
    ledger = Ledger(video.dir / "spend.md", effective_cap(video, cap))
    claimed: list[Path] = []

    def pick() -> str:  # under the ledger's lock: two parallel takes never get the same number
        k = _next_take(video, n, lang)
        claimed.append(claim(video.takes_dir(lang) / f"scene-{n:02d}.take-{k}.mp3"))
        return f"Narration {_lang(video, lang)} scene {n} take {k}"
    try:
        data = _speak(video, ledger, vid, vname, sent, pick, settings)
        mp3 = claimed[0]
        al = data.get("alignment") or {}
        meta = {"scene": n, "take": _take_number(mp3), "voice": vid, "model": MODEL, "settings": settings,
                "text": text, "sent": sent, "characters": al.get("characters", []),
                "starts": al.get("character_start_times_seconds", []), "ends": al.get("character_end_times_seconds", [])}
        _write_new(mp3, data["audio"])
    finally:
        for c in claimed:
            release(c)
    mp3.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False) + "\n", encoding="utf-8")
    return mp3


def short_name(name: str) -> str:
    """A library voice's own name, without its description: "Sarah - Mature, Reassuring" -> "Sarah"."""
    return name.split(" - ", 1)[0].strip()


def _names(voice_ids: list[str]) -> dict[str, str]:
    """The account's names for these voices (free); none when the key may not list voices."""
    try:
        listed = {vid: short_name(name) for vid, name, _ in voices()}
    except EVError:
        return {}
    return {vid: listed[vid] for vid in voice_ids if listed.get(vid)}


def sample(video: Video, voice_ids: list[str], line: str, cap: float | None) -> list[tuple[str, str, Path]]:
    """One short paid sample per voice in _source/narration/samples/, to compare by ear. Not takes.
    Returns (voice id, voice name or "", file) for each; the name is in the file name and the ledger row."""
    if not voice_ids:
        raise EVError("say which voices to hear: --voice-ids <id> <id> (ids from `narration voices`)")
    if not line.strip():
        raise EVError("say the line to hear: --line \"...\"")
    out_dir = video.source / "narration" / "samples"
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(video.dir / "spend.md", effective_cap(video, cap))
    settings = _voice_settings(video, None)
    names = _names(voice_ids)
    got = []
    for vid in voice_ids:
        name = names.get(vid, "")
        data = _speak(video, ledger, vid, name, line, "Voice sample", settings)
        stem = re.sub(r"[^A-Za-z0-9_-]", "_", f"{name}-{vid}" if name else vid)
        path = out_dir / f"{stem}.mp3"
        i = 1
        while path.exists():
            i += 1
            path = out_dir / f"{stem}.{i}.mp3"
        _write_new(path, data["audio"])
        got.append((vid, name, path))
    return got


def _ffmpeg(args: list[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise EVError("ffmpeg is not installed: run the setup first") from None


def duration(mp3: Path) -> float:
    r = _ffmpeg(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)])
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise EVError(f"{mp3.name}: ffprobe could not read the length") from None


def level(mp3: Path) -> tuple[float, float]:
    """(mean volume, peak) in dB, from ffmpeg's volumedetect."""
    r = _ffmpeg(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(mp3), "-af", "volumedetect", "-f", "null", "-"])
    mean, peak = re.search(r"mean_volume: (-?[\d.]+)", r.stderr), re.search(r"max_volume: (-?[\d.]+)", r.stderr)
    if not mean or not peak:
        raise EVError(f"{mp3.name}: ffmpeg could not measure the level")
    return float(mean.group(1)), float(peak.group(1))


def check_report(video: Video, lang: str | None) -> tuple[list[str], list[str]]:
    """(one info line per scene, problems) for the pinned or newest take of each scene."""
    script = parse_script(video.script_path(lang))
    style_file = video.dir / "style.md"
    lo, hi = (load_style(style_file) if style_file.is_file() else Style()).pace
    info, problems = [], []
    for s in script.scenes:
        mp3 = chosen_take(video, s.n, lang)
        if mp3 is None:
            k = pinned(video, s.n, lang)
            problems.append(f"scene {s.n}: no take yet" if k is None else
                            f"scene {s.n}: the pinned take {k} (video.yaml `takes:`) is not in "
                            f"{video.takes_dir(lang)}: pin another with `narration use {video.slug} {s.n}`")
            continue
        try:
            meta = json.loads(mp3.with_suffix(".json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            problems.append(f"scene {s.n}: {mp3.name} has no readable .json beside it")
            continue
        sent = meta.get("sent", "")
        dur = duration(mp3)
        words = len(str(meta.get("text", "")).split())
        wpm = words / dur * 60 if dur > 0 else 0.0
        mean, peak = level(mp3)
        info.append(f"scene {s.n} take {meta.get('take', '?')}: {dur:.1f} s, {wpm:.0f} wpm, mean {mean:.1f} dB, peak {peak:.1f} dB")
        if "".join(meta.get("characters", [])) != sent or len(meta.get("starts", [])) != len(sent) \
                or len(meta.get("ends", [])) != len(sent):
            problems.append(f"scene {s.n}: the timings do not cover every character of the text sent")
        if meta.get("text") != _text(s.paras):
            problems.append(f"scene {s.n}: script changed since {mp3.name} was recorded; record a new take")
        if not lo <= wpm <= hi:
            problems.append(f"scene {s.n}: pace {wpm:.0f} words a minute is outside {lo}-{hi}")
        if mean < QUIET_DB:
            problems.append(f"scene {s.n}: too quiet (mean {mean:.1f} dB)")
        if peak > CLIP_DB:
            problems.append(f"scene {s.n}: peak {peak:.1f} dB is clipping")
    return info, problems


def check(video: Video, lang: str | None) -> list[str]:
    return check_report(video, lang)[1]


def _pin_block(takes: dict) -> str:
    return yaml.safe_dump({"takes": takes}, sort_keys=True, allow_unicode=True) if takes else "takes: {}\n"


def use(video: Video, n: int, lang: str | None, take: int | None = None) -> int:
    """Pin the take video.yaml uses for scene n (default: the newest). Returns the take number."""
    ts = takes_of(video, n, lang)
    if not ts:
        raise EVError(f"scene {n} has no take yet: record one first")
    numbers = [_take_number(p) for p in ts]
    k = take if take is not None else numbers[-1]
    if k not in numbers:
        raise EVError(f"scene {n} has no take {k} (it has {', '.join(map(str, numbers))})")
    f = video.dir / "video.yaml"
    text = f.read_text(encoding="utf-8")
    cfg = yaml.safe_load(text) or {}
    takes = {l: {int(a): int(b) for a, b in (d or {}).items()} for l, d in (cfg.get("takes") or {}).items()}
    takes.setdefault(_lang(video, lang), {})[n] = k
    # Replace only the `takes:` block so the file's comments survive.
    block = re.compile(r"^takes:.*(?:\n[ \t]+.*)*\n?", re.M)
    new = _pin_block(takes)
    f.write_text(block.sub(lambda _m: new, text, count=1) if block.search(text) else text.rstrip("\n") + "\n" + new,
                 encoding="utf-8")
    return k
