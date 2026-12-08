"""Parsers for script.md (any language) and sources.md."""
import re
from dataclasses import dataclass, field
from pathlib import Path

from .errors import EVError

SCENE_HEAD = re.compile(r"^##\s+(?!#)(\S+)\s+(\d+)\.\s*(.*?)\s*$")
CITE = re.compile(r"\[(S\d+)\]")
SOURCES_TAIL = re.compile(r"\s*Sources:\s*((?:\[S\d+\]\s*)*)[.;]?\s*$")  # a closing full stop is allowed
ON_SCREEN = "every number and name on screen"


@dataclass
class Scene:
    n: int
    title: str
    part: str | None = None
    paras: list[str] = field(default_factory=list)
    show: list[str] = field(default_factory=list)
    cites: list[str] = field(default_factory=list)


@dataclass
class Row:
    item: str
    sources: list[str]


@dataclass
class Script:
    path: Path
    scenes: list[Scene] = field(default_factory=list)
    pronunciation: dict[str, str] = field(default_factory=dict)
    on_screen: list[Row] = field(default_factory=list)


@dataclass
class Source:
    id: str
    citation: str
    url: str
    read: str
    supports: str
    note: str
    unpublished: bool = False  # says so in its citation: needs no link


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_rule(line: str) -> bool:
    return bool(re.fullmatch(r"\|?[\s:|-]+\|?", line)) and "-" in line


def _table(lines: list[str]) -> tuple[list[str], list[list[str]]]:
    rows = [_cells(l) for l in lines if l.strip().startswith("|") and not _is_rule(l.strip())]
    return (rows[0], rows[1:]) if rows else ([], [])


def _parts(lines: list[str]) -> dict[int, str]:
    """Scene number -> Part, from a table with a `Part` column and scene numbers in its first column."""
    head, rows = _table(lines)
    heads = [h.lower() for h in head]
    pi = next((i for i, h in enumerate(heads) if h.startswith("part")), -1)
    if pi < 1:
        return {}
    return {int(r[0]): r[pi] for r in rows if len(r) > pi and r[0].isdigit() and r[pi]}


def parse_script(path: Path) -> Script:
    path = Path(path)
    if not path.is_file():
        raise EVError(f"no script at {path}")
    script = Script(path)
    scene: Scene | None = None
    section = ""  # "scene", "pron", "onscreen" or "other"
    others: list[list[str]] = []  # the lines of each non-scene section
    table: list[str] = []
    scenes_over = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            m = SCENE_HEAD.match(line)
            if m and not scenes_over:
                scene = Scene(int(m.group(2)), m.group(3))
                script.scenes.append(scene)
                section = "scene"
                continue
            if script.scenes:
                scenes_over = True
            scene = None
            name = line[3:].strip().lower()
            section = "pron" if name == "pronunciation" else "onscreen" if name == ON_SCREEN else "other"
            if section == "other":
                others.append([])
            elif section == "onscreen":
                table = []
            continue
        if section == "scene" and scene is not None:
            if line.startswith(">"):
                text = line[1:].strip()
                if text:
                    scene.paras.append(text)
            elif line.startswith("**Show:**"):
                text = line[len("**Show:**"):].strip()
                tail = SOURCES_TAIL.search(text)
                if tail:
                    scene.cites.extend(c for c in CITE.findall(tail.group(1)) if c not in scene.cites)
                    text = text[:tail.start()].strip()
                scene.show.append(text)
            for c in CITE.findall(line) if line.startswith(">") else []:
                if c not in scene.cites:
                    scene.cites.append(c)
        elif section == "pron":
            m = re.match(r"^-\s+(.+?)\s*(?:→|->)\s*(.+?)\s*$", line)
            if m:
                script.pronunciation[m.group(1)] = m.group(2)
        elif section == "onscreen":
            table.append(line)
        elif section == "other":
            others[-1].append(line)
    if not _table(table)[1]:  # a translated heading: find the table by its [S#] column
        table = next((t for t in others if any(CITE.search(r[-1]) for r in _table(t)[1] if r)), [])
    _, rows = _table(table)
    parts = next((p for t in others if (p := _parts(t))), {})
    for sc in script.scenes:
        sc.part = parts.get(sc.n)
    for r in rows:
        if len(r) >= 2:
            script.on_screen.append(Row(r[-2], CITE.findall(r[-1])))
    return script


SOURCE_LINE = re.compile(r"^-\s+\*\*\[(S\d+)\]\*\*\s*(.*)$")
URL = re.compile(r"https?://(?:[^\s()<>\]]|\([^\s()<>]*\))+")  # keeps balanced brackets: /wiki/Mercury_(planet)
READ_AT = re.compile(r"\s*(?:—\s*)?Read:")
DOI = re.compile(r"\bdoi:\s*(10\.\d{4,9}/\S+)", re.I)
ARXIV = re.compile(r"\barXiv:\s*(\d{4}\.\d{4,5}(?:v\d+)?)", re.I)


def _identifier_link(text: str) -> str:
    """The link of a source given by its DOI (doi:10.…) or arXiv number (arXiv:2101.00001), or ""."""
    if m := DOI.search(text):
        return "https://doi.org/" + m.group(1).rstrip(".,;)")
    if m := ARXIV.search(text):
        return "https://arxiv.org/abs/" + m.group(1)
    return ""


def _entries(text: str) -> list[str]:
    """Each list item as one line: an item wrapped over indented lines below it is joined back together."""
    out: list[str] = []
    joining = False
    for line in text.splitlines():
        if line.startswith("- "):
            out.append(line)
            joining = True
        elif joining and line.strip() and line[:1] in " \t":
            out[-1] += " " + line.strip()
        else:
            joining = False
    return out


def parse_sources(path: Path) -> dict[str, Source]:
    path = Path(path)
    if not path.is_file():
        raise EVError(f"no sources file at {path}")
    out: dict[str, Source] = {}
    for line in _entries(path.read_text(encoding="utf-8")):
        m = SOURCE_LINE.match(line)
        if not m:
            continue
        sid, rest = m.groups()
        u = URL.search(rest)
        read_at = READ_AT.search(rest)
        if u:
            url, citation, tail = u.group(0).rstrip(".,;"), rest[:u.start()], rest[u.end():]
        else:
            url = _identifier_link(rest)
            fields = re.search(r"\s*(?:—\s*)?(?:Read|Supports|Correction|Caveat):", rest)  # the citation ends here
            cut = min([m.start() for m in (read_at, fields) if m] or [len(rest)])
            citation, tail = rest[:cut], rest[cut:]
        citation = citation.strip().rstrip("—").strip().rstrip(".").strip()
        read = re.search(r"Read:\s*(.*?)(?=\s*(?:Supports:|Correction:|Caveat:)|$)", tail)
        supports = re.search(r'Supports:\s*"(.*?)"', tail) or re.search(r"Supports:\s*(.*?)(?=\s*(?:Correction:|Caveat:)|$)", tail)
        note = re.search(r"((?:Correction|Caveat):.*)$", tail)
        out[sid] = Source(sid, citation, url, read.group(1).strip().rstrip(".").strip() if read else "",
                          supports.group(1).strip() if supports else "", note.group(1).strip() if note else "",
                          bool(re.search(r"\bunpublished\b", citation, re.I)))
    return out
