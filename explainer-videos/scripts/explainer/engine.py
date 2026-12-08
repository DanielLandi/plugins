"""The Remotion engine runs from a writable copy in the install folder (the plugin folder is replaced on every
update); its npm packages are installed there once by `doctor`. A video's folder stays in the project folder: it is
linked into the engine at .entries/<slug>/video and built through a generated entry, so its scene code imports
'@ev/kit', 'remotion' and 'react' from the engine."""
import contextlib
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .errors import EVError
from .filelock import file_lock
from .timeline import language
from .video import Video
from .workspace import install_dir

PLUGIN_ENGINE = Path(__file__).resolve().parents[2] / "engine"
KEEP = {"node_modules", ".entries", ".leases", "template", "blender"}  # never synced or pruned
LOCK_STAMP = ".installed-lock"
SYNCED = ".synced.json"  # what the last sync copied: the only files a sync may delete
SEED_SKIP = {".cache", ".vite", ".vite-temp", ".package-lock.json"}  # caches and npm's own record: never shared
LEASES = ".leases"  # one file per command using the engine (removed when it ends)
LEASE_MAX_AGE = 48 * 3600


def runtime_dir() -> Path:
    return install_dir() / "engine"


def mv_install_dir() -> Path:
    """music-video's install folder: its engine has most of the same packages, at the same pins."""
    if value := os.environ.get("MV_INSTALL_DIR"):
        return Path(value).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "music-video"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "music-video"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "music-video"


# ---- sync ----------------------------------------------------------------------------------------------------------

def _plan(src: Path, dest: Path) -> tuple[list[str], list[str], list[str]]:
    wanted, copy = [], []
    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if rel.parts[0] in KEEP or not f.is_file():
            continue
        wanted.append(rel.as_posix())
        target, st = dest / rel, f.stat()
        if not target.is_file() or target.stat().st_size != st.st_size or target.stat().st_mtime_ns != st.st_mtime_ns:
            copy.append(rel.as_posix())
    manifest = dest / SYNCED
    before = set(json.loads(manifest.read_text(encoding="utf-8"))) if manifest.is_file() else set()
    return wanted, copy, sorted(before - set(wanted))


def sync_runtime(src: Path | None = None, dest: Path | None = None) -> Path:
    """Copy the plugin's engine into the runtime folder (only files that changed). Files an earlier sync copied and
    the plugin no longer has are removed; nothing else in the folder is touched."""
    src = src or PLUGIN_ENGINE
    dest = dest or runtime_dir()
    wanted, copy, delete = _plan(src, dest)
    for rel in copy:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, target)
    for rel in delete:
        gone = dest / rel
        gone.unlink(missing_ok=True)
        for parent in gone.parents:
            if parent == dest or not parent.is_dir() or any(parent.iterdir()):
                break
            parent.rmdir()
    dest.mkdir(parents=True, exist_ok=True)
    (dest / SYNCED).write_text(json.dumps(wanted), encoding="utf-8")
    return dest


# ---- leases: a command using the engine ---------------------------------------------------------------------------

_held: list[Path] = []


def take_lease(rt: Path, slug: str) -> Path:
    """Mark the engine as in use until this command ends, so no other command reinstalls its packages mid-render."""
    folder = rt / LEASES
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{os.getpid()}-{secrets.token_hex(4)}.json"
    path.write_text(json.dumps({"pid": os.getpid(), "started": time.time(), "video": slug}), encoding="utf-8")
    _held.append(path)
    return path


def release_leases() -> None:
    while _held:
        _held.pop().unlink(missing_ok=True)


