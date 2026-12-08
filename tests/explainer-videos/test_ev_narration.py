import base64
import json

import pytest
import yaml

from explainer import http, narration, transcribe as tr
from explainer.errors import EVError
from explainer.video import load_video, new_video

SCRIPT = ("# Sky\n\n## Scene 1. Blue\n> one two three\n\n**Show:** x.\n\n"
          "## Scene 2. Red\n> Lever sees red\n> and then more\n\n**Show:** y.\n\n"
          "## Pronunciation\n- Lever → lee-ver\n")


@pytest.fixture
def fake_el(monkeypatch, ev_mp3):
    """A fake ElevenLabs: records the calls, answers with a tone and a per-character alignment."""
    monkeypatch.setenv("ELEVENLABS_API_KEY", "xi-test-key-0123456789")
    calls = []
    state = {"fail": False, "seconds": 1.0}

    def transport(method, url, headers, body, timeout):
        calls.append((method, url, headers, json.loads(body) if body else None))
        if state["fail"]:
            raise OSError("network down")
        if "/v1/voices" in url:
            return 200, json.dumps({"voices": [{"voice_id": "v1", "name": "Ana", "labels": {"accent": "x"}}]}).encode()
        sent = json.loads(body)["text"]
        al = {"characters": list(sent), "character_start_times_seconds": [i * .05 for i in range(len(sent))],
              "character_end_times_seconds": [i * .05 + .05 for i in range(len(sent))]}
        state["audio"] = ev_mp3(state["seconds"])
        return 200, json.dumps({"audio_base64": base64.b64encode(state["audio"]).decode(),
                                "alignment": al}).encode()

    http.set_transport(transport)
    yield calls, state
    http.set_transport(None)


