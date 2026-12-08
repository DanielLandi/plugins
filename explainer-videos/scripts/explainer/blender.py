"""Run a video's Blender script (`<video>/blender/<script>.py`) headless, with the plugin's common.py on the path."""
import json
import os
import shutil
import subprocess
from pathlib import Path

from .engine import PLUGIN_ENGINE
from .errors import EVError
from .timeline import language
from .video import Video

ENGINE_BLENDER = PLUGIN_ENGINE / "blender"
MAC_APP = Path("/Applications/Blender.app/Contents/MacOS/Blender")
_run = subprocess.run


def find_blender() -> str:
    found = shutil.which("blender")
    if found:
        return found
    if MAC_APP.is_file():
        return str(MAC_APP)
    raise EVError("blender not found: install it from https://www.blender.org (only 3D clips need it)")


# Blender's Python ignores PYTHONPATH, so this runs first and adds the folders in EV_BLENDER_PATH (a JSON list) to
# the end of sys.path: the plugin's helpers (common, cuelib), then the video's blender/ folder, so a script can import
# its own modules too. At the end, so a video's module named like a standard or Blender module never replaces it.
BOOT = "import json, os, sys; sys.path.extend(json.loads(os.environ['EV_BLENDER_PATH']))"


def run(video: Video, script: str, mode: str, lang: str | None, frame: int | None = None) -> int:
    """`blender -b -P <script> -- still [frame]|render`; returns Blender's exit code."""
    if mode not in ("still", "render"):
        raise EVError(f"mode is still or render, not '{mode}'")
    if frame is not None and mode != "still":
        raise EVError("--frame picks the frame of a still; a render makes every frame")
    if frame is not None and frame < 0:
        raise EVError(f"--frame is a frame of the clip, 0 or more (not {frame})")
    path = video.dir / "blender" / (script if script.endswith(".py") else script + ".py")
    if not path.is_file():
        raise EVError(f"no script {path}: write it in the video's blender/ folder")
    code = language(video, lang)
    env = dict(os.environ)
    env.update(EV_BLENDER_PATH=json.dumps([str(ENGINE_BLENDER), str(path.parent)]),
               EV_VIDEO=str(video.dir), EV_SOURCE=str(video.source), EV_WORK=str(video.work),
               EV_LANG=code, EV_PRIMARY=video.primary)
    args = [mode] + ([str(frame)] if frame is not None else [])
    return _run([find_blender(), "-b", "--python-exit-code", "1", "--python-expr", BOOT, "-P", str(path), "--", *args],
                env=env).returncode
