import json

import pytest
import yaml

from explainer import narration, timeline
from explainer.errors import EVError
from explainer.video import load_video, new_video

LETTER = 0.1   # seconds per character of a word and per space
BREAK = 0.6    # seconds per character of the "\n\n" between paragraphs (1.2 s of silence)


def video(ev_ws, script, languages=("en",)):
    v = new_video(ev_ws, "sky", "Sky")
    (v.dir / "script.md").write_text(script, encoding="utf-8")
    cfg = yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))
    cfg["languages"] = list(languages)
    (v.dir / "video.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return load_video(ev_ws, "sky")


def script_of(*scenes, head="# Sky\n\n"):
    out = head
    for n, (title, paras) in enumerate(scenes, 1):
        out += f"## Scene {n}. {title}\n" + "".join(f"> {p}\n" for p in paras) + "\n**Show:** x.\n\n"
    return out


def put_take(v, n, paras, lang=None, take=1, sent=None, text=None):
    """A take whose characters are timed 0.1 s each, with a 1.2 s silence between paragraphs."""
    text = text or "\n\n".join(paras)
    sent = sent or text
    starts, ends, t = [], [], 0.0
    for i, ch in enumerate(sent):
        d = BREAK if ch == "\n" else LETTER
        starts.append(round(t, 4))
        t += d
        ends.append(round(t, 4))
    d = v.takes_dir(lang)
    d.mkdir(parents=True, exist_ok=True)
    mp3 = d / f"scene-{n:02d}.take-{take}.mp3"
    mp3.write_bytes(b"x")
    meta = {"scene": n, "take": take, "voice": "v", "model": "m", "settings": {}, "text": text, "sent": sent,
            "characters": list(sent), "starts": starts, "ends": ends}
    mp3.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
    return mp3


def dur(_mp3):
    return 5.0


def approx(x):
    return pytest.approx(x, abs=1)


def test_timeline_cuts_at_silence_middle(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb", "cc dd"])))
    put_take(v, 1, ["aa bb", "cc dd"])
    tl = timeline.build(v, None, duration=dur)
    sc = tl["scenes"][0]
    p1, p2 = sc["paras"]
    # Paragraph 1 ends at 0.5 s and paragraph 2 starts at 1.7 s: the cut is at 1.1 s.
    assert (p1["srcStart"], p1["srcEnd"]) == (0.0, 1.1)
    assert (p2["srcStart"], p2["srcEnd"]) == (1.1, 5.0)
    assert p1["audioFrames"] == 33 and p1["text"] == "aa bb" and p2["text"] == "cc dd"
    assert p1["start"] == approx(12) and p1["end"] == approx(27)   # lead 0.4 s, paragraph is 0.5 s long
    assert p2["audioFrom"] == approx(round((0.4 + 1.1 + 0.25) * 30))
    assert tl["fps"] == 30 and sc["id"] == 1 and sc["title"] == "Blue" and sc["start"] == 0
    assert sc["audio"] == "narration/scene-01.take-1.mp3" and sc["take"] == 1
    assert sc["dur"] == tl["total"]
    assert json.loads(v.timeline_path(None).read_text(encoding="utf-8")) == tl


def test_timeline_applies_holds_and_lang_holds(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb", "cc dd"])), languages=("en", "pt-BR"))
    put_take(v, 1, ["aa bb", "cc dd"])
    base = timeline.build(v, None, duration=dur)["scenes"][0]
    (v.dir / "holds").mkdir(exist_ok=True)
    (v.dir / "holds" / "s01.json").write_text('{"lead": 1.0, "after": {"1": 2.0}, "tail": 3.0}', encoding="utf-8")
    held = timeline.build(v, None, duration=dur)["scenes"][0]
    assert held["paras"][0]["start"] == base["paras"][0]["start"] + 18   # lead 1.0 instead of 0.4
    assert held["paras"][1]["audioFrom"] == base["paras"][1]["audioFrom"] + 18 + 60
    assert held["dur"] == base["dur"] + 18 + 60 + 60                 # tail 3.0 instead of 1.0
    # A language's own holds replace (not merge with) the shared file.
    put_take(v, 1, ["aa bb", "cc dd"], lang="pt-BR")
    (v.dir / "script.pt-BR.md").write_text(script_of(("Azul", ["aa bb", "cc dd"])), encoding="utf-8")
    (v.dir / "holds" / "pt-BR").mkdir()
    (v.dir / "holds" / "pt-BR" / "s01.json").write_text('{"tail": 2.0}', encoding="utf-8")
    pt = timeline.build(v, "pt-BR", duration=dur)["scenes"][0]
    assert pt["paras"][0]["start"] == base["paras"][0]["start"]
    assert pt["dur"] == base["dur"] + 30
    assert pt["audio"] == "narration/pt-BR/scene-01.take-1.mp3" and pt["title"] == "Azul"
    assert v.timeline_path("pt-BR").name == "timeline.pt-BR.json" and v.timeline_path("pt-BR").is_file()


def test_timeline_words_relative_to_scene(ev_ws):
    v = video(ev_ws, script_of(("One", ["aa bb"]), ("Two", ["cc dd", "ee"])))
    put_take(v, 1, ["aa bb"])
    put_take(v, 2, ["cc dd", "ee"])
    tl = timeline.build(v, None, duration=dur)
    s1, s2 = tl["scenes"]
    assert s2["start"] == s1["dur"] and tl["total"] == s1["dur"] + s2["dur"]
    assert [w["w"] for w in s2["words"]] == ["cc", "dd", "ee"]
    assert [w["p"] for w in s2["words"]] == [1, 1, 2]
    first = s2["words"][0]
    assert first["f"] == approx(12) and first["e"] == approx(18)     # lead 0.4 s, "cc" is 0.2 s
    assert s1["words"][0]["f"] == first["f"]                         # not offset by the scene's start
    assert s2["words"][2]["f"] > s2["paras"][1]["start"] - 2


def test_timeline_folds_multiword_respelling(ev_ws):
    v = video(ev_ws, script_of(("Count", ["2,318 bolts"])))
    sent = "two thousand, three hundred and eighteen bolts"
    put_take(v, 1, ["2,318 bolts"], sent=sent)
    tl = timeline.build(v, None, duration=dur)
    words = tl["scenes"][0]["words"]
    assert [w["w"] for w in words] == ["2,318", "bolts"]
    shift = 12   # the lead, in frames
    assert words[0]["f"] == shift                                          # first sent word starts at 0
    assert words[0]["e"] == shift + round(len("two thousand, three hundred and eighteen") * LETTER * 30)
    assert words[1]["e"] == shift + round(len(sent) * LETTER * 30)


def test_align_words_equal_counts_pair_one_to_one():
    out = timeline.align_words(["a", "b"], [("a", 0), ("b", 2)])
    assert out == [("a", ("a", 0), ("a", 0)), ("b", ("b", 2), ("b", 2))]


def test_timeline_uses_pinned_take(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb"])))
    put_take(v, 1, ["aa bb"], take=1)
    put_take(v, 1, ["aa bb"], take=2)
    assert timeline.build(v, None, duration=dur)["scenes"][0]["take"] == 2
    cfg = yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))
    cfg["takes"] = {"en": {1: 1}}
    (v.dir / "video.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    v = load_video(ev_ws, "sky")
    assert narration.chosen_take(v, 1, None).name == "scene-01.take-1.mp3"
    sc = timeline.build(v, None, duration=dur)["scenes"][0]
    assert sc["take"] == 1 and sc["audio"].endswith("take-1.mp3")


def test_timeline_refuses_changed_script_and_missing_take(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb"])))
    with pytest.raises(EVError, match="scene 1.*no take"):
        timeline.build(v, None, duration=dur)
    put_take(v, 1, ["aa bb"], text="old words")
    with pytest.raises(EVError, match="script changed"):
        timeline.build(v, None, duration=dur)


def test_timeline_unknown_language(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb"])))
    with pytest.raises(EVError, match="fr"):
        timeline.build(v, "fr", duration=dur)


def test_cli_timeline_in_accented_path(ev_ws, run_ev, monkeypatch):
    v = video(ev_ws, script_of(("Blue", ["aa bb"])))
    put_take(v, 1, ["aa bb"])
    monkeypatch.setattr(timeline, "duration", dur)
    from explainer import cli
    assert cli.main(["timeline", "sky"]) == 0
    assert v.timeline_path(None).is_file()


def test_align_words_keeps_the_script_words_when_several_are_respelled_as_more():
    # "2,318 bolts" sent as five words, or two script words sent as three: the captions keep the written words.
    sent = [("Dr", 0), ("Smith", 3), ("et", 9), ("al", 12)]
    out = timeline.align_words(["Doctor", "Smith", "and", "colleagues"], sent[:2] + [("and", 9), ("co", 13), ("workers", 16)])
    assert [w for w, _, _ in out] == ["Doctor", "Smith", "and", "colleagues"]
    assert out[3][1] == ("co", 13) and out[3][2] == ("workers", 16)
    out = timeline.align_words(["one", "two", "three"], [("a", 0), ("b", 2), ("c", 4), ("d", 6), ("e", 8)])
    assert [w for w, _, _ in out] == ["one", "two", "three"]
    assert out[0][1] == ("a", 0) and out[-1][2] == ("e", 8)
    assert all(first[1] <= last[1] for _, first, last in out)
    out = timeline.align_words(["x", "1 000", "y"], [("x", 0), ("thousand", 2), ("y", 11)])  # fewer sent words
    assert [w for w, _, _ in out] == ["x", "1 000", "y"]


def test_a_hold_after_a_paragraph_the_scene_does_not_have_is_refused(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb", "cc dd"])))
    put_take(v, 1, ["aa bb", "cc dd"])
    (v.dir / "holds").mkdir(exist_ok=True)
    (v.dir / "holds" / "s01.json").write_text('{"after": {"3": 2.0}}', encoding="utf-8")
    with pytest.raises(EVError, match=r"s01\.json.*paragraph 3.*2 paragraphs"):
        timeline.build(v, None, duration=dur)


def test_cli_timeline_prints_minutes_and_seconds(ev_ws, monkeypatch, capsys):
    from explainer import cli
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    v = video(ev_ws, script_of(("One", ["aa bb"]), ("Two", ["cc dd"])))
    put_take(v, 1, ["aa bb"])
    put_take(v, 2, ["cc dd"])
    monkeypatch.setattr(timeline, "duration", lambda mp3: 95.0)
    assert cli.main(["timeline", "sky"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("scene  1: starts 0:00, lasts  96.4 s")
    assert out[1].startswith("scene  2: starts 1:36, lasts")
    assert out[2].startswith("total 5784 frames = 3:12.8 ->")
