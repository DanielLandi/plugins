"""A video's style.md: banned terms and words, pace, loudness, caption width, narrator."""
import re
from dataclasses import dataclass, field
from pathlib import Path

from .errors import EVError

KEY = re.compile(r"^\s*(?:-\s+)?(pace|loudness|caption_chars|narrator)\s*:\s*(.+?)\s*$")


@dataclass(frozen=True)
class Style:
    banned_terms: list[str] = field(default_factory=list)
    banned_words: list[str] = field(default_factory=list)
    pace: tuple[int, int] = (140, 175)
    loudness: float = -14.0
    caption_chars: int = 42
    narrator: str = "we"


def load_style(path: Path) -> Style:
    path = Path(path)
    if not path.is_file():
        raise EVError(f"no style file at {path}")
    terms: list[str] = []
    words: list[str] = []
    values: dict[str, str] = {}
    section = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            section = line.lstrip("#").strip().lower()
            continue
        if m := KEY.match(line):
            values[m.group(1)] = m.group(2)
        elif line.startswith("- ") and line[2:].strip():
            if section == "banned terms":
                terms.append(line[2:].strip())
            elif section == "banned words":
                words.append(line[2:].strip())
    base = Style()
    try:
        pace = base.pace
        if "pace" in values:
            lo, hi = re.split(r"\s*[-–]\s*", values["pace"])
            pace = (int(lo), int(hi))
        return Style(terms, words, pace, float(values.get("loudness", base.loudness)),
                     int(values.get("caption_chars", base.caption_chars)), values.get("narrator", base.narrator))
    except ValueError as e:
        raise EVError(f"{path}: a number is not valid ({e}); pace is like `pace: 140-175`") from e
