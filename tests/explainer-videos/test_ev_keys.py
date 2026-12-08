import os
import subprocess as sp

import pytest

from explainer import cli, http, keys
from explainer.errors import EVError

EL = "sk_0123456789abcdef0123456789abcdef"
GM = "AIzaSyD-abcdefghijklmnopqrstuvwxyz12345"


@pytest.fixture(autouse=True)
def reset_transport():
    yield
    http.set_transport(None)


def _ws_with_keys(tmp_path, monkeypatch, text):
    home = tmp_path / "home"
    home.mkdir()
    kf = tmp_path / "somewhere" / "my keys.env"
    kf.parent.mkdir()
    kf.write_text(text, encoding="utf-8")
    (home / "config.yaml").write_text(f"keys_file: {kf}\n", encoding="utf-8")
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(home))
    return kf


def test_env_wins_over_file(monkeypatch):
    keys.ensure_file().write_text("ELEVENLABS_API_KEY=fromfile12345\n", encoding="utf-8")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "fromenv123456")
    assert keys.get("ELEVENLABS_API_KEY") == "fromenv123456"


def test_default_file_used_when_no_workspace():
    keys.ensure_file().write_text("ELEVENLABS_API_KEY=fromfile12345\n", encoding="utf-8")
    assert keys.get("ELEVENLABS_API_KEY") == "fromfile12345"
    assert keys.get("GEMINI_API_KEY", required=False) == ""


def test_keys_file_from_config(tmp_path, monkeypatch):
    kf = _ws_with_keys(tmp_path, monkeypatch, "ELEVENLABS_API_KEY=fromconfig1234\n")
    keys.default_file().parent.mkdir(parents=True)
    keys.default_file().write_text("ELEVENLABS_API_KEY=fromdefault123\nGEMINI_API_KEY=onlyindefault1\n", encoding="utf-8")
    assert keys.get("ELEVENLABS_API_KEY") == "fromconfig1234"
    assert keys.get("GEMINI_API_KEY") == "onlyindefault1"  # falls through to the default file
    assert keys.keys_file() == kf


def test_missing_key_names_the_fix():
    with pytest.raises(EVError) as e:
        keys.get("ELEVENLABS_API_KEY")
    assert "keys paste" in str(e.value) and "keys check" in str(e.value)


