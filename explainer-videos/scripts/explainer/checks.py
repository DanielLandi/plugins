"""Checks on a video's documents: sources, script length and shape, banned names, unsourced numbers."""
import re
from dataclasses import dataclass, field
from pathlib import Path

from .errors import EVError
from .scriptdoc import CITE, Script, parse_script, parse_sources
from .style import load_style
from .video import Video

NUMBER = re.compile(r"(?<![\w.#])\d+(?:[,.]\d+)*(?:s(?!\w)|(?!\w))")
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
CSS_FN = re.compile(r"\b(?:rgba?|hsla?)\([^)]*\)")


@dataclass
class Report:
    words: int
    minutes_at_pace: float
    scenes: int
    problems: list[str] = field(default_factory=list)


def _scripts(video: Video) -> list[tuple[str, Script]]:
    out = []
    for lang in video.languages:
        path = video.script_path(lang)
        if path.is_file() or lang == video.primary:
            out.append((path.name, parse_script(path)))
    return out


def sources_check(video: Video) -> list[str]:
    sources = parse_sources(video.dir / "sources.md")
    used: set[str] = set()
    problems: list[str] = []
    for name, script in _scripts(video):
        cited = [c for s in script.scenes for c in s.cites] + [c for r in script.on_screen for c in r.sources]
        for c in cited:
            used.add(c)
            if c not in sources and (msg := f"{c} is cited in {name} but not in sources.md") not in problems:
                problems.append(msg)
    for sid, s in sources.items():
        if not s.read:
            problems.append(f"{sid} has no `Read:` (say which parts you actually read)")
        if not s.url and not s.unpublished:
            problems.append(f"{sid} has no URL")
        if sid not in used:
            problems.append(f"{sid} is in sources.md but never cited")
    return problems


def unpublished_note(video: Video) -> str | None:
    """Which sources go without a link because their citation says they are unpublished, so it is never silent."""
    ids = [sid for sid, s in parse_sources(video.dir / "sources.md").items() if s.unpublished and not s.url]
    return f"{len(ids)} unpublished source{'s' if len(ids) != 1 else ''}, no link: {', '.join(ids)}" if ids else None


def _narration(script: Script) -> str:
    return " ".join(CITE.sub("", p) for s in script.scenes for p in s.paras)


def script_check(video: Video, lang: str | None) -> Report:
    script = parse_script(video.script_path(lang))
    words = len(_narration(script).split())
    style_file = video.dir / "style.md"
    lo, hi = load_style(style_file).pace if style_file.is_file() else (140, 175)
    wpm = video.voice.get("wpm")
    rate = float(wpm) if isinstance(wpm, (int, float)) and wpm > 0 else (lo + hi) / 2
    report = Report(words, round(words / rate, 2), len(script.scenes))
    if len(script.scenes) < 3:
        report.problems.append(f"{script.path.name}: {len(script.scenes)} scenes; at least 3 scenes are needed "
                               "(each scene is a YouTube chapter)")
    for i, s in enumerate(script.scenes, 1):
        if s.n != i:
            report.problems.append(f"scene {s.n} is number {i} in the order: number scenes 1, 2, 3...")
        if not s.paras:
            report.problems.append(f"scene {s.n} has no narration (lines starting with `> `)")
    return report


# SVG and style attributes whose strings are drawing values, never text a viewer reads.
DRAWING_ATTRS = ("d", "points", "offset", "viewBox", "strokeDasharray", "strokeDashoffset", "transform",
                 "gradientTransform", "transformOrigin", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry",
                 "width", "height", "strokeWidth", "fontSize", "opacity", "values", "keyTimes", "keySplines")
_DRAWING_ATTR = re.compile(r"(?<![\w.])(?:" + "|".join(DRAWING_ATTRS) + r")(?:=\{?|\s*:)\s*$")  # d="..." or d: '...'


def _drawing_value(text: str) -> bool:
    """A drawing attribute's value that looks like one: path data, CSS functions, numbers with units, keyword-free
    lists ('0;1;0'). Words with figures in them ('3,406 people') are on-screen text, whatever the key is called."""
    rest = CSS_FN_ANY.sub(" ", text).strip()
    return not rest or bool(SVG_PATH.fullmatch(rest)) or all(CSS_TOKEN.fullmatch(t) for t in re.split(r"[\s,;]+", rest) if t)


def _template_text(text: str) -> str:
    """A template literal's text with each ${...} expression replaced by a space."""
    out, depth = [], 0
    i = 0
    while i < len(text):
        if depth == 0 and text.startswith("${", i):
            depth, i = 1, i + 2
            continue
        if depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            if depth == 0:
                out.append(" ")
        else:
            out.append(text[i])
        i += 1
    return "".join(out)


