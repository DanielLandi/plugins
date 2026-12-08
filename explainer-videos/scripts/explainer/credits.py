"""credits.json in _source: one entry per generated or downloaded file, for the description's credits."""
import json
import os
from pathlib import Path

from .video import Video


def add(video: Video, entry: dict) -> None:
    """Append {file, title, author, licence, source_url, kind}; an entry for the same file is replaced, never doubled."""
    path = video.source / "credits.json"
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        items = []
    items = [c for c in items if c.get("file") != entry["file"]] + [entry]
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)