def _alive(pid: int) -> bool:
    if sys.platform == "win32":  # never os.kill there: it terminates the process
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
        return bool(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def live_leases(rt: Path) -> list[dict]:
    """Leases of other commands still running; dead, stale or unreadable ones are deleted on sight."""
    live, mine = [], {str(p) for p in _held}
    for path in sorted((rt / LEASES).glob("*.json")) if (rt / LEASES).is_dir() else []:
        if str(path) in mine:
            continue
        try:
            lease = json.loads(path.read_text(encoding="utf-8"))
            ok = time.time() - float(lease["started"]) < LEASE_MAX_AGE and _alive(int(lease["pid"]))
        except (OSError, ValueError, KeyError, TypeError):
            ok = False
        if ok:
            live.append({**lease, "file": str(path)})
        else:
            path.unlink(missing_ok=True)
    return live


def _refuse_if_in_use(rt: Path) -> None:
    if leases := live_leases(rt):
        lease = leases[0]
        raise EVError(f"the engine is in use (pid {lease.get('pid')}, video {lease.get('video')}): wait for it to "
                      f"finish, then run again. If no explainer-videos command is running, delete {lease['file']}")


# ---- packages -----------------------------------------------------------------------------------------------------

def lock_hash(rt: Path) -> str:
    lock = rt / "package-lock.json"
    return hashlib.sha256(lock.read_bytes()).hexdigest() if lock.is_file() else "none"


def is_installed(rt: Path) -> bool:
    stamp = rt / LOCK_STAMP
    return (rt / "node_modules").is_dir() and stamp.is_file() and stamp.read_text(encoding="utf-8") == lock_hash(rt)


def node() -> str:
    found = shutil.which("node")
    if not found:
        raise EVError("Node.js not found: install Node 20 or newer, then run `doctor`")
    return found


# Each tool's own entry script, run by node itself: no npx, so no .cmd shim on Windows re-parsing the arguments.
SCRIPTS = {"remotion": "node_modules/@remotion/cli/remotion-cli.js", "tsx": "node_modules/tsx/dist/cli.mjs",
           "tsc": "node_modules/typescript/bin/tsc"}


def tool(rt: Path, name: str) -> list[str]:
    script = rt / SCRIPTS[name]
    if not script.is_file():
        raise EVError(f"the video engine is missing {name} ({script}): run `doctor`")
    return [node(), str(script)]


def _npm() -> str:
    npm = shutil.which("npm")
    if not npm:
        raise EVError("Node.js (npm) not found: install Node 20 or newer, then run `doctor`")
    return npm


def _browser(rt: Path, run) -> None:
    if run([*tool(rt, "remotion"), "browser", "ensure"], cwd=rt).returncode:
        raise EVError("Remotion could not install its browser")


def install(rt: Path, run=subprocess.run) -> None:
    """npm ci in the engine folder, then Remotion's browser; stamped with the lock it installed."""
    npm = _npm()
    _refuse_if_in_use(rt)
    (rt / LOCK_STAMP).unlink(missing_ok=True)  # until npm ci is done the engine must not look installed
    # --include=dev: the build tools (tsx, typescript) are dev dependencies, which an npm set to omit them would skip.
    if run([npm, "ci", "--include=dev", "--no-audit", "--no-fund"], cwd=rt).returncode:
        raise EVError(f"npm ci failed in {rt}")
    _browser(rt, run)
    (rt / LOCK_STAMP).write_text(lock_hash(rt), encoding="utf-8")


def _locked(rt: Path) -> dict[str, str]:
    """{'node_modules/<path>': version} for every package the engine's lock pins."""
    try:
        packages = json.loads((rt / "package-lock.json").read_text(encoding="utf-8")).get("packages", {})
    except (OSError, ValueError):
        return {}
    return {k: v["version"] for k, v in packages.items() if k.startswith("node_modules/") and v.get("version")}


def _version(modules_parent: Path, key: str) -> str | None:
    try:
        return json.loads((modules_parent / key / "package.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


def _candidates(rt: Path) -> list[Path]:
    """Installed engines to seed from: another explainer-videos engine, then music-video's."""
    out = []
    for root in (install_dir(), mv_install_dir()):
        others = root / "engines"
        for c in [root / "engine", *(sorted(others.iterdir()) if others.is_dir() else [])]:
            if c.resolve() != rt.resolve() and (c / "node_modules").is_dir() and (c / LOCK_STAMP).is_file():
                out.append(c)
    return out


def find_seed(rt: Path) -> tuple[Path, list[str]] | None:
    """(an installed engine to seed rt's packages from, the locked packages it lacks or has at another version).
    One with the same lock comes first; otherwise one with the same Remotion and the most packages in common."""
    want, best = _locked(rt), None
    for c in _candidates(rt):
        if (c / LOCK_STAMP).read_text(encoding="utf-8") == lock_hash(rt) and lock_hash(c) == lock_hash(rt):
            return c, []
        remotion = "node_modules/remotion"
        if remotion not in want or _version(c, remotion) != want[remotion]:
            continue
        missing = [k for k, v in want.items() if _version(c, k) != v]
        if best is None or len(missing) < len(best[1]):
            best = (c, missing)
    return best


def link_tree(src: Path, dest: Path, skip: frozenset[str] | set[str] = frozenset()) -> None:
    """dest as a tree of hard links to src's files (symlinks re-created), leaving out the top-level names in skip.
    npm replaces files rather than rewriting them, so a later install on either side never changes the other.
    Where hard links fail (another volume) the files are copied instead."""
    linking = True

    def place(s: str, d: Path) -> None:
        nonlocal linking
        if linking:
            try:
                os.link(s, d)
                return
            except OSError as e:
                linking = False
                print(f"hard links from {src} to {dest} are not possible ({e}): copying the packages instead…",
                      file=sys.stderr, flush=True)
        shutil.copy2(s, d)

    def walk(s: Path, d: Path, top: bool) -> None:
        d.mkdir(parents=True, exist_ok=True)
        with os.scandir(s) as entries:
            for e in entries:
                if top and e.name in skip:
                    continue
                target = d / e.name
                if e.is_symlink():
                    try:
                        os.symlink(os.readlink(e.path), target, target_is_directory=e.is_dir())
                        continue
                    except OSError:
                        real = Path(e.path).resolve()
                    if real.is_dir() and not Path(s).resolve().is_relative_to(real):
                        walk(real, target, False)
                    elif real.is_file():
                        place(str(real), target)
                elif e.is_dir():
                    walk(Path(e.path), target, False)
                else:
                    place(e.path, target)
    walk(src, dest, True)


def seed_modules(rt: Path, run=subprocess.run, fetch: bool = True) -> Path | None:
    """Give rt the packages of an installed engine by hard links: seconds, and almost no disk (Remotion's browser
    comes with them). Packages the seed lacks (or has at another version) are then fetched by npm against rt's lock;
    with fetch=False such a seed is not used. Returns the engine it seeded from, or None when none fits (then doctor
    installs them)."""
    found = find_seed(rt)
    if found is None or (found[1] and not fetch):
        return None
    seed, missing = found
    _refuse_if_in_use(rt)  # replacing node_modules under a running command breaks it
    (rt / LOCK_STAMP).unlink(missing_ok=True)
    shutil.rmtree(rt / "node_modules", ignore_errors=True)  # an earlier seed may have stopped half-way
    link_tree(seed / "node_modules", rt / "node_modules", SEED_SKIP)
    if missing:
        # --no-save: the lock is the plugin's; npm adds what is missing and removes what the lock does not name.
        cmd = [_npm(), "install", "--include=dev", "--no-save", "--no-audit", "--no-fund", "--prefer-offline"]
        if run(cmd, cwd=rt).returncode:
            raise EVError(f"npm install failed in {rt}: run `doctor` again")
    (rt / LOCK_STAMP).write_text(lock_hash(rt), encoding="utf-8")
    return seed


@contextlib.contextmanager
def engine_lock(rt: Path, timeout: float = 600.0):
    """Only one command at a time changes the engine (sync, seed, install). Renders do not hold it."""
    rt.mkdir(parents=True, exist_ok=True)
    with file_lock(rt / ".lock", timeout,
                   busy=f"another explainer-videos command has been updating the engine in {rt} for "
                        f"{max(1, round(timeout / 60))} minutes: try again when it ends",
                   notice="waiting for another explainer-videos command to finish updating the engine…"):
        yield rt


def ensure_ready(slug: str | None = None) -> Path:
    """The engine, synced and installed (seeded when it can be). With a slug, this command's lease is taken."""
    with engine_lock(runtime_dir()) as rt:
        sync_runtime(dest=rt)
        if not is_installed(rt) and (seed := seed_modules(rt, fetch=False)) is not None:
            print(f"seeded the engine's packages in {rt} from {seed}", file=sys.stderr)
        if not is_installed(rt):
            raise EVError("the video engine's packages are not installed or are out of date: run `doctor`")
        if slug is not None:
            take_lease(rt, slug)
    return rt


# ---- a video inside the engine --------------------------------------------------------------------------------------

def entry_dir(rt: Path, video: Video) -> Path:
    return rt / ".entries" / video.slug


def _link_dir(link: Path, target: Path) -> None:
    """A directory link (a junction on Windows, which needs no admin rights)."""
    if link.is_symlink() or link.exists():
        if link.resolve() == target.resolve():
            return
        link.unlink()
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def linked_video(rt: Path, video: Video) -> Path:
    """The video folder as seen from inside the engine: <rt>/.entries/<slug>/video, a link to the project folder."""
    link = entry_dir(rt, video) / "video"
    link.parent.mkdir(parents=True, exist_ok=True)
    _link_dir(link, video.dir)
    return link


def _write(path: Path, text: str) -> None:
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def _languages(video: Video) -> list[str]:
    return video.languages


def write_entry(rt: Path, video: Video) -> Path:
    """Write .entries/<slug>/index.ts (registers the video's compositions) and data.ts (its timelines, cue tables,
    clips and languages, imported as '@ev/video-data' by the kit). Only files that exist are imported: the kit
    names the command that makes a missing one. Every path goes through the link, so no path is spelled out."""
    link = linked_video(rt, video)
    d = link.parent
    langs = _languages(video)
    lines = ["// Generated by explainer-videos for every build: do not edit.", ""]
    timelines, cue_tables = [], []
    for i, code in enumerate(langs):
        name = video.timeline_path(code).name
        if (video.dir / name).is_file():
            lines.append(f"import tl{i} from {json.dumps('./video/' + name)};")
            timelines.append(f"{json.dumps(code)}: tl{i}")
        cues = video.cues_path(code).name
        if code != video.primary and (video.dir / cues).is_file():
            lines.append(f"import cues{i} from {json.dumps('./video/' + cues)};")
            cue_tables.append(f"{json.dumps(code)}: cues{i}")
    clips = (video.dir / "clips.json").is_file()
    if clips:
        lines.append("import clips from './video/clips.json';")
    lines += ["",
              f"export const SLUG = {json.dumps(video.slug)};",
              f"export const FPS = {int(video.cfg.get('fps') or 30)};",
              f"export const LANGUAGES: string[] = {json.dumps(langs)};",
              f"export const TIMELINES: Record<string, unknown> = {{{', '.join(timelines)}}};",
              f"export const CUES: Record<string, unknown> = {{{', '.join(cue_tables)}}};",
              f"export const CLIPS: Record<string, unknown> = {'clips' if clips else '{}'};", ""]
    _write(d / "data.ts", "\n".join(lines))
    entry = d / "index.ts"
    _write(entry, "// Generated by explainer-videos for every build: do not edit.\n"
                  "import { registerRoot } from 'remotion';\n"
                  "import { makeRoot } from '../../src/Root';\n"
                  "import { SCENES } from './video/scenes';\n"
                  "import { theme } from './video/theme';\n"
                  "import { THUMBS } from './video/thumbs';\n\n"
                  "registerRoot(makeRoot({ scenes: SCENES, theme, thumbs: THUMBS }));\n")
    return entry


def typecheck_config(rt: Path, video: Video) -> Path:
    """A tsconfig that checks one video against the engine, through its link (preserveSymlinks), so packages and
    '@ev/kit' resolve from the engine exactly as for the engine's own files."""
    r = rt.as_posix()
    d = linked_video(rt, video).parent
    cfg = {
        "extends": f"{r}/tsconfig.json",
        "compilerOptions": {
            "baseUrl": ".",
            "noEmit": True,
            "preserveSymlinks": True,
            "paths": {"@ev/kit": [f"{r}/src/kit"], "@ev/kit/*": [f"{r}/src/kit/*"], "@ev/video-data": ["./data.ts"]},
        },
        "include": ["index.ts", "data.ts", "video/**/*.ts", "video/**/*.tsx"],
        "exclude": ["video/node_modules", "video/blender"],
    }
    path = d / "tsconfig.json"
    _write(path, json.dumps(cfg, indent=2))
    return path


def _has_links(folder: Path) -> bool:
    for _root, dirs, files in os.walk(folder):
        if any(os.path.islink(os.path.join(_root, n)) for n in dirs + files):
            return True
    return False


def _clone(src: Path, dst: Path) -> bool:
    """A copy-on-write clone where the disk can make one (APFS, Btrfs, XFS): no extra space, separate data."""
    if sys.platform == "darwin":
        cmd = ["cp", "-c", "-p", "--", str(src), str(dst)]
    elif sys.platform.startswith("linux"):
        cmd = ["cp", "--reflink=auto", "-p", "--", str(src), str(dst)]
    else:
        return False
    try:
        return subprocess.run(cmd, capture_output=True).returncode == 0
    except OSError:
        return False


def _make_dirs(top: Path, folder: Path) -> None:
    """mkdir -p folder under top, first removing any file of the mirror that stands where a folder now goes."""
    for part in reversed([folder, *folder.parents]):
        if part == top or top not in part.parents:
            continue
        if part.is_symlink() or (part.exists() and not part.is_dir()):
            part.unlink()
    folder.mkdir(parents=True, exist_ok=True)


def public_dir(video: Video) -> Path:
    """The folder the renderer serves as the video's files: _source itself, unless something in it is a link.
    Remotion's file server answers 404 for a file that is a link, so a take or picture linked into _source would be
    missing from every still and render. Then the renderer gets <work>/public instead: the same tree as copies of the
    real files (clones where the disk can make them, so no extra space). The mirror never holds links of any kind:
    Studio can write into the folder it serves, and through the mirror that never reaches a linked original. (With
    no link in _source, Studio serves _source itself.) A file whose copy already has the same size and time is left
    alone, so only new or changed files are copied. The mirror is brought up to date when a command starts: a file
    added to _source while Studio runs appears when Studio is started again."""
    src = video.source
    if not src.is_dir() or not _has_links(src):
        return src
    mirror = video.work / "public"
    mirror.mkdir(parents=True, exist_ok=True)
    wanted: set[Path] = set()
    seen: set[str] = set()
    for root, dirs, files in os.walk(src, followlinks=True):
        real_root = os.path.realpath(root)
        if real_root in seen:  # a link that loops back
            dirs[:] = []
            continue
        seen.add(real_root)
        rel_root = Path(root).relative_to(src)
        for name in files:
            real = Path(os.path.realpath(os.path.join(root, name)))
            if not real.is_file():
                continue  # a broken link: nothing to serve
            dest = mirror / rel_root / name
            wanted.add(dest)
            st = real.stat()
            if dest.is_file() and not dest.is_symlink():
                d = dest.stat()
                shared = (d.st_dev, d.st_ino) == (st.st_dev, st.st_ino)  # a hard link left by an earlier version
                if not shared and d.st_size == st.st_size and d.st_mtime_ns == st.st_mtime_ns:
                    continue
            _make_dirs(mirror, dest.parent)
            if dest.is_dir() and not dest.is_symlink():  # a folder there before, a file now
                shutil.rmtree(dest)
            elif dest.is_symlink() or dest.exists():
                dest.unlink()
            if not _clone(real, dest):
                dest.unlink(missing_ok=True)
                shutil.copy2(real, dest)
            os.utime(dest, ns=(st.st_atime_ns, st.st_mtime_ns))  # the exact time, so the next run can skip it
    for root, _dirs, files in os.walk(mirror, topdown=False):
        for name in files:
            if (f := Path(root) / name) not in wanted:
                f.unlink()
        if Path(root) != mirror and not any(Path(root).iterdir()):
            Path(root).rmdir()
    return mirror


def tool_env(rt: Path, video: Video, lang: str | None) -> dict[str, str]:
    """The environment for the engine's Node tools. EV_LANG picks the language (REMOTION_EV_LANG carries it into a
    bundle the Remotion CLI makes); the video's files are reached through the link with --preserve-symlinks, so
    their packages resolve from the engine."""
    code = language(video, lang)
    node_options = " ".join(filter(None, [os.environ.get("NODE_OPTIONS", ""), "--preserve-symlinks"]))
    d = entry_dir(rt, video)
    return {**os.environ, "EV_LANG": code, "REMOTION_EV_LANG": code, "EV_ENGINE": str(rt), "EV_ENTRY_DIR": str(d),
            "EV_VIDEO": str(d / "video"), "EV_SOURCE": str(public_dir(video)), "EV_WORK": str(video.work),
            "NODE_OPTIONS": node_options}


def run_node(cmd: list[str], cwd: Path, env: dict[str, str]) -> int:
    return subprocess.run(cmd, cwd=cwd, env=env).returncode
