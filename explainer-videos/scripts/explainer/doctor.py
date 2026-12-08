"""Check the tools the plugin needs, the explainers folder and the keys, and install the video engine's packages.

Each line starts with what to do about it: `ok`, `fix` (the plugin cannot work until it is fixed), `todo` (a step
not done yet) or `note` (optional, or for information)."""
import os
import platform
import re
import shutil
import subprocess
import sys

from . import __version__, engine, keys
from .errors import EVError
from .workspace import load_workspace, saved_home

NEEDS = {
    "uv": "https://docs.astral.sh/uv/getting-started/installation/",
    "node": "https://nodejs.org (version 20 or newer)",
    "ffmpeg": "https://ffmpeg.org/download.html (macOS: brew install ffmpeg)",
    "ffprobe": "comes with ffmpeg",
}


def _node_major() -> int:
    try:
        out = subprocess.run([shutil.which("node"), "--version"], capture_output=True, text=True, encoding="utf-8",
                             timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return 0
    m = re.match(r"v(\d+)", out.strip())
    return int(m.group(1)) if m else 0


def _optional() -> list[str]:
    lines = []
    if shutil.which("blender"):
        lines.append("ok   blender (3D clips)")
    else:
        lines.append("note blender not found: only 3D clips need it (https://www.blender.org); the rest works without")
    if sys.platform == "darwin" and platform.machine() == "arm64":
        lines.append("note mlx-whisper (transcribe) is fetched by uv the first time a take is checked")
    else:
        lines.append("note mlx-whisper needs a Mac with Apple Silicon: transcribe will not run here; the rest works")
    return lines


def _workspace() -> str:
    try:
        ws = load_workspace()
        return f"ok   explainers folder {ws.root} (results in {ws.results_dir}, work in {ws.work_dir})"
    except EVError as e:
        if saved_home() is None and not os.environ.get("EXPLAINER_VIDEOS_HOME"):
            return "todo explainers folder: none yet; run `init --path <folder>`"
        return f"fix  explainers folder: {e}"


def _keys() -> list[str]:
    try:
        rows = keys.check()
    except EVError as e:
        return [f"fix  keys: {e}"]
    return [f"{'ok  ' if ok else 'todo'} {name} key: {msg}" for name, ok, msg in rows]


def _engine(install: bool) -> tuple[list[str], bool]:
    with engine.engine_lock(engine.runtime_dir()) as rt:
        engine.sync_runtime(dest=rt)
        if not engine.is_installed(rt):
            seed = engine.seed_modules(rt)
            if seed is not None:
                print(f"ok   video engine's packages seeded from {seed}", flush=True)
        if engine.is_installed(rt):
            return [f"ok   video engine installed in {rt}"], True
        if not install:
            return ["todo video engine not installed: run `doctor` (without --no-install)"], False
        print(f"installing the video engine's packages in {rt} (about 600 MB, once)…", flush=True)
        engine.install(rt)
        return ["ok   video engine installed"], True


def run(no_install: bool = False, no_keys: bool = False) -> int:
    print(f"ok   explainer-videos {__version__}", flush=True)
    missing = [f"fix  {tool} not found: {how}" for tool, how in NEEDS.items() if not shutil.which(tool)]
    if shutil.which("node") and _node_major() < 20:
        missing.append("fix  Node is older than 20: install a current LTS from https://nodejs.org")
    folder = _workspace()
    for line in [*missing, *_optional(), folder]:
        print(line, flush=True)  # before npm, which writes straight to the terminal
    if missing:
        return 1
    try:
        lines, ok = _engine(not no_install)
    except EVError as e:
        lines, ok = [f"fix  video engine: {e}"], False
    for line in lines:
        print(line)
    if not no_keys:
        for line in _keys():
            print(line)
    return 0 if ok and not folder.startswith("fix") else 1
