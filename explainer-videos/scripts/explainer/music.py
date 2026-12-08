"""Music beds from Lyria: one paid track per call, written as music/bed-N.mp3 with its prompt beside it."""
from pathlib import Path

from . import gemini, keys, prices
from .errors import EVError
from .spend import Ledger, claim, effective_cap, release
from .video import Video


def make(video: Video, n: int, prompt: str, cap: float | None) -> Path:
    out = video.source / "music" / f"bed-{n}.mp3"
    if out.exists():
        raise EVError(f"{out.name} exists: a track is never overwritten, pick another number")
    if not prompt.strip():
        raise EVError("say what the music should be like")
    ledger = Ledger(video.dir / "spend.md", effective_cap(video, cap))
    key = keys.get("GEMINI_API_KEY")  # before the row: a missing key must not cost a failed (charged) row
    claimed: list[Path] = []

    def pick() -> str:  # under the ledger's lock: two parallel calls for one number never both pay
        claimed.append(claim(out))
        return f"music bed {n}"
    try:
        row = ledger.begin("Lyria", pick, "1 track", prices.cost_of("lyria", 1))
        try:
            data = gemini.interact(key, prices.LYRIA_MODEL, prompt, {"type": "audio"}, "audio")
        except BaseException:
            ledger.close(row, "failed")
            raise
        ledger.close(row, "done")
        with out.open("xb") as f:
            f.write(data)
    finally:
        for c in claimed:
            release(c)
    out.with_suffix(".txt").write_text(prompt.strip() + "\n", encoding="utf-8")
    return out
