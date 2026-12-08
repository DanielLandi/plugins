"""API keys: environment first, then the workspace keys file, then ~/.explainer-videos/keys.env.
Values are never printed: only `…` plus the last four characters."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import workspace
from .errors import EVError

VARS = {
    "ELEVENLABS_API_KEY": "ElevenLabs (narration)",
    "GEMINI_API_KEY": "Gemini (images and music)",
}
SERVICES = {"elevenlabs": "ELEVENLABS_API_KEY", "gemini": "GEMINI_API_KEY"}
NAMES = {"ELEVENLABS_API_KEY": "ElevenLabs", "GEMINI_API_KEY": "Gemini"}
_KEY = {"ELEVENLABS_API_KEY": r"sk_[A-Za-z0-9]{16,}", "GEMINI_API_KEY": r"AIza[0-9A-Za-z_\-]{30,}"}
_SHAPES = re.compile(r"(AIza[0-9A-Za-z_\-]{10,}|sk-ant-[A-Za-z0-9_-]{20,}|sk_[A-Za-z0-9]{16,}|xi-[A-Za-z0-9]{8,})")
_PLACEHOLDER = re.compile(r"^(|x+|changeme|your[-_ ].*|<.*>|\.\.\.)$", re.I)
TEMPLATE = """# explainer-videos API keys
# Paste each key right after the = sign (no spaces, no quotes), then save. Keep this file private.

# ElevenLabs (narration): https://elevenlabs.io/app/developers/api-keys
ELEVENLABS_API_KEY=

