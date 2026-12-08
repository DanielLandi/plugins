"""One call to Google's Gemini API (images and music share it) and the media in its answer."""
import base64
import binascii
import json

from . import http, prices
from .errors import EVError


def _media(node, kind: str):
    """The first block of this kind (image or audio) found anywhere in the answer, decoded; None when there is none."""
    if isinstance(node, dict):
        if node.get("type") == kind and isinstance(node.get("data"), str):
            try:
                return base64.b64decode(node["data"])
            except binascii.Error:
                return None
        for v in node.values():
            if hit := _media(v, kind):
                return hit
    elif isinstance(node, list):
        for v in node:
            if hit := _media(v, kind):
                return hit
    return None


def interact(key: str, model: str, prompt: str, response_format: dict, kind: str) -> bytes:
    """Send the prompt and return the decoded image or audio. The caller resolved the key before opening its ledger row."""
    raw = http.request("POST", prices.GEMINI_ENDPOINT,
                       headers={"x-goog-api-key": key, "Api-Revision": prices.GEMINI_REVISION},
                       json={"model": model, "input": prompt, "response_format": response_format}, timeout=300)
    try:
        data = _media(json.loads(raw.decode("utf-8")), kind)
    except (ValueError, UnicodeDecodeError):
        data = None
    if not data:
        raise EVError(f"Gemini answered without {'an image' if kind == 'image' else 'audio'} (the call is counted as charged)")
    return data
