from pathlib import Path

import pytest

pytest_plugins = ["mv_fixtures", "ev_fixtures"]

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def no_real_keys(monkeypatch):
    """No test sees the API keys of the person running it."""
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


@pytest.fixture(scope="session")
def browser_ok():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch().close()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Chromium not installed for this environment ({e}); run `uv run python -m playwright install chromium`")
    return True
