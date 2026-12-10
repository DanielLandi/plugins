import json

import pytest
import yaml

from explainer.errors import EVError
from explainer.video import load_video, new_video
from explainer.workspace import init_workspace, load_workspace


def test_init_writes_config_and_remembers_home(tmp_path):
    ws = init_workspace(tmp_path / "proj", tmp_path / "out")
    cfg = yaml.safe_load((tmp_path / "proj" / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["results_dir"] == str((tmp_path / "out").resolve())
    again = load_workspace()
    assert again == ws and again.results_dir == (tmp_path / "out").resolve()
    assert again.explainers_dir == tmp_path / "proj" / "explainers"


def test_load_without_init_says_run_init():
    with pytest.raises(EVError, match="init"):
        load_workspace()


def test_new_video_copies_template_and_fills_slug(ev_ws):
    v = new_video(ev_ws, "sky-blue", "Why the sky is blue")
    assert v.cfg["slug"] == "sky-blue" and v.cfg["title"] == "Why the sky is blue"
    assert v.cfg["cap"] == 0.0 and v.cfg["fps"] == 30 and v.cfg["languages"] == ["en"]
    assert v.cfg["plugin_version"] == "0.2.0"
    for name in ("brief.md", "sources.md", "script.md", "plan.md", "style.md", "scenes/index.ts", "holds/.keep"):
        assert (v.dir / name).exists()
    assert "__" not in (v.dir / "video.yaml").read_text(encoding="utf-8")
    for sub in ("narration", "music", "images", "generated", "clips"):
        assert (v.source / sub).is_dir()
    assert load_video(ev_ws, "sky-blue").cfg == v.cfg


def test_new_video_refuses_existing_slug(ev_ws):
    new_video(ev_ws, "sky-blue", "A")
    with pytest.raises(EVError, match="already exists"):
        new_video(ev_ws, "sky-blue", "B")


def test_new_video_copies_house_style(ev_ws, tmp_path):
    style = tmp_path / "house.md"
    style.write_text("# House\nnarrator: I\n", encoding="utf-8")
    ws = type(ev_ws)(**{**ev_ws.__dict__, "house_style": style})
    v = new_video(ws, "x1", "X")
    assert (v.dir / "style.md").read_text(encoding="utf-8") == "# House\nnarrator: I\n"


@pytest.mark.parametrize("slug", ["Sky Blue", "sky--blue", "-sky", "sky_blue", ""])
def test_slug_must_be_kebab(ev_ws, slug):
    with pytest.raises(EVError, match="lowercase"):
        new_video(ev_ws, slug, "T")


@pytest.mark.parametrize("slug", ["../outside", "..", "sky/blue", "Sky", ""])
def test_load_video_refuses_a_name_that_is_not_a_slug(ev_ws, slug):
    outside = ev_ws.explainers_dir.parent / "outside"
    outside.mkdir(exist_ok=True)
    (outside / "video.yaml").write_text("slug: outside\n", encoding="utf-8")  # a video.yaml it must never reach
    with pytest.raises(EVError, match=r"is not a video name: use lowercase letters, digits and single hyphens"):
        load_video(ev_ws, slug)


def test_lang_suffix_and_paths(ev_ws):
    v = new_video(ev_ws, "sky-blue", "T")
    assert v.lang_suffix("en") == "" and v.lang_suffix("pt-BR") == ".pt-BR"
    assert v.script_path().name == "script.md" and v.script_path("pt-BR").name == "script.pt-BR.md"
    assert v.timeline_path("pt-BR").name == "timeline.pt-BR.json"
    assert v.takes_dir("pt-BR") == v.source / "narration" / "pt-BR"
    assert v.takes_dir() == v.takes_dir("en") == v.source / "narration"
    assert v.flat_film().name == "sky-blue.mp4" and v.flat_film("pt-BR").name == "sky-blue.pt-BR.mp4"
    assert v.flat_film(name="cut").name == "cut.mp4"


def test_cli_init_and_new_in_accented_path(run_ev, tmp_path):
    home = tmp_path / "Vídeos" / "Meus Explainers"
    r = run_ev("init", "--path", home, "--results-dir", tmp_path / "Filmes finais")
    assert r.returncode == 0, r.stderr
    r = run_ev("new", "sky-blue", "--title", "Why the sky is blue")
    assert r.returncode == 0, r.stderr
    assert (home / "explainers" / "sky-blue" / "video.yaml").is_file()
    r = run_ev("where", "sky-blue")
    assert r.returncode == 0 and "Filmes finais" in r.stdout
    r = run_ev("new", "Bad Name", "--title", "T")
    assert r.returncode == 2 and r.stderr.startswith("error:")


def test_cli_prints_utf8_even_when_the_locale_is_not(run_ev, tmp_path):
    # On Windows a piped stdout uses the ANSI code page (cp1252), so `where` printed "Vídeos" as the byte 0xED and the
    # caller reading UTF-8 got nothing (subprocess's reader thread died: stdout None). PYTHONIOENCODING simulates it.
    import os
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    home = tmp_path / "Vídeos" / "Meus Explainers"
    assert run_ev("init", "--path", home, "--results-dir", tmp_path / "Filmes finais", env=env).returncode == 0
    assert run_ev("new", "sky-blue", "--title", "Why the sky is blue", env=env).returncode == 0
    r = run_ev("where", "sky-blue", env=env)
    assert r.returncode == 0 and "Vídeos" in r.stdout
    r = run_ev("new", "Água", "--title", "T", env=env)
    assert r.returncode == 2 and "Água" in r.stderr


def test_title_with_quote_backslash_colon_round_trips(ev_ws):
    title = 'He said "hi": D:\\dir\\a\\b'
    v = new_video(ev_ws, "odd-title", title)
    assert load_video(ev_ws, "odd-title").cfg["title"] == title == v.cfg["title"]
    assert "odd-title" in (v.dir / "video.yaml").read_text(encoding="utf-8")
    thumbs = (v.dir / "thumbs.tsx").read_text(encoding="utf-8")
    assert json.dumps(title) in thumbs and "__TITLE__" not in thumbs


def test_multiline_title_becomes_one_line(ev_ws):
    v = new_video(ev_ws, "two-lines", "first\nsecond")
    assert v.cfg["title"] == "first second"


def test_failure_after_copy_leaves_no_folder(ev_ws, monkeypatch):
    import explainer.video as video
    real = video.load_video
    calls = []

    def boom(ws, slug):
        calls.append(1)
        raise OSError("disk says no")
    monkeypatch.setattr(video, "load_video", boom)
    with pytest.raises(OSError):
        new_video(ev_ws, "retry-me", "T")
    assert not (ev_ws.explainers_dir / "retry-me").exists()
    assert not (ev_ws.results_dir / "retry-me").exists()
    monkeypatch.setattr(video, "load_video", real)
    assert new_video(ev_ws, "retry-me", "T").slug == "retry-me"


def test_new_video_report_starts_at_the_brief_gate(ev_ws):
    # The make skill reads `Stage:` and `Waiting for:` under the title to resume; a new video starts at stage 1.
    lines = (new_video(ev_ws, "sky-blue", "Sky").dir / "report.md").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "# Report: Sky"
    assert "Stage: 1. Brief" in lines[1:4] and "Waiting for: approval of the brief" in lines[1:4]


def test_new_video_brief_has_every_section_the_reference_asks_for(ev_ws):
    text = (new_video(ev_ws, "sky-blue", "Sky").dir / "brief.md").read_text(encoding="utf-8")
    heads = [l[3:].strip() for l in text.splitlines() if l.startswith("## ")]
    for head in ("The request, word for word", "Question", "Audience", "Length and tone", "Languages", "Voice",
                 "Budget cap", "Style", "Must include", "Must avoid", "Where the request needs checking"):
        assert head in heads, head


def test_new_video_ignores_the_ledger_lock(ev_ws):
    # The ledger's lock file sits beside spend.md; it holds nothing worth keeping in git.
    ignored = (new_video(ev_ws, "sky-blue", "Sky").dir / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "spend.md.lock" in ignored


def test_load_workspace_takes_a_folder_and_init_leaves_the_environment_alone(tmp_path, monkeypatch):
    other = init_workspace(tmp_path / "other", tmp_path / "out-other")
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(other.root))
    import explainer.workspace as workspace
    seen = []
    real = type(workspace.os.environ).__setitem__
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(type(workspace.os.environ), "__setitem__", lambda self, k, v: seen.append(k) or real(self, k, v))
        ws = init_workspace(tmp_path / "proj", tmp_path / "out")
    assert seen == [] and ws.root == (tmp_path / "proj").resolve()
    assert load_workspace(tmp_path / "proj") == ws


def test_init_with_a_relative_path_remembers_and_prints_it_absolute(tmp_path, monkeypatch, capsys):
    from explainer import cli
    monkeypatch.chdir(tmp_path)
    assert cli.main(["init", "--path", "proj", "--results-dir", "out"]) == 0
    out = capsys.readouterr().out
    assert f"explainers folder: {(tmp_path / 'proj').resolve()}" in out
    assert f"results folder: {(tmp_path / 'out').resolve()}" in out


def test_init_again_keeps_the_config_and_says_so_when_results_differ(tmp_path, capsys):
    from explainer import cli
    first = init_workspace(tmp_path / "proj", tmp_path / "out")
    assert init_workspace(tmp_path / "proj") == first  # re-init keeps the config
    assert cli.main(["init", "--path", str(tmp_path / "proj"), "--results-dir", str(tmp_path / "elsewhere")]) == 0
    captured = capsys.readouterr()
    assert f"results folder: {first.results_dir}" in captured.out
    assert "kept" in captured.err and "config.yaml" in captured.err and "results_dir" in captured.err
    assert load_workspace(tmp_path / "proj").results_dir == first.results_dir


def test_new_video_refuses_a_house_style_that_is_not_a_file(ev_ws, tmp_path):
    ws = type(ev_ws)(**{**ev_ws.__dict__, "house_style": tmp_path / "missing.md"})
    with pytest.raises(EVError, match="house_style .* is not a file"):
        new_video(ws, "x1", "X")
    assert not (ev_ws.explainers_dir / "x1").exists()


def test_load_video_of_a_missing_video_says_how_to_make_it(ev_ws):
    with pytest.raises(EVError, match=r"no video 'nope' in .*: make it with `new nope --title"):
        load_video(ev_ws, "nope")


@pytest.mark.parametrize("title", ["", "   ", "\n\t"])
def test_new_video_needs_a_title(ev_ws, title):
    with pytest.raises(EVError, match="title"):
        new_video(ev_ws, "untitled", title)
    assert not (ev_ws.explainers_dir / "untitled").exists()


def test_new_video_keeps_the_comments_in_video_yaml(ev_ws):
    v = new_video(ev_ws, "sky-blue", 'He said "hi": D:\\dir — ok')
    text = (v.dir / "video.yaml").read_text(encoding="utf-8")
    assert "# Most you allow this video to spend on paid calls" in text
    assert v.cfg["title"] == 'He said "hi": D:\\dir — ok' and v.cfg["cap"] == 0.0 and v.cfg["slug"] == "sky-blue"


def test_template_code_files_quote_the_title_placeholder():
    # Code files get the title as a JSON string literal only where it is written "__TITLE__"; a bare one would be
    # pasted unquoted into TypeScript.
    import re
    from explainer.video import TEMPLATE
    for f in TEMPLATE.rglob("*"):
        if f.is_file() and f.suffix in {".ts", ".tsx"}:
            text = f.read_text(encoding="utf-8")
            assert not re.search(r'(?<!")__TITLE__|__TITLE__(?!")', text), f


def test_one_place_names_the_languages_and_the_cue_tables(ev_ws):
    v = new_video(ev_ws, "sky-blue", "T")
    assert v.languages == ["en"] and v.cues_path("pt-BR").name == "cues.pt-BR.json"
    v.cfg["languages"] = ["pt-BR", 7]
    assert v.languages == ["pt-BR", "7"] and v.primary == "pt-BR" and v.cues_path("pt-BR").name == "cues.json"
