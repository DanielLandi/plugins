import importlib.util
import json

import pytest

from explainer import cues, timeline
from explainer.errors import EVError
from conftest import REPO

from test_ev_timeline import dur, put_take, script_of, video

CUELIB = REPO / "explainer-videos" / "engine" / "blender" / "cuelib.py"


def scene_code(v, n, code, folder=False):
    if folder:
        d = v.dir / "scenes" / f"s{n:02d}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "parts.tsx").write_text(code, encoding="utf-8")
    else:
        (v.dir / "scenes" / f"S{n:02d}.tsx").write_text(code, encoding="utf-8")


def built(ev_ws, paras=("aa bb cc", "dd ee ff"), languages=("en",)):
    v = video(ev_ws, script_of(("Blue", list(paras))), languages=languages)
    put_take(v, 1, list(paras))
    timeline.build(v, None, duration=dur)
    return v


def test_calls_reads_scene_file_and_folder(ev_ws):
    v = built(ev_ws)
    scene_code(v, 1, "const a = cue(ID, 'aa bb'); const b = cueEnd(ID, \"cc\", 2); const x = c('dd');\n"
                     "const y = ce(ID, `ee ff`, 3); const z = abc('no');")
    scene_code(v, 1, "cue(ID, 'it\\'s', 1)", folder=True)
    assert cues.calls(v, 1) == [("aa bb", 1), ("cc", 2), ("dd", 1), ("ee ff", 3), ("it's", 1)]
    assert cues.calls(v, 9) == []


def test_cues_check_finds_missing_phrase(ev_ws):
    v = built(ev_ws)
    scene_code(v, 1, "cue(ID, 'bb cc'); cue(ID, 'never said');")
    out = cues.check(v, None)
    assert len(out) == 1 and out[0].startswith("MISSING scene 1:") and "never said" in out[0]
    scene_code(v, 1, "cue(ID, 'bb cc');")
    assert cues.check(v, None) == []


def test_cues_check_nth_occurrence(ev_ws):
    v = built(ev_ws, paras=("aa bb aa", "aa"))
    scene_code(v, 1, "cue(ID, 'aa', 3); cue(ID, 'aa', 4);")
    out = cues.check(v, None)
    assert len(out) == 1 and "occurrence 4" in out[0]


def test_cues_check_all_and_scene_filter(ev_ws):
    v = built(ev_ws)
    scene_code(v, 1, "cue(ID, 'aa');")
    out = cues.check(v, None, all_=True)
    assert out and out[0].startswith("== scene 1") and "aa" in out[0]
    assert cues.check(v, None, scenes=[2], all_=True) == []


