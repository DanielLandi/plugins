"""One video: its project folder, results folder, work folder and video.yaml."""
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import __version__
from .errors import EVError
from .workspace import Workspace

TEMPLATE = Path(__file__).resolve().parents[2] / "engine" / "template"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SOURCE_DIRS = ("narration", "music", "images", "generated", "clips")


@dataclass(frozen=True)
class Video:
    slug: str
    dir: Path
    results: Path
    source: Path
    work: Path
    cfg: dict

    @property
    def primary(self) -> str:
        return (self.cfg.get("languages") or ["en"])[0]

    def lang_suffix(self, code: str | None) -> str:
        return "" if not code or code == self.primary else f".{code}"

    def script_path(self, lang: str | None = None) -> Path:
        return self.dir / f"script{self.lang_suffix(lang)}.md"

    def timeline_path(self, lang: str | None = None) -> Path:
        return self.dir / f"timeline{self.lang_suffix(lang)}.json"

    def takes_dir(self, lang: str | None = None) -> Path:
        suffix = self.lang_suffix(lang)  # the primary language's takes sit directly in narration/
        return self.source / "narration" / lang if suffix else self.source / "narration"

    def film(self, lang: str | None = None, name: str | None = None) -> Path:
        return self.results / f"{name or self.slug}{self.lang_suffix(lang)}.mp4"


def _paths(ws: Workspace, slug: str) -> tuple[Path, Path, Path]:
    return ws.explainers_dir / slug, ws.results_dir / slug, ws.work_dir / slug


def load_video(ws: Workspace, slug: str) -> Video:
    if not isinstance(slug, str) or not SLUG.fullmatch(slug):  # never a path out of the explainers folder
        raise EVError(f"'{slug}' is not a video name: use lowercase letters, digits and single hyphens, like sky-blue")
    d, results, work = _paths(ws, slug)
    f = d / "video.yaml"
    if not f.is_file():
        raise EVError(f"no video '{slug}' in {ws.explainers_dir}: make it with `new {slug} --title ...`")
    try:
        cfg = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise EVError(f"{f}: not valid YAML ({e})") from e
    if not isinstance(cfg, dict):
        raise EVError(f"{f}: expected a mapping")
    return Video(slug, d, results, results / "_source", work, cfg)


def new_video(ws: Workspace, slug: str, title: str) -> Video:
    if not SLUG.fullmatch(slug):
        raise EVError(f"'{slug}' is not a valid name: use lowercase letters, digits and single hyphens, like sky-blue")
    d, results, work = _paths(ws, slug)
    if d.exists():
        raise EVError(f"{d} already exists: pick another name or open that video")
    if ws.house_style is not None and not ws.house_style.is_file():
        raise EVError(f"house_style {ws.house_style} is not a file")
    one_line = " ".join(title.split())
    made_results = not results.exists()
    try:
        shutil.copytree(TEMPLATE, d)
        cfg_file = d / "video.yaml"
        cfg = yaml.safe_load(cfg_file.read_text(encoding="utf-8"))
        cfg.update(slug=slug, title=one_line, plugin_version=__version__)
        cfg_file.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
        for f in d.rglob("*"):
            if f.is_file() and f.suffix in {".md", ".ts", ".tsx"}:
                text = f.read_text(encoding="utf-8")
                # Code files get the title as a string literal; text files get it as written.
                new = text.replace('"__TITLE__"', json.dumps(one_line)) if f.suffix != ".md" else text
                new = new.replace("__SLUG__", slug).replace("__TITLE__", one_line).replace("__VERSION__", __version__)
                if new != text:
                    f.write_text(new, encoding="utf-8")
        if ws.house_style is not None:
            shutil.copyfile(ws.house_style, d / "style.md")
        for sub in SOURCE_DIRS:
            (results / "_source" / sub).mkdir(parents=True, exist_ok=True)
        video = load_video(ws, slug)
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        if made_results:
            shutil.rmtree(results, ignore_errors=True)
        raise
    return video
