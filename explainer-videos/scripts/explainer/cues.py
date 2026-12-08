"""Check that every narration phrase the scene code is timed to is still said, in every language.

Scene code names a phrase with `cue(ID, "phrase", n)` / `cueEnd(...)` (or the short forms `c`, `ce`); a Blender script
with `Narration(<scene>)` and `.cue("phrase", n)` / `.cue_end(...)`. The phrase is looked up in the narration of the
scene; `n` is the occurrence (default 1).

A second language's scene code is the same, so `cues.<lang>.json` maps each phrase to the one spoken at the same
moment, per scene: {"3": {"phrase[#n]": "frase[#n]", "end:phrase": "..."}} ("end:" for cueEnd only). A phrase is
MISSING when the table has no entry, when the mapped phrase is not said, or when it is in another paragraph than
the primary language's (the scripts have the same paragraphs). It is LOOK when it sits at a very different place in
its paragraph: word order differs between languages, so check that it marks the same moment.
"""
import json
import re
import unicodedata
from pathlib import Path

from .errors import EVError
from .timeline import language
from .video import Video

CALL = re.compile(r"""\b(cueEnd|cue|ce|c)\(\s*(?:ID\s*,\s*|\d+\s*,\s*)?(['"`])((?:\\.|(?!\2).)*)\2\s*(?:,\s*(\d+))?""")
# Blender scripts: `n = Narration(4)` then `n.cue("phrase")` / `n.cue_end("phrase", 2)`.
NARRATION = re.compile(r"\bNarration\(\s*(\d+)")
PY_CALL = re.compile(r"""\.(cue_end|cue)\(\s*(['"])((?:\\.|(?!\2).)*)\2\s*(?:,\s*(\d+))?""")


def _plain(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s: str) -> list[str]:
    return re.sub(r"[^a-z0-9' ]+", " ", _plain(s).lower().replace("’", "'").replace("‘", "'")).split()


def _word(w: str) -> str:
    return "".join(norm(w))


def split(s: str) -> tuple[str, int]:
    m = re.match(r"^(.*?)(?:#(\d+))?$", s.strip())
    return m.group(1), int(m.group(2) or 1)


def key_of(phrase: str, nth: int) -> str:
    return " ".join(norm(phrase)) + (f"#{nth}" if nth > 1 else "")


def _full_calls(video: Video, scene: int) -> dict[tuple[str, int, bool], str]:
    """(phrase, nth, is cueEnd) -> the first file that names it: the scene's code, then every Blender script that
    opens this scene's narration (`Narration(<scene>)`, and no other scene's)."""
    root = video.dir / "scenes"
    files = [root / f"S{scene:02d}.tsx", *sorted((root / f"s{scene:02d}").glob("*.ts*"))]
    seen: dict[tuple[str, int, bool], str] = {}

    def add(f: Path, pattern: re.Pattern, ends: tuple[str, ...]) -> None:
        for m in pattern.finditer(f.read_text(encoding="utf-8")):
            phrase = m.group(3).replace("\\'", "'").replace('\\"', '"').replace("\\`", "`")
            seen.setdefault((phrase, int(m.group(4) or 1), m.group(1) in ends), f.name)
    for f in files:
        if f.is_file():
            add(f, CALL, ("cueEnd", "ce"))
    for f in sorted((video.dir / "blender").glob("*.py")):
        if {int(x) for x in NARRATION.findall(f.read_text(encoding="utf-8"))} == {scene}:
            add(f, PY_CALL, ("cue_end",))
    return seen


def calls(video: Video, scene: int) -> list[tuple[str, int]]:
    """The (phrase, nth) pairs scene `scene`'s code is timed to, in order, each once."""
    return list(dict.fromkeys((p, n) for p, n, _ in _full_calls(video, scene)))


def occurrences(scene: dict, phrase: str) -> list[tuple[int, int]]:
    """Word index ranges (first, last) at which the scene's narration says the phrase."""
    have = [_word(w["w"]) for w in scene["words"]]
    for want in ([_word(w) for w in phrase.split() if _word(w)], norm(phrase)):
        hits = [(i, i + len(want) - 1) for i in range(len(have) - len(want) + 1) if want and have[i:i + len(want)] == want]
        if hits:
            return hits
    return []


def find(scene: dict, phrase: str, nth: int = 1) -> tuple[int, int] | None:
    """(frame it starts, frame it has just been spoken) for the nth occurrence, or None."""
    hits = occurrences(scene, phrase)
    if len(hits) < nth:
        return None
    a, b = hits[nth - 1]
    return scene["words"][a]["f"], scene["words"][b]["e"]