def test_cues_check_second_language_missing(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb cc", "dd ee ff"])), languages=("en", "pt-BR"))
    put_take(v, 1, ["aa bb cc", "dd ee ff"])
    (v.dir / "script.pt-BR.md").write_text(script_of(("Azul", ["gg hh ii", "jj kk ll"])), encoding="utf-8")
    put_take(v, 1, ["gg hh ii", "jj kk ll"], lang="pt-BR")
    timeline.build(v, None, duration=dur)
    timeline.build(v, "pt-BR", duration=dur)
    scene_code(v, 1, "cue(ID, 'bb cc'); cue(ID, 'dd'); cueEnd(ID, 'ee'); cue(ID, 'aa'); cue(ID, 'ff');")
    (v.dir / "cues.pt-BR.json").write_text(json.dumps({"1": {
        "bb cc": "hh ii",                 # fine
        "dd": "ll",                       # right paragraph? no: paragraph 2 in both, but 'll' is at the end -> LOOK
        "end:ee": "zzz",                  # the pt-BR narration does not say it
        "aa": "jj",                       # wrong paragraph (2, English is in 1)
    }}), encoding="utf-8")                # "ff" has no entry
    out = cues.check(v, "pt-BR")
    text = "\n".join(out)
    assert "MISSING scene 1: \"ff\"" in text and "no phrase in cues.pt-BR.json" in text
    assert "MISSING scene 1: \"ee\"" in text and "zzz" in text
    assert "MISSING scene 1: \"aa\"" in text and "paragraph 2" in text
    assert any(l.startswith("LOOK") and "\"dd\"" in l for l in out)
    assert not any("\"bb cc\"" in l for l in out)


def test_cues_check_second_language_all_fine(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb cc"])), languages=("en", "pt-BR"))
    put_take(v, 1, ["aa bb cc"])
    (v.dir / "script.pt-BR.md").write_text(script_of(("Azul", ["xx yy zz"])), encoding="utf-8")
    put_take(v, 1, ["xx yy zz"], lang="pt-BR")
    timeline.build(v, None, duration=dur)
    timeline.build(v, "pt-BR", duration=dur)
    scene_code(v, 1, "cue(ID, 'bb'); cueEnd(ID, 'bb');")
    (v.dir / "cues.pt-BR.json").write_text(json.dumps({"1": {"bb": "yy"}}), encoding="utf-8")
    assert cues.check(v, "pt-BR") == []


def test_check_without_timeline_says_run_timeline(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa"])))
    with pytest.raises(EVError, match="timeline"):
        cues.check(v, None)


def load_cuelib():
    spec = importlib.util.spec_from_file_location("ev_cuelib", CUELIB)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_cuelib_reads_timeline(ev_ws, monkeypatch):
    v = video(ev_ws, script_of(("Blue", ["It's the café, Aa Bb", "dd ee aa bb"])), languages=("en", "pt-BR"))
    put_take(v, 1, ["It's the café, Aa Bb", "dd ee aa bb"])
    (v.dir / "script.pt-BR.md").write_text(script_of(("Azul", ["xx yy zz", "ww"])), encoding="utf-8")
    put_take(v, 1, ["xx yy zz", "ww"], lang="pt-BR")
    tl = timeline.build(v, None, duration=dur)
    timeline.build(v, "pt-BR", duration=dur)
    (v.dir / "cues.pt-BR.json").write_text(json.dumps({"1": {"aa bb": "yy zz", "aa bb#2": "ww", "end:dd": "xx"}}),
                                           encoding="utf-8")
    cuelib = load_cuelib()
    monkeypatch.setenv("EV_VIDEO", str(v.dir))
    monkeypatch.setenv("EV_LANG", "en")
    n = cuelib.Narration(1)
    words = tl["scenes"][0]["words"]
    # The same frame the timeline (and so the checker) finds, accents and apostrophes included.
    assert n.cue("café aa") == words[2]["f"]
    assert n.cue("aa bb") == words[3]["f"]
    assert n.cue("it's the cafe") == words[0]["f"]
    assert n.cue("aa bb", 2) == words[-2]["f"]
    assert n.cue_end("aa bb", 2) == words[-1]["e"]
    assert n.fps == 30 and n.para(2)["n"] == 2
    for phrase, nth in (("café aa", 1), ("aa bb", 2), ("it's the cafe", 1)):
        f, e = cues.find(tl["scenes"][0], phrase, nth)
        assert (n.cue(phrase, nth), n.cue_end(phrase, nth)) == (f, e)
    with pytest.raises(cuelib.CueError, match="does not say"):
        n.cue("nothing here")
    monkeypatch.setenv("EV_LANG", "pt-BR")
    pt = cuelib.Narration(1)
    ptw = json.loads(v.timeline_path("pt-BR").read_text(encoding="utf-8"))["scenes"][0]["words"]
    assert pt.cue("aa bb") == ptw[1]["f"]
    assert pt.cue("aa bb", 2) == ptw[3]["f"]
    assert pt.cue_end("dd") == ptw[0]["e"]
    with pytest.raises(cuelib.CueError, match="cues.pt-BR.json"):
        pt.cue("café aa")


def test_cuelib_needs_environment(monkeypatch):
    cuelib = load_cuelib()
    monkeypatch.delenv("EV_VIDEO", raising=False)
    with pytest.raises(cuelib.CueError, match="EV_VIDEO"):
        cuelib.Narration(1)


def test_cli_cues_check(ev_ws, capsys):
    v = built(ev_ws)
    scene_code(v, 1, "cue(ID, 'nope');")
    from explainer import cli
    assert cli.main(["cues", "check", "sky"]) == 1
    assert "MISSING scene 1" in capsys.readouterr().out
    scene_code(v, 1, "cue(ID, 'aa');")
    assert cli.main(["cues", "check", "sky", "1"]) == 0


def test_cuelib_refuses_wrong_language_timeline(ev_ws, monkeypatch):
    v = built(ev_ws)
    assert json.loads(v.timeline_path(None).read_text(encoding="utf-8"))["lang"] == "en"
    cuelib = load_cuelib()
    monkeypatch.setenv("EV_VIDEO", str(v.dir))
    monkeypatch.setenv("EV_LANG", "pt-BR")
    with pytest.raises(cuelib.CueError, match="pt-BR"):
        cuelib.Narration(1)
    monkeypatch.setenv("EV_LANG", "en")
    assert cuelib.Narration(1).cue("aa") >= 0


def test_cli_cues_check_second_language(ev_ws, capsys):
    v = video(ev_ws, script_of(("Blue", ["aa bb cc"])), languages=("en", "pt-BR"))
    put_take(v, 1, ["aa bb cc"])
    (v.dir / "script.pt-BR.md").write_text(script_of(("Azul", ["xx yy zz"])), encoding="utf-8")
    put_take(v, 1, ["xx yy zz"], lang="pt-BR")
    timeline.build(v, None, duration=dur)
    timeline.build(v, "pt-BR", duration=dur)
    scene_code(v, 1, "cue(ID, 'bb');")
    from explainer import cli
    assert cli.main(["cues", "check", "sky", "--lang", "pt-BR"]) == 1
    assert "MISSING scene 1" in capsys.readouterr().out
    (v.dir / "cues.pt-BR.json").write_text(json.dumps({"1": {"bb": "yy"}}), encoding="utf-8")
    assert cli.main(["cues", "check", "sky", "--lang", "pt-BR"]) == 0


def test_the_summary_counts_the_phrases_to_look_at(ev_ws):
    v = video(ev_ws, script_of(("Blue", ["aa bb cc dd ee ff"])), languages=("en", "pt-BR"))
    put_take(v, 1, ["aa bb cc dd ee ff"])
    (v.dir / "script.pt-BR.md").write_text(script_of(("Azul", ["gg hh ii jj kk ll"])), encoding="utf-8")
    put_take(v, 1, ["gg hh ii jj kk ll"], lang="pt-BR")
    timeline.build(v, None, duration=dur)
    timeline.build(v, "pt-BR", duration=dur)
    scene_code(v, 1, "cue(ID, 'aa'); cue(ID, 'bb');")
    (v.dir / "cues.pt-BR.json").write_text(json.dumps({"1": {"aa": "ll", "bb": "hh"}}), encoding="utf-8")
    out = cues.check(v, "pt-BR", all_=True)
    assert out[0].startswith("== scene 1: 2 phrases, 0 missing, 1 to look at, 1 fine:")
    assert sum(l.startswith("LOOK") for l in out) == 1


def test_cues_check_reads_the_blender_scripts(ev_ws):
    v = built(ev_ws)
    scene_code(v, 1, "export const S01 = () => null;\n")
    (v.dir / "blender").mkdir(exist_ok=True)
    (v.dir / "blender" / "crane.py").write_text(
        "from cuelib import Narration\nn = Narration(1)\nA = n.cue('bb cc')\nB = n.cue_end(\"never said\", 2)\n",
        encoding="utf-8")
    (v.dir / "blender" / "shapes.py").write_text("def drone(): return n.cue('not a scene file')\n", encoding="utf-8")
    out = cues.check(v, None)
    assert out == ['MISSING scene 1: "never said" (occurrence 2) in crane.py']
    assert ("bb cc", 1) in cues.calls(v, 1)


def test_cuelib_says_an_old_timeline_needs_rebuilding(ev_ws, monkeypatch):
    v = built(ev_ws)
    f = v.timeline_path(None)
    data = json.loads(f.read_text(encoding="utf-8"))
    del data["lang"]  # built before timelines named their language
    f.write_text(json.dumps(data), encoding="utf-8")
    cuelib = load_cuelib()
    monkeypatch.setenv("EV_VIDEO", str(v.dir))
    monkeypatch.setenv("EV_LANG", "en")
    with pytest.raises(cuelib.CueError, match=r"timeline\.json names no language.*run `timeline` again"):
        cuelib.Narration(1)


@pytest.mark.parametrize("phrase", ["It’s the Café, “Aa” Bb!", "naïve  coöperation", "São Paulo — 2,318 km",
                                    "rock'n'roll (live)", "ÅNGSTRÖM; Ærø", "x-ray/gamma 3.5"])
def test_cuelib_and_the_checker_normalise_alike(phrase):
    cuelib = load_cuelib()
    assert cuelib._norm(phrase) == cues.norm(phrase)
    assert [cuelib._word(w) for w in phrase.split()] == [cues._word(w) for w in phrase.split()]