# Gemini (images and music): https://aistudio.google.com/api-keys
GEMINI_API_KEY=
"""
ELEVEN_ROOT = "https://api.elevenlabs.io/v1"
GEMINI_ROOT = "https://generativelanguage.googleapis.com/v1beta"


def default_file() -> Path:
    """~/.explainer-videos/keys.env (EV_KEYS_FILE overrides it, for tests)."""
    if value := os.environ.get("EV_KEYS_FILE"):
        return Path(value).expanduser()
    return workspace.DEFAULT_KEYS


def _workspace_file() -> Path | None:
    """The keys file the workspace names, or None when there is no workspace or it names none."""
    try:
        f = workspace.load_workspace().keys_file
    except EVError:
        return None
    return None if f is None or f == workspace.DEFAULT_KEYS else f


def keys_file() -> Path:
    """The file `store` writes to."""
    return _workspace_file() or default_file()


def parse(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        line = line.strip().lstrip("﻿")
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _from_file(f: Path | None, var: str) -> str:
    if f is None or not f.is_file():
        return ""
    return parse(f.read_text(encoding="utf-8")).get(var, "").strip()


def saved(var: str) -> str:
    """The value the keys file holds for var (what `store` wrote), whatever the environment says."""
    return _from_file(keys_file(), var)


def get(var: str, required: bool = True) -> str:
    candidates = (os.environ.get(var, "").strip(), _from_file(_workspace_file(), var), _from_file(default_file(), var))
    for v in candidates:
        if v and not _PLACEHOLDER.match(v):
            return v
    if required:
        raise EVError(f"{VARS.get(var, var)}: no key yet. Copy the key, then run `keys paste "
                      f"{next((s for s, n in SERVICES.items() if n == var), 'elevenlabs')}`, then `keys check`.")
    return ""


def mask(v: str) -> str:
    return f"set, ends in …{v[-4:]}" if len(v) >= 8 else "set"


def redact(text) -> str:
    """Replace every known key value, and anything shaped like one, with `…` plus its last four characters."""
    text = str(text)
    for var in VARS:
        try:
            v = get(var, required=False)
        except (OSError, ValueError, EVError):  # an unreadable keys file must not hide the error being reported
            continue
        if len(v) >= 8:
            text = text.replace(v, f"…{v[-4:]}")
    return _SHAPES.sub(lambda m: f"…{m.group(0)[-4:]}", text)


def ensure_file() -> Path:
    f = keys_file()
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(TEMPLATE, encoding="utf-8")
    if os.name == "posix":
        os.chmod(f, 0o600)
    return f


def store(var: str, value: str) -> Path:
    """Write var=value into the keys file, replacing any existing line for var. The value is never printed."""
    f = ensure_file()
    out, done = [], False
    for line in f.read_text(encoding="utf-8").splitlines():
        body = line.strip().lstrip("﻿")
        if body.startswith("export "):
            body = body[7:].lstrip()
        if not body.startswith("#") and "=" in body and body.partition("=")[0].strip() == var:
            if not done:
                out.append(f"{var}={value}")
                done = True
            continue
        out.append(line)
    if not done:
        out.append(f"{var}={value}")
    f.write_text("\n".join(out) + "\n", encoding="utf-8")
    if os.name == "posix":
        os.chmod(f, 0o600)
    return f


def clipboard_commands(platform: str = sys.platform) -> tuple[list[str], list[str]]:
    """(read, clear) commands; clear is run with empty input."""
    if platform == "darwin":
        return ["pbpaste"], ["pbcopy"]
    if platform.startswith("win"):
        return ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], ["clip"]
    if shutil.which("wl-paste"):
        return ["wl-paste", "--no-newline"], ["wl-copy"]
    return ["xclip", "-o", "-selection", "clipboard"], ["xclip", "-i", "-selection", "clipboard"]


def paste(service: str, run=subprocess.run, platform: str = sys.platform) -> tuple[str, bool]:
    """Save the key on the clipboard for `service`, then clear the clipboard. Returns (variable name, cleared)."""
    if service not in SERVICES:
        raise EVError(f"unknown service '{service}': use one of {', '.join(SERVICES)}")
    var = SERVICES[service]
    label = f"{'an' if service == 'elevenlabs' else 'a'} {NAMES[var]} key"
    read, clear = clipboard_commands(platform)
    try:
        r = run(read, capture_output=True, encoding="utf-8", errors="replace", timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        raise EVError("couldn't read the clipboard here: open the keys file and paste the key into it by hand") from None
    value = (r.stdout or "").strip().strip('"').strip("'").strip()
    if r.returncode or not re.fullmatch(_KEY[var], value):
        raise EVError(f"the clipboard doesn't hold {label}: copy the key from the website, then try again")
    store(var, value)
    try:
        cleared = run(clear, input="", capture_output=True, encoding="utf-8", errors="replace",
                      timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        cleared = False
    return var, cleared


def check(request=None) -> list[tuple[str, bool, str]]:
    """[(service, ok, message)]. Messages never contain key values. `request(url, headers)` returns bytes."""
    import json

    from . import http
    request = request or (lambda url, headers: http.request("GET", url, headers=headers, timeout=30))
    rows = []
    el = get("ELEVENLABS_API_KEY", required=False)
    if not el:
        rows.append(("ElevenLabs", False, "no key yet: run `keys paste elevenlabs`"))
    else:
        try:
            sub = json.loads(request(f"{ELEVEN_ROOT}/user/subscription", {"xi-api-key": el}))
            left = int(sub.get("character_limit", 0)) - int(sub.get("character_count", 0))
            rows.append(("ElevenLabs", True, f"{mask(el)}; {left:,} characters left this month ({sub.get('tier', '?')} plan)"))
        except EVError as e:
            status = getattr(e, "status", 0)
            if "permission" in str(e).lower():  # authenticated, but it can't read the account
                rows.append(("ElevenLabs", True, f"{mask(el)}; key works, but can't show your remaining credits"))
            elif status in (401, 403):
                rows.append(("ElevenLabs", False, f"{mask(el)}; the key was rejected: create a new one and paste it again"))
            else:
                rows.append(("ElevenLabs", False, f"{mask(el)}; {redact(e)}"))
    gm = get("GEMINI_API_KEY", required=False)
    if not gm:
        rows.append(("Gemini", False, "no key yet: run `keys paste gemini`"))
    else:
        try:
            request(f"{GEMINI_ROOT}/models?pageSize=1", {"x-goog-api-key": gm})
            rows.append(("Gemini", True, f"{mask(gm)}; key works"))
        except EVError as e:
            status = getattr(e, "status", 0)
            if status in (400, 401, 403):
                rows.append(("Gemini", False, f"{mask(gm)}; the key was rejected: create a new one and paste it again"))
            else:
                rows.append(("Gemini", False, f"{mask(gm)}; {redact(e)}"))
    return rows