def make(ev_ws, cap=5.0, script=SCRIPT, style=None):
    v = new_video(ev_ws, "sky", "Sky")
    (v.dir / "script.md").write_text(script, encoding="utf-8")
    cfg = yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))
    cfg["cap"] = cap
    cfg["voice"] = {"id": "voice-1", "name": "Ana", "speed": 1.0}
    (v.dir / "video.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    if style:
        (v.dir / "style.md").write_text(style, encoding="utf-8")
    return load_video(ev_ws, "sky")


def rows(v):
    return [l for l in (v.dir / "spend.md").read_text(encoding="utf-8").splitlines()
            if l.startswith("| 2")]


def test_extract_writes_paragraphs(ev_ws):
    v = make(ev_ws)
    out = narration.extract(v, None)
    assert out == v.dir / "narration.json"
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data == [{"id": 1, "title": "Blue", "paragraphs": ["one two three"]},
                    {"id": 2, "title": "Red", "paragraphs": ["Lever sees red", "and then more"]}]


def test_record_writes_take_and_json(ev_ws, fake_el):
    calls, state = fake_el
    v = make(ev_ws)
    mp3 = narration.record(v, 1, None, voice=None, speed=None, respell=False, cap=None)
    assert mp3 == v.source / "narration" / "scene-01.take-1.mp3"
    assert mp3.read_bytes() == state["audio"] and len(state["audio"]) > 100  # the audio as the service sent it
    meta = json.loads(mp3.with_suffix(".json").read_text(encoding="utf-8"))
    assert meta["text"] == meta["sent"] == "one two three"
    assert "".join(meta["characters"]) == "one two three" and len(meta["starts"]) == len(meta["ends"]) == 13
    assert meta["settings"] == {"stability": .55, "similarity_boost": .8, "style": .15, "use_speaker_boost": True}
    method, url, headers, body = calls[0]
    assert method == "POST" and url.endswith("/v1/text-to-speech/voice-1/with-timestamps?output_format=mp3_44100_128")
    assert body["model_id"] == "eleven_multilingual_v2" and headers["xi-api-key"] == "xi-test-key-0123456789"
    assert [r.split("|")[-2].strip() for r in rows(v)] == ["done"]
    assert "13 characters" in rows(v)[0]


def test_record_never_overwrites(ev_ws, fake_el):
    v = make(ev_ws)
    first = narration.record(v, 1, None, cap=None)
    second = narration.record(v, 1, None, cap=None)
    assert first.name == "scene-01.take-1.mp3" and second.name == "scene-01.take-2.mp3"
    assert first.is_file() and second.is_file()


def test_record_applies_respelling_to_sent_only(ev_ws, fake_el):
    calls, _ = fake_el
    v = make(ev_ws)
    mp3 = narration.record(v, 2, None, respell=True, cap=None)
    meta = json.loads(mp3.with_suffix(".json").read_text(encoding="utf-8"))
    assert meta["text"] == "Lever sees red\n\nand then more"
    assert meta["sent"] == "lee-ver sees red\n\nand then more"
    assert calls[0][3]["text"] == meta["sent"]


def test_respelling_is_one_pass_longest_first_whole_words():
    # One respelling's output is never respelled again ("Lever" -> "lee-ver" must not become "lee-vurr").
    table = {"Lever": "lee-ver", "ver": "vurr", "Lever Ave": "lee-ver avenue", "C++": "see plus plus"}
    assert narration._respell("Lever and ver at Lever Ave, Leverage, C++.", table) == \
        "lee-ver and vurr at lee-ver avenue, Leverage, see plus plus."
    assert narration._respell("lever", table) == "lever"  # case as written
    assert narration._respell("anything", {}) == "anything"


def test_record_speed_and_settings_override(ev_ws, fake_el):
    calls, _ = fake_el
    v = make(ev_ws)
    narration.record(v, 1, None, speed=0.9, voice="other", cap=None)
    body = calls[0][3]
    assert body["voice_settings"]["speed"] == 0.9 and "/other/" in calls[0][1]


def test_record_refuses_when_cap_would_pass(ev_ws, fake_el):
    calls, _ = fake_el
    v = make(ev_ws, cap=0.01)  # one 13-character call costs $0.01
    narration.record(v, 1, None, cap=None)
    with pytest.raises(EVError, match="cap"):
        narration.record(v, 1, None, cap=None)
    with pytest.raises(EVError, match="cap"):
        narration.record(v, 1, None, cap=None)
    assert len(calls) == 1
    assert [r.split("|")[-2].strip() for r in rows(v)] == ["done"]


def test_cli_cap_lowers_the_cap(ev_ws, fake_el):
    calls, _ = fake_el
    v = make(ev_ws, cap=5.0)
    with pytest.raises(EVError, match="cap"):
        narration.record(v, 1, None, cap=0)
    assert calls == []


def test_failed_call_marked_failed(ev_ws, fake_el):
    calls, state = fake_el
    state["fail"] = True
    v = make(ev_ws)
    with pytest.raises(EVError):
        narration.record(v, 1, None, cap=None)
    assert [r.split("|")[-2].strip() for r in rows(v)] == ["failed"]
    assert not list((v.source / "narration").glob("scene-*"))


def test_missing_voice_is_refused_before_any_call(ev_ws, fake_el):
    calls, _ = fake_el
    v = make(ev_ws)
    (v.dir / "video.yaml").write_text(yaml.safe_dump({**v.cfg, "voice": {"id": ""}}), encoding="utf-8")
    with pytest.raises(EVError, match="voice"):
        narration.record(load_video(ev_ws, "sky"), 1, None, cap=None)
    assert calls == []


def test_voices_lists_library(ev_ws, fake_el):
    assert narration.voices() == [("v1", "Ana", {"accent": "x"})]


def test_sample_writes_one_per_voice(ev_ws, fake_el):
    v = make(ev_ws)
    got = narration.sample(v, ["a1", "b2"], "A short line.", None)
    paths = [p for _, _, p in got]
    assert [p.parent for p in paths] == [v.source / "narration" / "samples"] * 2
    assert all(p.is_file() for p in paths) and paths[0] != paths[1]
    assert len(rows(v)) == 2


def test_sample_names_each_voice(ev_ws, fake_el, capsys):
    # The library's long names ("Ana - Calm, Clear") are cut to the voice's own name; an id the account does not
    # list keeps the id alone. The name is in the file, the ledger row and the printed line.
    calls, _ = fake_el
    v = make(ev_ws)
    got = narration.sample(v, ["v1", "zz9"], "A short line.", None)
    assert [(i, n, p.name) for i, n, p in got] == [("v1", "Ana", "Ana-v1.mp3"), ("zz9", "", "zz9.mp3")]
    assert "Voice sample (Ana)" in rows(v)[0] and "Voice sample (zz9)" in rows(v)[1]
    assert narration.short_name("Sarah - Mature, Reassuring, Confident") == "Sarah"
    assert narration.short_name("João Pedro - Shy") == "João Pedro" and narration.short_name("Lax") == "Lax"
    from explainer import cli
    assert cli.main(["narration", "sample", "sky", "--voice-ids", "v1", "--line", "Hi."]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == [f"Ana (v1): {v.source / 'narration' / 'samples' / 'Ana-v1.2.mp3'}"]


def test_sample_works_when_the_key_cannot_list_voices(ev_ws, fake_el, monkeypatch):
    v = make(ev_ws)

    def refuse():
        raise EVError("ElevenLabs refused: missing voices_read")
    monkeypatch.setattr(narration, "voices", refuse)
    got = narration.sample(v, ["v1"], "A short line.", None)
    assert [(i, n, p.name) for i, n, p in got] == [("v1", "", "v1.mp3")]


def test_check_pace_out_of_range(ev_ws, fake_el):
    v = make(ev_ws, style="# Style\npace: 140-175\n")
    narration.record(v, 1, None, cap=None)  # 3 words in about 1 s: far too fast
    problems = narration.check(v, None)
    assert any("scene 1" in p and "pace" in p for p in problems)
    assert any("scene 2" in p and "no take" in p for p in problems)


def test_check_ok_and_script_changed(ev_ws, fake_el):
    _, state = fake_el
    state["seconds"] = 1.2
    v = make(ev_ws, style="# Style\npace: 100-200\n")
    narration.record(v, 1, None, cap=None)
    assert [p for p in narration.check(v, None) if "scene 1" in p] == []
    (v.dir / "script.md").write_text(SCRIPT.replace("one two three", "one two four"), encoding="utf-8")
    assert any("scene 1" in p and "script changed" in p for p in narration.check(v, None))


def test_use_pins_take(ev_ws, fake_el):
    v = make(ev_ws)
    narration.record(v, 1, None, cap=None)
    narration.record(v, 1, None, cap=None)
    narration.use(v, 1, None)  # newest
    cfg = yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))
    assert cfg["takes"] == {"en": {1: 2}} and cfg["cap"] == 5.0
    narration.use(v, 1, None, take=1)
    assert yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))["takes"] == {"en": {1: 1}}
    with pytest.raises(EVError, match="take 7"):
        narration.use(v, 1, None, take=7)


