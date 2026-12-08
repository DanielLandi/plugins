"""timeline[.<lang>].json: where every paragraph and word of the narration sits in the finished film.

Each scene's chosen take is cut at the silences between paragraphs, so a picture-only beat can be opened up without
re-recording. Extra silence comes from holds/sNN.json (holds/<lang>/sNN.json replaces it for that language):

    {"lead": 0.4, "after": {"2": 1.5}, "tail": 1.0}

"after" maps a paragraph number (1 = first) to the seconds of extra silence after it; "lead" is the silence before
the scene's first word and "tail" the silence after its last. Every frame number is relative to its scene's start,
except a scene's own `start`.
"""
import difflib
import json
import os
import re
import tempfile
from collections.abc import Callable
from pathlib import Path

from . import narration
from .errors import EVError
from .scriptdoc import parse_script
from .video import Video

LEAD, TAIL, GAP = 0.4, 1.0, 0.25  # seconds: before a scene's first word, after its last, extra between paragraphs

Pair = tuple[str, int]  # a sent word and its offset in the text that was sent


def duration(mp3: Path) -> float:
    return narration.duration(mp3)


def align_words(script_words: list[str], sent_words: list[Pair]) -> list[tuple[str, Pair, Pair]]:
    """Pair each word to show with the first and last sent word it was spoken as.

    Equal counts pair one to one. Otherwise a respelling (one script word sent as several, e.g. "2,318" as "two
    thousand, three hundred and eighteen") is folded back into the script's word; a run of several script words
    sent as a different number of words shares the sent words out in order, so the words shown are always the
    script's. Sent words with no script word beside them (an insertion) are shown as sent."""
    if len(script_words) == len(sent_words):
        return [(w, s, s) for w, s in zip(script_words, sent_words)]

    def norm(w: str) -> str:
        return re.sub(r"[^\w]", "", w.lower())

    sm = difflib.SequenceMatcher(a=[norm(w) for w in script_words], b=[norm(w) for w, _ in sent_words], autojunk=False)
    out = []
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "equal" or (op == "replace" and a1 - a0 == b1 - b0):
            out += [(script_words[a0 + k], sent_words[b0 + k], sent_words[b0 + k]) for k in range(a1 - a0)]
        elif op == "replace":  # na script words spoken as nb sent words: share them out in order
            na, nb = a1 - a0, b1 - b0
            for k in range(na):
                first = b0 + k * nb // na
                last = max(first, b0 + (k + 1) * nb // na - 1)
                out.append((script_words[a0 + k], sent_words[first], sent_words[last]))
        elif op == "delete":  # never sent (cannot happen with a recorded take): timed as the sent word beside it
            near = sent_words[min(b0, len(sent_words) - 1)] if sent_words else ("", 0)
            out += [(w, near, near) for w in script_words[a0:a1]]
        else:  # insert
            out += [(w[0], w, w) for w in sent_words[b0:b1]]
    return out


def language(video: Video, lang: str | None) -> str:
    code = lang or video.primary
    languages = video.languages
    if code not in languages:
        raise EVError(f"'{code}' is not one of this video's languages ({', '.join(languages)}); see `languages:` in video.yaml")
    return code


def _holds(video: Video, n: int, lang: str) -> dict:
    name = f"s{n:02d}.json"
    f = video.dir / "holds" / name
    if lang != video.primary and (video.dir / "holds" / lang / name).exists():
        f = video.dir / "holds" / lang / name
    if not f.exists():
        return {}
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        return {"lead": float(data.get("lead", LEAD)), "tail": float(data.get("tail", TAIL)),
                "after": {int(k): float(v) for k, v in (data.get("after") or {}).items()},
                "file": f.relative_to(video.dir).as_posix()}
    except (ValueError, TypeError, AttributeError) as e:
        raise EVError(f"{f}: not a valid hold file ({e})") from None


def _scene(video: Video, scene, lang: str, fps: int, cursor: int, probe: Callable[[Path], float]) -> dict:
    n = scene.n
    if not scene.paras:
        raise EVError(f"scene {n} has no narration")
    mp3 = narration.chosen_take(video, n, lang)
    if mp3 is None:
        raise EVError(f"scene {n} has no take" + (f" {narration.pinned(video, n, lang)}" if narration.pinned(video, n, lang) else "")
                      + f": record one with `narration record {video.slug} {n}`")
    try:
        meta = json.loads(mp3.with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise EVError(f"scene {n}: {mp3.name} has no readable .json beside it") from None
    text, sent = "\n\n".join(scene.paras), meta.get("sent", "")
    starts, ends = meta.get("starts", []), meta.get("ends", [])
    if meta.get("text") != text:
        raise EVError(f"scene {n}: script changed since {mp3.name} was recorded; record a new take")
    if "".join(meta.get("characters", [])) != sent or len(starts) != len(sent) or len(ends) != len(sent):
        raise EVError(f"scene {n}: the timings of {mp3.name} do not cover every character of the text sent")
    hold = _holds(video, n, lang)
    lead, tail, after = hold.get("lead", LEAD), hold.get("tail", TAIL), hold.get("after", {})
    if bad := sorted(k for k in after if not 1 <= k <= len(scene.paras)):
        raise EVError(f"{hold['file']}: \"after\" names paragraph {bad[0]}, but scene {n} has {len(scene.paras)} "
                      f"paragraphs (1 = the first)")
    total = probe(mp3)

    # Paragraph spans in the text that was sent (a respelled take can differ in length from the script).
    sent_paras = sent.split("\n\n")
    if len(sent_paras) != len(scene.paras):
        raise EVError(f"scene {n}: paragraph count differs between the script and {mp3.name}")
    spans, pos = [], 0
    for p in sent_paras:
        spans.append((pos, pos + len(p)))
        pos += len(p) + 2
    cuts = [0.0] + [(ends[a1 - 1] + starts[b0]) / 2 for (_, a1), (b0, _) in zip(spans, spans[1:])] + [total]

    paras, words = [], []
    t = lead  # seconds from the scene's start at which the current segment starts playing
    for i, ((c0, c1), script_par) in enumerate(zip(spans, scene.paras)):
        seg0, seg1 = cuts[i], cuts[i + 1]
        shift = t - seg0  # scene time = take time + shift
        paras.append({
            "n": i + 1,
            "start": round((starts[c0] + shift) * fps), "end": round((ends[c1 - 1] + shift) * fps),
            "audioFrom": round(t * fps), "audioFrames": max(1, round((seg1 - seg0) * fps)),
            "srcStart": round(seg0, 4), "srcEnd": round(seg1, 4), "text": script_par,
        })
        sent_words = [(m.group(0), m.start()) for m in re.finditer(r"\S+", sent[c0:c1])]
        for shown, (_, off0), (w1, off1) in align_words(script_par.split(), sent_words):
            words.append({"w": shown, "f": round((starts[c0 + off0] + shift) * fps),
                          "e": round((ends[c0 + off1 + len(w1) - 1] + shift) * fps), "p": i + 1})
        t += (seg1 - seg0) + (GAP if i < len(spans) - 1 else 0) + after.get(i + 1, 0.0)
    return {"id": n, "title": scene.title, "part": scene.part,
            "audio": mp3.relative_to(video.source).as_posix(), "take": meta.get("take"),
            "start": cursor, "dur": round((t + tail) * fps), "paras": paras, "words": words}


def build(video: Video, lang: str | None, duration: Callable[[Path], float] | None = None) -> dict:
    """Cut every scene's chosen take, write timeline[.<lang>].json in the video folder and return it."""
    lang = language(video, lang)
    probe = duration or globals()["duration"]
    fps = int(video.cfg.get("fps") or 30)
    scenes, cursor = [], 0
    for scene in parse_script(video.script_path(lang)).scenes:
        entry = _scene(video, scene, lang, fps, cursor, probe)
        scenes.append(entry)
        cursor += entry["dur"]
    data = {"lang": lang, "fps": fps, "total": cursor, "scenes": scenes}
    out = video.timeline_path(lang)
    fd, tmp = tempfile.mkstemp(dir=out.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, out)
    return data