def _where(scene: dict, i: int) -> tuple[int, float]:
    """(paragraph, how far through it, 0..1) of word i."""
    w = scene["words"][i]
    p = scene["paras"][w["p"] - 1]
    return w["p"], (w["f"] - p["start"]) / max(1, p["end"] - p["start"])


def _load(video: Video, lang: str) -> dict:
    f = video.timeline_path(lang)
    if not f.is_file():
        raise EVError(f"no {f.name} yet: run `timeline {video.slug}" + (f" --lang {lang}" if lang != video.primary else "") + "` first")
    return json.loads(f.read_text(encoding="utf-8"))


def _label(phrase: str, nth: int) -> str:
    return f'"{phrase}"' + ("" if nth == 1 else f" #{nth}")


def _primary(video: Video, tl: dict, scenes: list[int], all_: bool) -> list[str]:
    out = []
    for sc in tl["scenes"]:
        n = sc["id"]
        if scenes and n not in scenes:
            continue
        rows = [(p, k, f) for (p, k, _), f in _full_calls(video, n).items()]
        rows = list({(p, k): f for p, k, f in rows}.items())
        if all_:
            out.append(f"== scene {n} ({len(rows)} phrases, {len(sc['paras'])} paragraphs): "
                       + " | ".join(_label(p, k).strip('"') for (p, k), _ in rows))
        for (phrase, nth), fname in rows:
            if len(occurrences(sc, phrase)) < nth:
                out.append(f'MISSING scene {n}: "{phrase}" (occurrence {nth}) in {fname}')
    return out


def _second(video: Video, lang: str, tl: dict, scenes: list[int], all_: bool) -> list[str]:
    pt = _load(video, lang)
    f = video.cues_path(lang)
    try:
        every = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except ValueError as e:
        raise EVError(f"{f.name}: not valid JSON ({e})") from None
    out = []
    for sc in tl["scenes"]:
        n = sc["id"]
        if scenes and n not in scenes:
            continue
        sp = next((x for x in pt["scenes"] if x["id"] == n), None)
        table = {}
        for k, v in (every.get(str(n)) or {}).items():
            if not k.startswith("//"):
                end = k.startswith("end:")
                table[("end:" if end else "") + key_of(*split(k[4:] if end else k))] = v
        missing, look, fine, used, done = [], [], [], set(), set()
        for (phrase, nth, end), fname in _full_calls(video, n).items():
            label, k = _label(phrase, nth), key_of(phrase, nth)
            k = f"end:{k}" if end and f"end:{k}" in table else k
            if (k, end) in done:
                continue
            done.add((k, end))
            if sp is None:
                missing.append(f"{label} in {fname}: {f.name.replace('cues', 'timeline')} has no scene {n}")
            elif k not in table:
                missing.append(f"{label} in {fname}: no phrase in {f.name}")
            else:
                used.add(k)
                other, other_nth = split(table[k])
                hits = occurrences(sp, other)
                en_hits = occurrences(sc, phrase)
                if len(hits) < other_nth:
                    missing.append(f'{label} -> "{table[k]}": the {lang} narration says that {len(hits)} time(s)')
                elif len(en_hits) < nth:
                    missing.append(f"{label} in {fname}: the {video.primary} narration does not say it either")
                else:
                    a, b = en_hits[nth - 1], hits[other_nth - 1]
                    (pe, xe), (pp, xp) = _where(sc, a[1] if end else a[0]), _where(sp, b[1] if end else b[0])
                    if pe != pp:
                        missing.append(f'{label} -> "{table[k]}": that is in paragraph {pp}, the {video.primary} phrase is in paragraph {pe}')
                    elif abs(xe - xp) > 0.2:
                        look.append(f'{label} -> "{table[k]}": {"ends" if end else "starts"} {xe:.0%} into paragraph {pe} in '
                                    f"{video.primary}, {xp:.0%} in {lang}")
                    else:
                        fine.append(f"{phrase}{'' if nth == 1 else f' #{nth}'} -> {table[k]}")
        if all_:
            out.append(f"== scene {n}: {len(done)} phrases, {len(missing)} missing, {len(look)} to look at, "
                       f"{len(fine)} fine: " + " | ".join(fine))
        out += [f"MISSING scene {n}: {m}" for m in missing] + [f"LOOK scene {n}: {m}" for m in look]
    return out


def check(video: Video, lang: str | None, scenes: list[int] | tuple = (), all_: bool = False) -> list[str]:
    """Lines to print: `MISSING ...` and `LOOK ...` per phrase, plus `== scene` summaries with all_."""
    lang = language(video, lang)
    tl = _load(video, video.primary)
    scenes = list(scenes)
    if lang == video.primary:
        return _primary(video, tl, scenes, all_)
    return _second(video, lang, tl, scenes, all_)