def test_mask_and_redact(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", EL)
    assert keys.mask(EL) == "set, ends in …cdef"
    out = keys.redact(f"bad {EL} and {GM}")
    assert EL not in out and GM not in out and "…cdef" in out and "…2345" in out


def test_check_reports_without_leaking(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", EL)

    def fake(url, headers):
        assert headers["xi-api-key"] == EL
        return b'{"character_limit": 30000, "character_count": 1234, "tier": "starter"}'
    rows = keys.check(request=fake)
    assert EL not in repr(rows)
    assert rows[0][1] is True and "28,766 characters left" in rows[0][2]
    assert rows[1][0] == "Gemini" and rows[1][1] is False


def test_check_rejected_key_without_leaking(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", EL)
    monkeypatch.setenv("GEMINI_API_KEY", GM)

    def fake(url, headers):
        raise http.HTTPFailure(f"HTTP 401 {EL}", 401)
    rows = keys.check(request=fake)
    assert [r[1] for r in rows] == [False, False]
    assert EL not in repr(rows) and GM not in repr(rows) and "rejected" in rows[0][2]


def test_ensure_file_creates_template_once():
    f = keys.ensure_file()
    assert "ELEVENLABS_API_KEY=" in f.read_text(encoding="utf-8")
    f.write_text("ELEVENLABS_API_KEY=kept\n", encoding="utf-8")
    keys.ensure_file()
    assert f.read_text(encoding="utf-8") == "ELEVENLABS_API_KEY=kept\n"
    if os.name == "posix":
        assert oct(f.stat().st_mode & 0o777) == "0o600"


class _Run:
    def __init__(self, clip):
        self.clip, self.calls = clip, []

    def __call__(self, cmd, **kw):
        self.calls.append((cmd, kw))
        return sp.CompletedProcess(cmd, 0, self.clip if len(self.calls) == 1 else "", "")


@pytest.mark.parametrize("clip", [EL, EL + "\r\n", f'"{EL}"', f"  {EL}  "])
def test_paste_stores_clean_value_and_clears_clipboard(clip, capsys):
    run = _Run(clip)
    assert keys.paste("elevenlabs", run=run, platform="darwin") == ("ELEVENLABS_API_KEY", True)
    assert keys.get("ELEVENLABS_API_KEY") == EL
    assert run.calls[1][0] == ["pbcopy"] and run.calls[1][1]["input"] == ""
    out = capsys.readouterr()
    assert EL not in out.out + out.err


def test_paste_refuses_non_key_without_echo():
    secret = "my bank password 1234"
    with pytest.raises(EVError) as e:
        keys.paste("gemini", run=_Run(secret), platform="darwin")
    assert secret not in str(e.value) and "Gemini key" in str(e.value)
    assert not keys.keys_file().exists() or "1234" not in keys.keys_file().read_text(encoding="utf-8")


def test_paste_wrong_service_shape_refused():
    with pytest.raises(EVError):
        keys.paste("elevenlabs", run=_Run(GM), platform="darwin")


def test_store_replaces_existing_and_export_lines():
    keys.ensure_file().write_text('export ELEVENLABS_API_KEY="old_value_123"\nGEMINI_API_KEY=\n', encoding="utf-8")
    keys.store("ELEVENLABS_API_KEY", EL)
    text = keys.keys_file().read_text(encoding="utf-8")
    assert text.count("ELEVENLABS_API_KEY") == 1 and "old_value" not in text
    assert keys.parse(text)["ELEVENLABS_API_KEY"] == EL


def test_http_error_never_prints_key(monkeypatch, capsys):
    monkeypatch.setenv("ELEVENLABS_API_KEY", EL)
    http.set_transport(lambda method, url, headers, body, timeout: (401, f'{{"detail": "bad key {EL}"}}'.encode()))
    cli.main(["keys", "check"])
    cap = capsys.readouterr()
    assert EL not in cap.out + cap.err
    assert "…cdef" in cap.out + cap.err


def test_http_request_raises_redacted_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", GM)
    http.set_transport(lambda method, url, headers, body, timeout: (500, f"oops {GM}".encode()))
    with pytest.raises(EVError) as e:
        http.request("POST", "https://example.test/x", json={"a": 1})
    assert GM not in str(e.value) and "…2345" in str(e.value) and "500" in str(e.value)


def test_http_request_returns_bytes_and_sends_json():
    seen = {}

    def fake(method, url, headers, body, timeout):
        seen.update(method=method, headers=headers, body=body)
        return 200, b"ok"
    http.set_transport(fake)
    assert http.request("POST", "https://example.test/x", json={"a": 1}) == b"ok"
    assert seen["body"] == b'{"a": 1}' and seen["headers"]["Content-Type"] == "application/json"


def test_http_error_redacts_key_straddling_the_truncation_point(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", GM)
    body = "x" * 290 + GM + "y" * 50
    http.set_transport(lambda method, url, headers, body_, timeout: (500, body.encode()))
    with pytest.raises(EVError) as e:
        http.request("GET", "https://example.test/x")
    assert GM[:12] not in str(e.value) and GM[-12:] not in str(e.value) and "…2345" in str(e.value)


def test_a_server_error_echoing_the_key_is_redacted_in_check(monkeypatch, capsys):
    # A 500 is not "rejected": the message is the redacted error itself, not mask() (which shows the end anyway).
    monkeypatch.setenv("ELEVENLABS_API_KEY", EL)
    http.set_transport(lambda method, url, headers, body, timeout: (500, f'{{"detail": "boom {EL}"}}'.encode()))
    cli.main(["keys", "check"])
    out = capsys.readouterr().out
    line = next(l for l in out.splitlines() if l.startswith("FAIL ElevenLabs"))
    assert EL not in line and EL[:12] not in line and "boom …cdef" in line


def test_paste_prints_the_saved_key_not_the_environments(monkeypatch, capsys):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "sk_environmentkeyxxxxxxxxxxxxxxxxxxenvv")
    monkeypatch.setattr(keys, "paste", lambda service: (keys.store("ELEVENLABS_API_KEY", EL), ("ELEVENLABS_API_KEY", True))[1])
    assert cli.main(["keys", "paste", "elevenlabs"]) == 0
    out = capsys.readouterr().out
    assert "…cdef" in out and "envv" not in out.split("\n")[0]
    assert "ELEVENLABS_API_KEY in the environment" in out  # it still wins over the file: say so


def test_redact_still_hides_key_shapes_when_the_keys_file_cannot_be_read(monkeypatch):
    def unreadable(var, required=True):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(keys, "get", unreadable)
    assert keys.redact(f"failed: {GM}") == "failed: …2345"
