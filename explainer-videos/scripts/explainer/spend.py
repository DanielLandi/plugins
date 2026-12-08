"""The spend ledger: one table row per paid call, written before the call and closed after it."""
import contextlib
import math
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Callable, Literal

from .errors import EVError
from .filelock import file_lock
from .video import Video

HEADER = "| Time | Service | What | Units | Cost | Running total | State |"
RULE = "|---|---|---|---|---|---|---|"
INTRO = ("# Spend\n\nOne row per paid call, written before the call and closed `done` or `failed` after it. "
         "A failed call still counts as charged.\n\n")
_BEFORE = re.compile(r"^Running total before it: \$([0-9]+(?:\.[0-9]+)?)\s*$", re.M)
_RULE_LINE = re.compile(r"\|(?:\s*:?-+:?\s*\|)+")
_COST = re.compile(r"\$([0-9]+(?:\.[0-9]+)?)")


def effective_cap(video: Video, cli_cap: float | None) -> float:
    """The smaller of video.yaml `cap` and `--cap` when given. 0 refuses every paid call."""
    raw = video.cfg.get("cap", 0)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw) or raw < 0:
        raise EVError(f"{video.dir / 'video.yaml'}: cap must be a number of dollars, 0 or more")
    if cli_cap is None:
        return float(raw)
    if not math.isfinite(cli_cap) or cli_cap < 0:
        raise EVError("--cap must be 0 or more")
    return min(float(raw), float(cli_cap))


def _cell(text) -> str:
    return " ".join(str(text).replace("|", "/").split())


def _money(x: float) -> str:
    return f"${x:.2f}"


def _amount(x) -> bool:
    """A finite number, 0 or more (never a bool or a string)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0


def _cost_of(cell: str, where: str) -> float:
    m = _COST.fullmatch(cell)
    if not m or not math.isfinite(value := float(m.group(1))):
        raise EVError(f"{where}: the cost cell '{cell}' is not an amount like $0.07: fix it so the cap can count it")
    return value


class Ledger:
    """spend.md. Every change (the cap check with its new row, a close) happens under `spend.md.lock`, so parallel
    commands never pass the cap together. Existing text is never dropped; a table it cannot read is refused."""

    def __init__(self, path: Path, cap: float):
        if not _amount(cap):
            raise EVError(f"the cap must be a number of dollars, 0 or more (got {cap!r})")
        self.path = Path(path)
        self.cap = float(cap)

    @contextlib.contextmanager
    def _locked(self):
        with file_lock(self.path.with_name(self.path.name + ".lock"), 60.0,
                       busy=f"{self.path} has been held by another paid call for a minute: try again when it ends"):
            yield

    def _read(self) -> str:
        if self.path.is_file():
            return self.path.read_text(encoding="utf-8")
        return ""

    def _rows(self, text: str) -> list[tuple[int, list[str]]]:
        """(line index, 7 cells) of every row under the header. Raises on a row it cannot count."""
        rows, header = [], False
        for i, line in enumerate(text.splitlines()):
            s = line.strip()
            if not s.startswith("|"):
                continue
            if s == HEADER:
                header = True
                continue
            if _RULE_LINE.fullmatch(s):
                continue
            where = f"{self.path}, line {i + 1}"
            if not header:
                raise EVError(f"{where}: a table row with no header line above it. Restore the header exactly as "
                              f"`{HEADER}` so every row counts against the cap")
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) != 7:
                raise EVError(f"{where}: a row needs the 7 cells of `{HEADER}`, this one has {len(cells)}")
            _cost_of(cells[4], where)
            rows.append((i, cells))
        return rows

    def _total(self, text: str, rows: list[tuple[int, list[str]]]) -> float:
        m = _BEFORE.search(text)
        base = float(m.group(1)) if m else 0.0
        return round(base + sum(_cost_of(cells[4], "") for _, cells in rows), 2)

    def total(self) -> float:
        text = self._read()
        return self._total(text, self._rows(text))

    def _write(self, text: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, self.path)

    def begin(self, service: str, what: str | Callable[[], str], units, cost: float) -> int:
        """Record a call about to be made; returns its row number. Raises before writing if it would pass the cap.
        `what` may be a function: it runs under the lock once the cap allows the call (to pick a take number)."""
        if not _amount(cost):
            raise EVError(f"a call's cost must be a number, 0 or more (got {cost})")
        with self._locked():
            text = self._read()
            rows = self._rows(text)
            total = self._total(text, rows)
            if round(total + cost, 2) > round(self.cap, 2):
                raise EVError(f"cap {_money(self.cap)} would be passed: {_money(total)} spent so far, "
                              f"this call costs {_money(cost)}. Raise `cap` in video.yaml to allow it.")
            label = what() if callable(what) else what
            if HEADER not in (line.strip() for line in text.splitlines()):
                if not text.strip():
                    text = INTRO + "Running total before it: $0.00\n\n"
                else:
                    text = text.rstrip("\n") + "\n\n"
                text += HEADER + "\n" + RULE + "\n"
            if not text.endswith("\n"):
                text += "\n"
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            row = (f"| {now} | {_cell(service)} | {_cell(label)} | {_cell(units)} | {_money(cost)} "
                   f"| {_money(total + cost)} | open |\n")
            self._write(text + row)
            return len(rows) + 1

    def close(self, row: int, state: Literal["done", "failed"]) -> None:
        if state not in ("done", "failed"):
            raise EVError(f"a call closes as done or failed, not '{state}'")
        with self._locked():
            text = self._read()
            rows = self._rows(text)
            if not 1 <= row <= len(rows):
                raise EVError(f"{self.path} has no row {row}")
            i, cells = rows[row - 1]
            if cells[-1] != "open":
                raise EVError(f"{self.path}: row {row} is already {cells[-1]}; only an open row is closed")
            lines = text.splitlines()
            lines[i] = "| " + " | ".join(cells[:-1] + [state]) + " |"
            self._write("\n".join(lines) + "\n")


def claim(path: Path) -> Path:
    """Reserve `path` for a paid call in flight, as `<path>.part`; call it from Ledger.begin's `what` so the number
    is picked under the ledger's lock. Raises when the file or its claim exists. Returns path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    if path.exists():
        raise EVError(f"{path.name} exists: it is never overwritten")
    try:
        with part.open("x", encoding="utf-8"):
            pass
    except FileExistsError:
        raise EVError(f"another command is making {path.name} now. If none is running (one was stopped before it "
                      f"finished), delete {part} and try again") from None
    return path


def release(path: Path) -> None:
    """Drop the claim on `path` (once the file is written, or the call failed)."""
    path.with_name(path.name + ".part").unlink(missing_ok=True)
