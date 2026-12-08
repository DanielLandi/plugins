"""The one place the plugin talks to the network. Every failure is redacted before it can reach a screen."""
import json as jsonlib
import urllib.error
import urllib.request
from collections.abc import Callable

from .errors import EVError

# transport(method, url, headers, body, timeout) -> (status, response bytes)
Transport = Callable[[str, str, dict, bytes | None, float], tuple[int, bytes]]


class HTTPFailure(EVError):
    """A request that failed; `status` is the HTTP status, or 0 when nothing answered."""

    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


def _urllib_transport(method, url, headers, body, timeout):
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


_transport: Transport = _urllib_transport


def set_transport(fn: Transport | None) -> None:
    """Replace the network call (tests); None restores the real one."""
    global _transport
    _transport = fn or _urllib_transport


def request(method: str, url: str, *, headers: dict | None = None, json=None, timeout: float = 120) -> bytes:
    from .keys import redact
    hdrs = dict(headers or {})
    body = None
    if json is not None:
        body = jsonlib.dumps(json).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    host = url.split("?")[0]
    try:
        status, data = _transport(method, url, hdrs, body, timeout)
    except (OSError, urllib.error.URLError) as e:
        raise HTTPFailure(redact(f"{method} {host}: {e}")) from None
    if status >= 400:
        text = redact(data.decode("utf-8", errors="replace").strip())[:300]  # redact the whole body, then cut
        raise HTTPFailure(redact(f"{method} {host} failed with HTTP {status}: {text}"), status)
    return data
