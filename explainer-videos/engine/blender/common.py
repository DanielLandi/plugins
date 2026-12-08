"""Rendering for a video's Blender scripts. Runs in Blender's own Python: standard library and bpy only.

`blender <slug> <script> still|render` runs the script with these environment variables set:

    EV_VIDEO    the video's folder (clips.json is written here)
    EV_SOURCE   the results folder's _source (clips go to EV_SOURCE/clips)
    EV_WORK     the work folder (frames and stills are rendered here, never into the project)
    EV_LANG     the language being rendered; EV_PRIMARY the video's first language

A script builds its scene, then ends with:

    from common import main                               # the command adds this folder to sys.path
    main("orbit", 240, lambda f: pose(f))                 # pose(f) sets the scene to frame f

`still` renders one frame to the work folder (`still --frame 120` passes `-- still 120`; default 0). `render` renders
every frame, encodes _source/clips/<name>.mp4 (BT.709-tagged), and records {frames, w, h} for it in the video's
clips.json. A language other than the primary one gets its own clip, <name>-<lang>, which the scene code picks
automatically.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading

import bpy

FPS = 30


def _env(name, default=""):
    return os.environ.get(name) or default


def clip_name(name):
    lang, primary = _env("EV_LANG"), _env("EV_PRIMARY")
    return f"{name}-{lang}" if lang and primary and lang != primary else name


def _work():
    return _env("EV_WORK") or os.path.join(tempfile.gettempdir(), "explainer-videos-blender")


def _encode(pattern, out):
    """PNG frames -> h264 mp4, converted and tagged BT.709 so the browser that renders the film shows the colours as rendered."""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", pattern,
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
         "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-movflags", "+faststart", out],
        check=True)


def _lock(fh):
    if sys.platform == "win32":
        import msvcrt
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)  # retries for 10 s, then raises
    else:
        import fcntl
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)


def _unlock(fh):
    if sys.platform == "win32":
        import msvcrt
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def write_clip_entry(name, frames, w, h):
    """Add the clip to the video's clips.json, merging with the other clips' entries, with an atomic replace. Two
    renders finishing at once take turns (clips.json.lock), so neither entry is lost."""
    video = _env("EV_VIDEO")
    if not video:
        raise SystemExit("EV_VIDEO is not set: run this through `blender <slug> <script> still|render`")
    path = os.path.join(video, "clips.json")
    with open(path + ".lock", "a+b") as lock:
        _lock(lock)
        try:
            try:
                with open(path, encoding="utf-8") as fh:
                    clips = json.load(fh)
            except (OSError, ValueError):
                clips = {}
            clips[name] = {"frames": frames, "w": w, "h": h}
            tmp = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
            try:
                with open(tmp, "w", encoding="utf-8") as fh:  # the usual file mode, like the file it replaces
                    json.dump(clips, fh, indent=1, sort_keys=True)
                    fh.write("\n")
                os.replace(tmp, path)
            except BaseException:
                if os.path.exists(tmp):
                    os.remove(tmp)
                raise
        finally:
            _unlock(lock)


def main(name, frames, render_fn):
    """Render as the command line says (`-- still [frame]` or `-- render`); render_fn(f) poses the scene at frame f."""
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 0, frames - 1
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["still"]
    cname = clip_name(name)
    if args[0] == "still":
        f = int(args[1]) if len(args) > 1 else 0
        if not 0 <= f < frames:
            raise SystemExit(f"frame {f} is not in the clip: its frames are 0 to {frames - 1}")
        out = os.path.join(_work(), "stills", f"blender-{cname}-{f:04d}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        render_fn(f)
        scene.frame_set(f)
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        print(f"STILL {out}")
        return
    if args[0] != "render":
        raise SystemExit(f"expected still or render, got '{args[0]}'")
    folder = os.path.join(_work(), "blender", cname)
    os.makedirs(folder, exist_ok=True)
    for old in os.listdir(folder):
        os.remove(os.path.join(folder, old))
    for f in range(frames):
        render_fn(f)
        scene.frame_set(f)
        scene.render.filepath = os.path.join(folder, f"f{f:05d}.png")
        bpy.ops.render.render(write_still=True)
    out = os.path.join(_env("EV_SOURCE"), "clips", f"{cname}.mp4")
    _encode(os.path.join(folder, "f%05d.png"), out)
    pct = scene.render.resolution_percentage  # the frames are rendered at this share of the set size
    write_clip_entry(cname, frames, scene.render.resolution_x * pct // 100, scene.render.resolution_y * pct // 100)
    print(f"CLIP {out} ({frames} frames)")