def test_pinned_take_is_the_one_checked(ev_ws, fake_el):
    v = make(ev_ws, style="# Style\npace: 1-9999\n")
    narration.record(v, 1, None, cap=None)
    narration.record(v, 1, None, cap=None)
    narration.use(v, 1, None, take=1)
    assert narration.chosen_take(load_video(ev_ws, "sky"), 1, None).name == "scene-01.take-1.mp3"


def test_other_language_uses_subfolder(ev_ws, fake_el):
    v = make(ev_ws)
    (v.dir / "video.yaml").write_text(yaml.safe_dump({**v.cfg, "languages": ["en", "pt-BR"]}), encoding="utf-8")
    v = load_video(ev_ws, "sky")
    (v.dir / "script.pt-BR.md").write_text(SCRIPT, encoding="utf-8")
    assert narration.extract(v, "pt-BR").name == "narration.pt-BR.json"
    mp3 = narration.record(v, 1, "pt-BR", cap=None)
    assert mp3.parent == v.source / "narration" / "pt-BR"


# transcripts -----------------------------------------------------------------

def test_transcribe_reports_word_differences(ev_ws, fake_el):
    v = make(ev_ws)
    narration.record(v, 1, None, cap=None)
    seen = []

    def runner(audio, model, lang):
        seen.append((audio.name, model, lang))
        return "One, two free."
    lines = tr.transcribe(v, None, runner=runner)
    assert seen == [("scene-01.take-1.mp3", "mlx-community/whisper-small.en-mlx", "en")]
    assert any("scene 1" in l and "three -> free" in l for l in lines)


def test_transcribe_film_other_language_model(ev_ws, tmp_path):
    v = make(ev_ws)
    (v.dir / "video.yaml").write_text(yaml.safe_dump({**v.cfg, "languages": ["en", "pt-BR"]}), encoding="utf-8")
    v = load_video(ev_ws, "sky")
    (v.dir / "script.pt-BR.md").write_text("## Scene 1. A\n> Ação é boa\n", encoding="utf-8")
    film = tmp_path / "f.mp4"
    film.write_bytes(b"x")
    seen = []

    def runner(audio, model, lang):
        seen.append((model, lang))
        return "acao e boa demais"
    lines = tr.transcribe_film(v, film, "pt-BR", runner=runner)
    assert seen == [("mlx-community/whisper-small-mlx", "pt")]
    assert "script 3 words, heard 4 words, 1 difference(s)" in lines[0]


def test_transcribe_skips_cleanly_without_mlx(ev_ws, monkeypatch, tmp_path):
    v = make(ev_ws)
    monkeypatch.setattr(tr.platform, "machine", lambda: "x86_64")
    film = tmp_path / "f.mp4"
    film.write_bytes(b"x")
    with pytest.raises(EVError, match="mlx-whisper"):
        tr.transcribe_film(v, film, None)