def _scan(code: str):
    """Yield ("comment" | "string", start, end, line) for every comment and string literal, in order."""
    i, n, line = 0, len(code), 1
    while i < n:
        c = code[i]
        if c == "\n":
            line += 1
        elif code.startswith("//", i):
            end = code.find("\n", i)
            end = n if end < 0 else end
            yield "comment", i, end, line
            i = end
            continue
        elif code.startswith("/*", i):
            end = code.find("*/", i + 2)
            end = n if end < 0 else end + 2
            yield "comment", i, end, line
            line += code.count("\n", i, end)
            i = end
            continue
        elif c in "'\"`":
            j = i + 1
            while j < n and code[j] != c and not (c != "`" and code[j] == "\n"):
                j += 2 if code[j] == "\\" else 1
            if j < n and code[j] == c:
                yield "string", i, j + 1, line
                line += code.count("\n", i, j)
                i = j + 1
                continue
            # an apostrophe in JSX text, not a string: carry on after it
        i += 1


def string_literals(code: str) -> list[tuple[int, str]]:
    """(line, text) of every string literal in TS/TSX, skipping comments, import paths and the values of SVG drawing
    attributes (d, points, offset...). A template literal's ${...} expressions are left out of its text."""
    out: list[tuple[int, str]] = []
    for kind, a, b, line in _scan(code):
        if kind != "string":
            continue
        head = code[code.rfind("\n", 0, a) + 1:a]
        text = code[a + 1:b - 1]
        if re.search(r"\b(?:from|import|require\()\s*$", head) or (_DRAWING_ATTR.search(head) and _drawing_value(text)):
            continue
        out.append((line, _template_text(text) if code[a] == "`" else text))
    return out


def _blank(code: str) -> str:
    """The code with every comment and string literal turned into spaces (line breaks kept), for finding JSX."""
    chars = list(code)
    for _kind, a, b, _line in _scan(code):
        for k in range(a, b):
            if chars[k] != "\n":
                chars[k] = " "
    return "".join(chars)


def jsx_texts(code: str) -> list[tuple[int, str]]:
    """(line, text) of every run of plain text between JSX tags: <Chip>1858 · London</Chip>, and the words around an
    expression in children ({n} lamps lit). Comparisons (a < b) and generics (useState<number>) are
    not tags: a tag's `<` comes after an operator, a bracket or a line start and is followed by a name, / or >."""
    s = _blank(code)
    out: list[tuple[int, str]] = []
    stack: list[int] = []  # for each open element, the brace depth its children are at
    brace, i, n = 0, 0, len(s)
    run: list[int] = []  # positions of the current text run

    def flush() -> None:
        text = "".join(s[k] for k in run).strip()
        if text:
            first = next(k for k in run if not s[k].isspace())
            out.append((code.count("\n", 0, first) + 1, " ".join(text.split())))
        run.clear()

    while i < n:
        c = s[i]
        prev = s[:i].rstrip()[-1:] if c == "<" else ""  # in code, a tag follows an operator or a bracket
        in_children = bool(stack) and brace == stack[-1]
        starts_tag = i + 1 < n and (s[i + 1].isalpha() or s[i + 1] in "/>")
        if c == "<" and starts_tag and (in_children or prev == "" or prev in "(,=?:&|{}>;[" or s[:i].rstrip().endswith("return")):
            flush()
            closing = s[i + 1] == "/"
            j, depth = i + 1, 0
            while j < n and not (s[j] == ">" and depth == 0):
                depth += {"{": 1, "}": -1}.get(s[j], 0)
                j += 1
            self_closing = s[j - 1] == "/" and not closing
            if closing:
                if stack:
                    stack.pop()
            elif not self_closing:
                stack.append(brace)
            i = j + 1
            continue
        if c in "{}":
            flush()
            brace += 1 if c == "{" else -1
        elif stack and brace == stack[-1]:
            run.append(i)
        i += 1
    flush()
    return out


def _code_files(video: Video) -> list[Path]:
    return sorted(p for p in video.dir.rglob("*") if p.suffix in {".ts", ".tsx"} and "node_modules" not in p.parts)


def _script_texts(name: str, script: Script, show: bool = True):
    for s in script.scenes:
        for p in s.paras + (s.show if show else []):
            yield f"{name} scene {s.n}", CITE.sub("", p)


def _code_texts(video: Video, skip_ok: bool = False):
    for f in _code_files(video):
        code = f.read_text(encoding="utf-8")
        rows = code.splitlines()
        for line, text in sorted(string_literals(code) + jsx_texts(code)):
            if skip_ok and OK_MARK in rows[line - 1]:
                continue
            yield f"{f.relative_to(video.dir).as_posix()}:{line}", text


