"""Generated pictures: prompts come from the video's plan.md `## Pictures` section (`- name: prompt`)."""
import re
from pathlib import Path

from . import credits, gemini, keys, prices
from .errors import EVError
from .spend import Ledger, claim, effective_cap, release
from .video import Video

AUTHOR = "Gemini 3.1 Flash Image"
_ITEM = re.compile(r"^\s*-\s*([A-Za-z0-9][\w.-]*)\s*:\s*(.+?)\s*$")
_STYLE = re.compile(r"^\s*(?:-\s*)?style\s*:\s*(.+?)\s*$", re.I)


def pictures(video: Video) -> tuple[dict[str, str], str | None]:
    """({name: prompt}, style) from plan.md's `## Pictures` section; empty when the file or section is missing."""
    plan = video.dir / "plan.md"
    found: dict[str, str] = {}
    style = None
    inside = False
    for line in (plan.read_text(encoding="utf-8").splitlines() if plan.is_file() else []):
        if line.startswith("#"):
            inside = bool(re.fullmatch(r"##\s+Pictures\s*", line))
            continue
        if not inside:
            continue
        if m := _STYLE.match(line):
            style = m.group(1)
        elif m := _ITEM.match(line):
            found[m.group(1)] = m.group(2)
    return found, style


def prompt_for(video: Video, name: str) -> tuple[str, str | None]:
    found, style = pictures(video)
    if name not in found:
        raise EVError(f"no picture '{name}' in {video.dir / 'plan.md'} under `## Pictures` "
                      f"(write `- {name}: what it shows`)" + (f"; there: {', '.join(found)}" if found else ""))
    return found[name], style


def _next_take(folder: Path, name: str) -> int:
    """The next free take number; a take still being made (its `.part` claim) counts as taken."""
    pat = re.compile(rf"{re.escape(name)}\.take-(\d+)\.png(?:\.part)?")
    taken = [int(m.group(1)) for p in folder.glob(f"{name}.take-*") if (m := pat.fullmatch(p.name))]
    return max(taken, default=0) + 1


def make(video: Video, name: str, prompt: str, style: str | None, cap: float | None) -> Path:
    """One paid image (16:9, 1K) written as generated/<name>.take-K.png; takes are never overwritten."""
    if not re.fullmatch(r"[A-Za-z0-9][\w.-]*", name):
        raise EVError(f"'{name}' is not a picture name: use letters, digits, - and _")
    text = f"{prompt} {style}".strip() if style else prompt
    ledger = Ledger(video.dir / "spend.md", effective_cap(video, cap))
    folder = video.source / "generated"
    folder.mkdir(parents=True, exist_ok=True)
    key = keys.get("GEMINI_API_KEY")  # before the row: a missing key must not cost a failed (charged) row
    claimed: list[Path] = []

    def pick() -> str:  # under the ledger's lock: two parallel calls never get the same take
        k = _next_take(folder, name)
        claimed.append(claim(folder / f"{name}.take-{k}.png"))
        return f"{name} take {k}"
    try:
        row = ledger.begin("Gemini image", pick, "1 image", prices.cost_of("gemini-image", 1))
        try:
            data = gemini.interact(key, prices.GEMINI_IMAGE_MODEL, text,
                                   {"type": "image", "aspect_ratio": "16:9", "image_size": "1K"}, "image")
        except BaseException:
            ledger.close(row, "failed")
            raise
        ledger.close(row, "done")
        out = claimed[0]
        with out.open("xb") as f:
            f.write(data)
    finally:
        for c in claimed:
            release(c)
    out.with_suffix(".txt").write_text(f"model: {prices.GEMINI_IMAGE_MODEL}\nprompt: {text}\n", encoding="utf-8")
    credits.add(video, {"file": f"generated/{out.name}", "title": name, "author": AUTHOR, "licence": "generated",
                        "source_url": "", "kind": "generated"})
    return out