def test_whisper_failure_names_optional_dependency(ev_ws, monkeypatch, tmp_path):
    import subprocess
    monkeypatch.setattr(tr.platform, "machine", lambda: "arm64")
    monkeypatch.setattr(tr.sys, "platform", "darwin")
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 1, "", "No solution found")
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"x")
    with pytest.raises(EVError, match="mlx-whisper"):
        tr.whisper_text(audio, "m", "en", run=run)
    assert calls[0][:2] == ["uv", "run"] and calls[0][2].endswith("whisper_run.py")


def test_cli_extract_and_check(ev_ws, run_ev):
    v = make(ev_ws)
    env = {**__import__("os").environ, "EXPLAINER_VIDEOS_HOME": str(ev_ws.root)}
    r = run_ev("narration", "extract", "sky", env=env)
    assert r.returncode == 0 and (v.dir / "narration.json").is_file(), r.stderr
    r = run_ev("narration", "record", "sky", env=env)
    assert r.returncode == 2 and "scene number" in r.stderr
    r = run_ev("narration", "check", "sky", env=env)
    assert r.returncode == 1 and "scene 1: no take yet" in r.stdout


def test_two_parallel_takes_of_a_scene_get_different_numbers(ev_ws, fake_el):
    import threading
    v = make(ev_ws)
    both_in_flight = threading.Barrier(2, timeout=10)
    real = http._transport

    def transport(*a):
        both_in_flight.wait()  # both calls are paid before either writes its take
        return real(*a)
    http.set_transport(transport)
    got, errors = [], []

    def run():
        try:
            got.append(narration.record(v, 1, None, cap=None))
        except Exception as e:  # noqa: BLE001 - the test inspects it
            errors.append(e)
    threads = [threading.Thread(target=run) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert errors == []
    assert sorted(p.name for p in got) == ["scene-01.take-1.mp3", "scene-01.take-2.mp3"]
    assert [p.name for p in narration.takes_of(v, 1, None)] == ["scene-01.take-1.mp3", "scene-01.take-2.mp3"]
    assert not list(v.takes_dir(None).glob("*.part"))


def test_whisper_has_a_time_limit(monkeypatch, tmp_path):
    import subprocess
    monkeypatch.setattr(tr.platform, "machine", lambda: "arm64")
    monkeypatch.setattr(tr.sys, "platform", "darwin")
    seen = {}

    def run(cmd, **kw):
        seen.update(kw)
        raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))
    with pytest.raises(EVError, match="whisper did not finish within"):
        tr.whisper_text(tmp_path / "a.mp3", "m", "en", run=run)
    assert seen["timeout"] > 0


def test_sample_needs_voice_ids(ev_ws, fake_el):
    calls, _ = fake_el
    v = make(ev_ws)
    with pytest.raises(EVError, match="--voice-ids"):
        narration.sample(v, [], "A short line.", None)
    assert calls == [] and not (v.dir / "spend.md").read_text(encoding="utf-8").count("| 2")


@pytest.mark.parametrize("voice", ["voice-1", ["voice-1"], 7])
def test_a_voice_that_is_not_a_mapping_is_refused_clearly(ev_ws, fake_el, voice):
    v = make(ev_ws)
    v.cfg["voice"] = voice
    with pytest.raises(EVError, match=r"video\.yaml.*voice.*id:"):
        narration.record(v, 1, None, cap=None)


def test_check_names_a_pinned_take_that_is_gone(ev_ws, fake_el):
    v = make(ev_ws)
    narration.record(v, 1, None, cap=None)
    narration.record(v, 2, None, cap=None)
    v.cfg["takes"] = {"en": {1: 4}}
    problems = narration.check(v, None)
    assert any("scene 1" in p and "take 4" in p and "pinned" in p for p in problems)
    assert not any("no take yet" in p for p in problems)


@pytest.mark.parametrize("name", ["../../evil", "a/b\\c", "Ana: <x>|?*", "..", "  "])
def test_a_hostile_voice_name_stays_in_the_samples_folder(ev_ws, fake_el, monkeypatch, name):
    v = make(ev_ws)
    monkeypatch.setattr(narration, "voices", lambda: [("v1", name, {})])
    (_vid, _name, path), = narration.sample(v, ["v1"], "A short line.", None)
    assert path.parent == v.source / "narration" / "samples" and path.is_file()
    assert set(path.stem) <= set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.")