def _texts(video: Video):
    """(where, text) for every place a viewer or reader meets words: narration, Show lines, literals, youtube.md."""
    for name, script in _scripts(video):
        yield from _script_texts(name, script)
    yield from _code_texts(video)
    yt = video.dir / "youtube.md"
    if yt.is_file():
        for k, text in enumerate(yt.read_text(encoding="utf-8").splitlines(), 1):
            yield f"youtube.md:{k}", text


def names_check(video: Video) -> list[str]:
    style_file = video.dir / "style.md"
    if not style_file.is_file():
        raise EVError(f"no style.md in {video.dir}: the banned terms and words are listed there")
    style = load_style(style_file)
    problems: list[str] = []
    for where, text in _texts(video):
        flat = " ".join(text.split())
        for term in style.banned_terms:
            if " ".join(term.lower().split()) in flat.lower():
                problems.append(f"{where}: banned term '{term}'")
        for word in style.banned_words:
            pat = r"(?<!\w)" + r"\s+".join(map(re.escape, word.split())) + r"(?!\w)"
            if re.search(pat, flat, re.I):
                problems.append(f"{where}: banned word '{word}'")
    return problems


def _numbers(text: str) -> list[str]:
    text = CSS_FN.sub(" ", HEX.sub(" ", CITE.sub(" ", text)))
    return [m.group(0) for m in NUMBER.finditer(text)]


CSS_FN_ANY = re.compile(r"[\w-]+\([^)]*\)")
CSS_TOKEN = re.compile(r"-?\d+(?:\.\d+)?(?:px|em|rem|vh|vw|vmin|vmax|deg|rad|ms|%)?")
CSS_UNIT_TOKEN = re.compile(r"-?\d+(?:\.\d+)?(?:px|em|rem|vh|vw|vmin|vmax|deg|rad|ms)")
SVG_PATH = re.compile(r"[Mm][MmLlHhVvCcSsQqTtAaZz0-9eE.,\s+-]*")  # path data, the whole string: M10,20 L30,40 ...
SVG_COMMAND = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")


def _is_path_data(text: str) -> bool:
    """Only a whole string of path data ('M10,20 L30,40', 'M 1 2 L 3 4', 'M0,0 10,10'), never text that starts like
    it ('M4 chip', 'M1,999')."""
    return bool(SVG_PATH.fullmatch(text)) and (len(SVG_COMMAND.findall(text)) >= 2 or len(re.findall(r"\d+(?:\.\d+)?", text)) >= 4)


SVG_POINTS = re.compile(r"-?[\d.]+,-?[\d.]+(?:\s+-?[\d.]+,-?[\d.]+)+")  # 10,20 30,40 ...
OK_MARK = "// numbers-ok"  # on a code line: every literal on it is exempt from numbers_check


def _is_css_value(text: str) -> bool:
    """CSS/SVG-shaped: path data, several numeric tokens, a number with a CSS unit, or 0%, 50%, 100%. A bare figure
    ('2318', '42%', '5s') is on-screen text and is checked. Function calls are taken out before (numbers_check)."""
    text = text.strip()
    if _is_path_data(text) or SVG_POINTS.fullmatch(text):
        return True
    tokens = text.split()
    if not tokens or not all(CSS_TOKEN.fullmatch(t) for t in tokens):
        return False
    return len(tokens) >= 2 or bool(CSS_UNIT_TOKEN.fullmatch(text)) or text in {"0%", "50%", "100%"}


def _norm(num: str) -> str:
    num = num.replace(",", "")
    return num[:-1] if re.fullmatch(r"\d{4}s", num) else num  # a decade (1960s) matches the year


def numbers_check(video: Video) -> list[str]:
    sources = parse_sources(video.dir / "sources.md")
    problems: list[str] = []
    scripts = _scripts(video)
    everything: set[str] = set()
    for name, script in scripts:
        allowed = {_norm(n) for r in script.on_screen for n in _numbers(r.item)}
        everything |= allowed
        for r in script.on_screen:
            if not r.sources:
                problems.append(f"{name}: '{r.item}' in the on-screen table cites no source")
            for c in r.sources:
                if c not in sources:
                    problems.append(f"{name}: '{r.item}' cites [{c}], which is not in sources.md")
        # The narration only: what is drawn is checked in the scene code; a Show line describes it.
        for where, text in _script_texts(name, script, show=False):
            problems += [f"{where}: the number {n} is not in the on-screen table"
                         for n in _numbers(text) if _norm(n) not in allowed]
    for where, text in _code_texts(video, skip_ok=True):  # the code is shared by every language
        text = CSS_FN_ANY.sub(" ", text)  # rgb(...), translate(...): their figures only, not the rest of the literal
        problems += [f"{where}: the number {n} is not in the on-screen table"
                     for n in _numbers(text) if _norm(n) not in everything and not _is_css_value(text)]
    return list(dict.fromkeys(problems))
