"""Wikimedia Commons: search, and download images that are public domain or CC0 (nothing else), with a credit."""
import html
import json
import re
import time
import urllib.parse
from pathlib import Path

from . import credits, http
from .errors import EVError
from .video import Video

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "explainer-videos-plugin/0.1 (https://github.com/DanielLandi/plugins)"
ALLOWED = "public domain or CC0"


def _fetch(url: str) -> bytes:
    """GET with a pause before each request and a backoff on 429: Commons rate-limits bursts."""
    for wait in (1, 10, 30, 60):
        time.sleep(wait)
        try:
            return http.request("GET", url, headers={"User-Agent": USER_AGENT}, timeout=120)
        except http.HTTPFailure as e:
            if e.status != 429:
                raise
    raise EVError("Commons keeps answering 'too many requests': try again in a few minutes")


def _api(params: dict) -> dict:
    try:
        return json.loads(_fetch(API + "?" + urllib.parse.urlencode({**params, "format": "json"})).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise EVError("Commons sent an answer that is not JSON") from None


def _plain(markup: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", markup or "")).strip()


def search(q: str) -> list[dict]:
    """Files matching q, in Commons' order, each with its licence and whether `get` will take it."""
    d = _api({"action": "query", "generator": "search", "gsrsearch": q, "gsrnamespace": 6, "gsrlimit": 12,
              "prop": "imageinfo", "iiprop": "extmetadata", "iiextmetadatafilter": "LicenseShortName"})
    pages = sorted(((d.get("query") or {}).get("pages") or {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        meta = ((p.get("imageinfo") or [{}])[0].get("extmetadata") or {})
        licence = _plain((meta.get("LicenseShortName") or {}).get("value", ""))
        out.append({"title": p["title"], "licence": licence, "free": is_free(licence)})
    return out


def is_free(licence: str) -> bool:
    """Public domain or CC0, read from the start of the licence's short name ("Not public domain" is not)."""
    low = licence.lower().strip()
    return low in {"pd", "cc0"} or low.startswith(("public domain", "pd-", "pd ", "cc0"))


def get(video: Video, title: str) -> Path:
    if not title.lower().startswith("file:"):
        title = "File:" + title
    d = _api({"action": "query", "titles": title, "prop": "imageinfo", "iiprop": "url|extmetadata|size",
              "iiurlwidth": 2400})
    page = next(iter(((d.get("query") or {}).get("pages") or {}).values()), {})
    if not page.get("imageinfo"):
        raise EVError(f"no file '{title}' on Commons: find the exact title with `commons search <words>`")
    info = page["imageinfo"][0]
    meta = info.get("extmetadata") or {}
    licence = _plain((meta.get("LicenseShortName") or {}).get("value", ""))
    if not is_free(licence):
        raise EVError(f"{title}: licence '{licence or 'unknown'}' is not allowed (only {ALLOWED}); pick another file "
                      f"or make the picture with `art`")
    bare = page["title"].removeprefix("File:")
    url = info.get("thumburl") or info["url"]
    # The file is saved in the format it is downloaded in: a drawing's (SVG, TIFF, PDF) thumbnail is a PNG or JPEG.
    suffix = Path(urllib.parse.urlparse(url).path).suffix.lower() or Path(bare).suffix
    out = video.source / "images" / (re.sub(r"[^A-Za-z0-9._-]+", "_", Path(bare).stem) + suffix)
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        data = _fetch(url)
        tmp = out.with_name(out.name + ".part")
        tmp.write_bytes(data)
        tmp.replace(out)
    credits.add(video, {"file": f"images/{out.name}", "title": bare, "author": _plain((meta.get("Artist") or {}).get("value", "")),
                        "licence": licence, "source_url": info.get("descriptionurl", ""), "kind": "commons"})
    return out
