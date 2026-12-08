"""Building a video's scenes: type-check them against the kit, open Remotion Studio, render stills at the narration's
cues, and list on-screen strings that have no translation."""
import contextlib
import json
import subprocess
from pathlib import Path

from . import engine
from .errors import EVError
from .timeline import language
from .video import Video


@contextlib.contextmanager
def engine_session(video: Video, lang: str | None):
    """(engine folder, entry, tool environment) for one command; the engine is leased until the command ends."""
    env_lang = language(video, lang)
    rt = engine.ensure_ready(video.slug)
    try:
        entry = engine.write_entry(rt, video)
        yield rt, entry, engine.tool_env(rt, video, env_lang)
    finally:
        engine.release_leases()


def typecheck(video: Video) -> int:
    with engine_session(video, None) as (rt, _entry, env):
        return engine.run_node([*engine.tool(rt, "tsc"), "-p", str(engine.typecheck_config(rt, video))], rt, env)


def studio(video: Video, lang: str | None) -> int:
    with engine_session(video, lang) as (rt, entry, env):
        return engine.run_node([*engine.tool(rt, "remotion"), "studio", str(entry), f"--public-dir={env['EV_SOURCE']}"],
                               rt, env)


def stills_dir(video: Video, lang: str | None) -> Path:
    return video.work / "stills" / language(video, lang)


def stills(video: Video, scene: int, lang: str | None, cues: bool, every: int | None,
           frames: list[int] | tuple = (), after: int = 14) -> Path:
    """Render stills of one scene (frames relative to the scene) and tile them four to a sheet. With cues, one
    still `after` frames past every phrase the scene's code is timed to; with every, one each `every` frames.
    Returns the folder they are in (the video's work folder, stills/<lang>)."""
    code = language(video, lang)
    tl_file = video.timeline_path(code)
    if not tl_file.is_file():
        raise EVError(f"no {tl_file.name} yet: run `timeline {video.slug}"
                      + (f" --lang {code}" if code != video.primary else "") + "` first")
    tl = json.loads(tl_file.read_text(encoding="utf-8"))
    sc = next((s for s in tl.get("scenes", []) if s.get("id") == scene), None)
    if sc is None:
        raise EVError(f"{tl_file.name} has no scene {scene}")
    if not cues and not every and not frames:
        raise EVError("say which stills: frame numbers, --cues or --every N")
    if bad := [f for f in frames if not 0 <= f < sc["dur"]]:
        raise EVError(f"frame {bad[0]} is not in the scene: scene {scene} has frames 0 to {sc['dur'] - 1} "
                      "(counted from its start)")
    out = stills_dir(video, code)
    with engine_session(video, code) as (rt, _entry, env):
        link = Path(env["EV_VIDEO"])
        cmd = [*engine.tool(rt, "tsx"), "tools/stills.mts", str(scene), *map(str, frames), "--out", str(out),
               "--timeline", str(link / tl_file.name), "--after", str(after)]
        table = video.cues_path(code)
        if code != video.primary and table.is_file():
            cmd += ["--cue-table", str(link / table.name)]
        if cues:
            cmd.append("--cues")
        if every:
            cmd += ["--every", str(every)]
        if engine.run_node(cmd, rt, env):
            raise EVError(f"the stills of scene {scene} failed (the reason is above)")
    return out


def strings_check(video: Video, rt: Path | None = None) -> list[str]:
    """On-screen strings in the video's code that are not wrapped for translation (t, tr, same), and t() calls that
    lack one of the video's languages. One line each: `<file>:<line>  "<text>"  (<why>)`."""
    rt = rt or engine.ensure_ready()
    langs = video.languages
    r = subprocess.run([engine.node(), str(rt / "tools" / "strings-check.mjs"), str(video.dir), "--langs", ",".join(langs)],
                       cwd=rt, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise EVError(f"strings check could not run: {(r.stderr.strip().splitlines() or ['no output'])[-1]}")
    return [f"{i['file']}:{i['line']}  {json.dumps(i['text'], ensure_ascii=False)}  ({i['why']})"
            for i in json.loads(r.stdout)]
