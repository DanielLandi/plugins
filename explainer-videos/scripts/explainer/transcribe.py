"""Free local check of the narration: hear a take or a finished film with whisper and compare it with the script."""
import difflib
import json
import platform
import re
import subprocess
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path

from . import narration
from .errors import EVError
from .scriptdoc import parse_script
from .video import Video

WHISPER = Path(__file__).resolve().parents[1] / "whisper_run.py"
WHISPER_TIMEOUT = 3600  # s: a long film with the model's first download stays well under it
NEED = ("mlx-whisper (an optional dependency that runs only on a Mac with Apple Silicon) could not run, so the "
        "transcript check is skipped. Everything else works without it.")

# runner(audio, model, lang) -> the text heard
Runner = Callable[[Path, str, str], str]


def model_for(lang: str) -> str:
    return "mlx-community/whisper-small.en-mlx" if lang.split("-")[0].lower() == "en" else "mlx-community/whisper-small-mlx"


def whisper_text(audio: Path, model: str, lang: str, run=subprocess.run) -> str:
    """Hear one file by running whisper_run.py (PEP 723, mlx-whisper) through uv."""
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise EVError(NEED)
    try:
        r = run(["uv", "run", str(WHISPER), str(audio), "--model", model, "--language", lang.split("-")[0]],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=WHISPER_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise EVError(f"whisper did not finish within {WHISPER_TIMEOUT // 60} minutes on {audio.name}: "
                      "try again, or check that the Mac is not busy") from None
    if r.returncode != 0:
        tail = " ".join((r.stderr or "").split())[-200:]
        raise EVError(f"{NEED} ({tail})" if tail else NEED)
    lines = [l for l in (r.stdout or "").splitlines() if l.strip()]
    try:
        return json.loads(lines[-1])["text"]
    except (IndexError, ValueError, KeyError, TypeError):
        raise EVError(f"{NEED} (it printed no transcript)") from None


def _words(text: str, accents: bool) -> list[str]:
    text = text.lower().replace("’", "'")
    if not accents:
        text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", text)


def _diffs(want: list[str], heard: list[str], context: int = 0) -> list[str]:
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, want, heard, autojunk=False).get_opcodes():
        if op != "equal":
            before = " ".join(want[max(0, i1 - context):i1])
            out.append(f"[{before + ' | ' if context else ''}{' '.join(want[i1:i2]) or '-'} -> {' '.join(heard[j1:j2]) or '-'}]")
    return out


def transcribe(video: Video, lang: str | None, scenes: list[int] | None = None, runner: Runner | None = None) -> list[str]:
    """Hear the pinned or newest take of each scene; one line each: the words that differ from the script."""
    lang = lang or video.primary
    runner = runner or whisper_text
    accents = lang.split("-")[0].lower() == "en"
    lines = []
    for s in parse_script(video.script_path(lang)).scenes:
        if scenes and s.n not in scenes:
            continue
        mp3 = narration.chosen_take(video, s.n, lang)
        if mp3 is None:
            continue
        want = _words(narration._text(s.paras), accents)
        heard = _words(runner(mp3, model_for(lang), lang.split("-")[0]), accents)
        diffs = _diffs(want, heard)
        lines.append(f"scene {s.n} {mp3.name}: {len(want)} words, {len(diffs)} difference(s) {' '.join(diffs)}".rstrip())
    return lines


def transcribe_film(video: Video, mp4: Path, lang: str | None, scenes: list[int] | None = None,
                    runner: Runner | None = None) -> list[str]:
    """Hear a finished film and compare it with the whole script: finds a cut that drops, repeats or clips a word."""
    lang = lang or video.primary
    mp4 = Path(mp4)
    if not mp4.is_file():
        raise EVError(f"no film at {mp4}")
    accents = lang.split("-")[0].lower() == "en"
    want = _words(" ".join(p for s in parse_script(video.script_path(lang)).scenes
                           if not scenes or s.n in scenes for p in s.paras), accents)
    heard = _words((runner or whisper_text)(mp4, model_for(lang), lang.split("-")[0]), accents)
    diffs = _diffs(want, heard, context=2)
    return [f"script {len(want)} words, heard {len(heard)} words, {len(diffs)} difference(s)", *diffs]
