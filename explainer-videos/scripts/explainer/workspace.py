"""Where a user's explainers live. The plugin folder is replaced on every update, so nothing personal is kept there:
video projects go in the project folder, finals in results_dir, working files in work_dir (the OS cache by default),
the engine in the install folder, keys in the keys file."""
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

from .errors import EVError

CONFIG = "config.yaml"
DEFAULT_KEYS = Path.home() / ".explainer-videos" / "keys.env"


@dataclass(frozen=True)
class Workspace:
    root: Path
    explainers_dir: Path
    results_dir: Path
    work_dir: Path
    house_style: Path | None
    keys_file: Path | None


def default_home() -> Path:
    return Path.home() / "Documents" / "Explainer Videos"


def default_results() -> Path:
    return Path.home() / ("Movies" if sys.platform == "darwin" else "Videos") / "Explainers"


def cache_dir() -> Path:
    if value := os.environ.get("EV_CACHE_DIR"):
        return Path(value).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "explainer-videos"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "explainer-videos" / "Cache"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "explainer-videos"


def install_dir() -> Path:
    if value := os.environ.get("EV_INSTALL_DIR"):
        return Path(value).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "explainer-videos"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "explainer-videos"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "explainer-videos"


def settings_file() -> Path:
    if value := os.environ.get("EV_SETTINGS"):
        return Path(value).expanduser()
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Preferences"  # not Application Support: that is the install folder
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "explainer-videos" / "settings.json"


def remember_home(home: Path) -> None:
    f = settings_file()
    data = {}
    if f.is_file():
        try:
            data = json.loads(f.read_text(encoding="utf-8")) or {}
        except json.JSONDecodeError:
            data = {}
    data["workspace"] = str(Path(home).resolve())
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def saved_home() -> Path | None:
    f = settings_file()
    if not f.is_file():
        return None
    try:
        saved = (json.loads(f.read_text(encoding="utf-8")) or {}).get("workspace")
    except json.JSONDecodeError as e:
        raise EVError(f"{f}: not valid JSON ({e.msg}); fix or delete it") from e
    return Path(saved).expanduser() if saved else None


def workspace_home() -> Path:
    """EXPLAINER_VIDEOS_HOME, else the folder `init` saved."""
    if value := os.environ.get("EXPLAINER_VIDEOS_HOME"):
        return Path(value).expanduser()
    home = saved_home()
    if home is None:
        raise EVError("no explainers folder yet: run `init --path <folder>` first")
    return home


def _absolute(base: Path, value) -> Path:
    p = Path(str(value)).expanduser()
    return p if p.is_absolute() else base / p


def _optional(base: Path, value) -> Path | None:
    return _absolute(base, value) if value else None


def load_workspace() -> Workspace:
    root = workspace_home()
    cfg_file = root / CONFIG
    if not cfg_file.is_file():
        raise EVError(f"{root} has no {CONFIG}: run `init --path {root}` first")
    try:
        raw = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise EVError(f"{cfg_file}: not valid YAML ({e})") from e
    if not isinstance(raw, dict):
        raise EVError(f"{cfg_file}: expected a mapping of settings")
    return Workspace(
        root=root,
        explainers_dir=_absolute(root, raw.get("explainers_dir") or "explainers"),
        results_dir=_absolute(root, raw.get("results_dir") or default_results()),
        work_dir=_absolute(root, raw.get("work_dir") or cache_dir() / "work"),
        house_style=_optional(root, raw.get("house_style")),
        keys_file=_optional(root, raw.get("keys_file")) or DEFAULT_KEYS,
    )


def init_workspace(path: Path, results_dir: Path | None = None) -> Workspace:
    """Create the project folder and its config.yaml (an existing config is kept), and remember the folder."""
    root = Path(path).expanduser()
    cfg_file = root / CONFIG
    (root / "explainers").mkdir(parents=True, exist_ok=True)
    if not cfg_file.is_file():
        config = {
            "explainers_dir": "explainers",
            # Finals go here; working files go to the OS cache unless work_dir is set.
            "results_dir": str(Path(results_dir).expanduser().resolve()) if results_dir else str(default_results()),
            # "work_dir": a folder for renders and takes
            # "house_style": a style.md copied into every new video
            # "keys_file": where the API keys live (default ~/.explainer-videos/keys.env)
        }
        cfg_file.write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
    remember_home(root)
    return load_workspace_at(root)


def load_workspace_at(root: Path) -> Workspace:
    old = os.environ.get("EXPLAINER_VIDEOS_HOME")
    os.environ["EXPLAINER_VIDEOS_HOME"] = str(root)
    try:
        return load_workspace()
    finally:
        if old is None:
            del os.environ["EXPLAINER_VIDEOS_HOME"]
        else:
            os.environ["EXPLAINER_VIDEOS_HOME"] = old
