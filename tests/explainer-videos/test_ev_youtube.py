import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from explainer import films, youtube
from explainer.errors import EVError
from test_ev_engine_e2e import engine_env, installed  # noqa: F401  (fixtures for the engine test)
from test_ev_timeline import script_of, video

FPS = 30


def words(text, start=0, per=9, para=1):
    """Words of a sentence, `per` frames each, from frame `start` of the scene."""
    out, f = [], start
    for w in text.split():
        out.append({"w": w, "f": f, "e": f + per - 2, "p": para})
        f += per
    return out


def write_timeline(v, scenes, lang=None):
    """scenes: (title, start_frame, dur_frames, words)."""
    data = {"lang": lang or v.primary, "fps": FPS, "scenes": [
        {"id": i, "title": t, "start": s, "dur": d, "words": w} for i, (t, s, d, w) in enumerate(scenes, 1)]}
    data["total"] = scenes[-1][1] + scenes[-1][2]
    v.timeline_path(lang).write_text(json.dumps(data), encoding="utf-8")
    return data


def lever_video(ev_ws, languages=("en",), film=True):
    v = video(ev_ws, script_of(("Push", ["A lever turns a small push into a big lift [S1]."]),
                               ("Pivot", ["The pivot sets the ratio."]),
                               ("Load", ["Move the load closer."]), head="# Levers\n\n"), languages=languages)
    (v.dir / "sources.md").write_text(
        "# Sources\n\n- **[S1]** A. Writer, How levers work, 2001. https://example.org/levers — Read: chapter 1. "
        'Supports: "a lever multiplies force".\n'
        "- **[S2]** B. Author, Torque notes. https://example.org/torque — Read: all. Supports: \"torque\".\n",
        encoding="utf-8")
    write_timeline(v, [("Push", 0, 600, words("A lever turns a small push into a big lift.")),
                       ("Pivot", 615, 450, words("The pivot sets the ratio.")),
                       ("Load", 1100, 400, words("Move the load closer."))])
    if film:  # a finished film in each language's folder, for the package to go beside
        for code in v.languages:
            f = films.new_place(v, code).film()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"film")
    return v


def place(v, lang=None):
    return films.find(v, lang)


YOUTUBE_MD = """# YouTube

## Title options
- How a lever works
- Why a long handle helps

## Description
A lever turns a small push into a big lift.
Here is why it works.

## Notes on simplifications
- The lever is treated as rigid.
- Friction at the pivot is ignored.
"""


# ---- captions ---------------------------------------------------------------------------------------------------

def test_srt_and_vtt_from_words(ev_ws):
    v = lever_video(ev_ws)
    srt, vtt = youtube.captions(v, None)
    first = srt.split("\n\n")[0].splitlines()
    assert first[0] == "1"
    assert re.fullmatch(r"00:00:00,000 --> 00:00:0\d,\d{3}", first[1])
    assert first[2].startswith("A lever turns")
    assert vtt.startswith("WEBVTT\n\n")
    assert "00:00:00.000 --> " in vtt and "," not in vtt.split("\n\n")[1].splitlines()[0]
    # the second scene starts at frame 615: its first caption starts at 20.5 s
    assert "00:00:20,500 -->" in srt
    assert srt.endswith("\n")


def test_caption_lines_respect_limit(ev_ws):
    v = lever_video(ev_ws)
    long = "alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike november oscar papa quebec romeo"
    write_timeline(v, [("Push", 0, 900, words(long))])
    (v.dir / "style.md").write_text("# Style\n\ncaption_chars: 20\n", encoding="utf-8")
    srt, _ = youtube.captions(v, None)
    cues = [c.splitlines()[2:] for c in srt.strip().split("\n\n")]
    assert len(cues) >= 3
    for lines in cues:
        assert 1 <= len(lines) <= 2
        assert all(len(line) <= 20 for line in lines)
    assert " ".join(" ".join(c) for c in cues) == long


def test_captions_use_the_languages_own_timeline(ev_ws):
    v = lever_video(ev_ws, languages=("en", "pt-BR"))
    write_timeline(v, [("Empurrar", 0, 300, words("A alavanca ajuda."))], lang="pt-BR")
    srt, _ = youtube.captions(v, "pt-BR")
    assert "A alavanca ajuda." in srt and "lever" not in srt
    with pytest.raises(EVError, match="not one of this video's languages"):
        youtube.captions(v, "fr")


def test_captions_need_a_timeline(ev_ws):
    v = video(ev_ws, script_of(("Push", ["A push."])))
    with pytest.raises(EVError, match=r"no timeline\.json yet: run `timeline sky`"):
        youtube.captions(v, None)


# ---- chapters and limits ----------------------------------------------------------------------------------------

def test_chapters_start_at_zero_and_round_down(ev_ws):
    v = lever_video(ev_ws)
    tl = json.loads(v.timeline_path(None).read_text(encoding="utf-8"))
    ch = youtube.chapters(tl)
    assert ch == [(0, "Push"), (20, "Pivot"), (36, "Load")]  # 615/30 = 20.5, 1100/30 = 36.67
    assert youtube.stamp(0) == "0:00" and youtube.stamp(20) == "0:20" and youtube.stamp(3725) == "1:02:05"
    assert youtube.stamp(600) == "10:00"


def good(**kw):
    args = dict(desc="Short text.\n\n0:00 A\n0:20 B\n0:40 C", chapters=[(0, "A"), (20, "B"), (40, "C")], total=60)
    args.update(kw)
    return args


def test_limits_accept_a_good_description():
    youtube.check_limits(**good())


def test_limits_reject_angle_brackets():
    with pytest.raises(EVError) as e:
        youtube.check_limits(**good(desc="Use a <b> tag and a > sign"))
    assert "< or >" in str(e.value)


def test_limits_reject_short_chapter():
    with pytest.raises(EVError) as e:
        youtube.check_limits(**good(chapters=[(0, "A"), (5, "B"), (40, "C")]))
    assert '"A"' in str(e.value) and "10 s" in str(e.value)
    with pytest.raises(EVError, match="at least three chapters"):
        youtube.check_limits(**good(chapters=[(0, "A"), (30, "B")]))
    with pytest.raises(EVError, match="0:00"):
        youtube.check_limits(**good(chapters=[(2, "A"), (20, "B"), (40, "C")]))
    with pytest.raises(EVError, match="last chapter"):  # the last one is measured to the end of the film
        youtube.check_limits(**good(total=45))


def test_limits_count_characters_and_bytes_and_report_every_problem():
    with pytest.raises(EVError) as e:
        youtube.check_limits(**good(desc="é" * 3000 + " <", titles=["t" * 101]))
    msg = str(e.value)  # 3002 characters but 6002 bytes
    assert "6002 bytes" in msg and "3002 characters" not in msg
    assert "< or >" in msg and "title" in msg and "101" in msg
    with pytest.raises(EVError, match="characters"):
        youtube.check_limits(**good(desc="x" * 5001))
    youtube.check_limits(**good(desc="x" * 5000))


def test_sources_mismatch_detected():
    with pytest.raises(EVError) as e:
        youtube.check_limits(**good(pinned="SOURCES\n[S1] One.\n[S3] Three.", source_ids=["S1", "S2"]))
    assert "S2" in str(e.value) and "S3" in str(e.value)
    youtube.check_limits(**good(pinned="[S2] Two.\n[S1] One.", source_ids=["S1", "S2"]))
    with pytest.raises(EVError, match="pinned comment"):
        youtube.check_limits(**good(pinned="x" * 10001))


# ---- the description --------------------------------------------------------------------------------------------

def test_sources_go_to_pinned_comment(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "youtube.md").write_text(YOUTUBE_MD, encoding="utf-8")
    (v.source / "credits.json").write_text(json.dumps([
        {"file": "images/lever.png", "title": "Lever drawing", "author": "C. Artist", "licence": "CC0",
         "source_url": "https://example.org/lever.png", "kind": "image"}]), encoding="utf-8")
    desc, pinned = youtube.description(v, None)
    assert desc.startswith("A lever turns a small push into a big lift.")
    assert "0:00 Push\n0:20 Pivot\n0:36 Load" in desc
    assert "Lever drawing" in desc and "C. Artist" in desc and "CC0" in desc
    assert "[S1]" not in desc and "https://example.org/levers" not in desc
    assert "[S1] A. Writer, How levers work, 2001. https://example.org/levers" in pinned
    assert "[S2]" in pinned
    assert "Friction at the pivot is ignored." in pinned
    assert "Friction" not in desc
    out = youtube.write_description(v, None)
    assert [p.name for p in out] == ["description.txt", "pinned-comment.txt"]
    assert out[0] == place(v).dir / "description.txt" and out[0].read_text(encoding="utf-8") == desc


def test_description_per_language(ev_ws):
    v = lever_video(ev_ws, languages=("en", "pt-BR"))
    write_timeline(v, [("Empurrar", 0, 300, words("A alavanca ajuda.")), ("Pivô", 300, 300, words("O pivô.")),
                       ("Carga", 600, 300, words("A carga."))], lang="pt-BR")
    (v.dir / "youtube.md").write_text(YOUTUBE_MD + "\n## pt-BR\n\n### Title options\n- Como uma alavanca funciona\n\n"
                                      "### Description\nA alavanca multiplica a força.\n\n"
                                      "### Notes on simplifications\n- A alavanca é rígida.\n", encoding="utf-8")
    desc, pinned = youtube.description(v, "pt-BR")
    assert desc.startswith("A alavanca multiplica") and "0:10 Pivô" in desc
    assert "A alavanca é rígida." in pinned and "Friction" not in pinned
    out = youtube.write_description(v, "pt-BR")
    assert [p.name for p in out] == ["description.txt", "pinned-comment.txt"]
    assert out[0].parent == place(v, "pt-BR").dir and out[0].parent.name.endswith("_pt-BR_voice")


def test_description_refuses_before_writing(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "youtube.md").write_text(YOUTUBE_MD.replace("A lever turns", "A <lever> turns"), encoding="utf-8")
    with pytest.raises(EVError, match="< or >"):
        youtube.write_description(v, None)
    assert not place(v).description.exists()


def test_description_needs_youtube_md_sections(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "youtube.md").unlink()  # `new` copies the template's
    with pytest.raises(EVError, match="youtube.md"):
        youtube.description(v, None)
    (v.dir / "youtube.md").write_text("# YouTube\n\n## Title options\n- A\n", encoding="utf-8")
    with pytest.raises(EVError, match="## Description"):
        youtube.description(v, None)


def test_source_ids_list_sources_md(ev_ws):
    v = lever_video(ev_ws)
    assert youtube.source_ids(v) == ["S1", "S2"]


def test_description_fails_when_a_note_cites_an_unlisted_source(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "youtube.md").write_text(YOUTUBE_MD.replace("is ignored.", "is ignored [S9]."), encoding="utf-8")
    with pytest.raises(EVError, match="S9 is in the pinned comment but not in sources.md"):
        youtube.description(v, None)


def test_corrupt_credits_raise_and_missing_is_fine(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "youtube.md").write_text(YOUTUBE_MD, encoding="utf-8")
    youtube.description(v, None)  # no credits.json: fine
    (v.source / "credits.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(EVError, match="credits.json"):
        youtube.description(v, None)
    (v.source / "credits.json").write_text('{"file": "x"}', encoding="utf-8")
    with pytest.raises(EVError, match="credits.json.*list"):
        youtube.description(v, None)
    (v.source / "credits.json").write_text('["x"]', encoding="utf-8")
    with pytest.raises(EVError, match="credits.json"):
        youtube.description(v, None)


def test_limits_reject_chapters_out_of_order():
    with pytest.raises(EVError, match="ascending"):
        youtube.check_limits(**good(chapters=[(0, "A"), (40, "B"), (20, "C")]))
    with pytest.raises(EVError, match="ascending"):
        youtube.check_limits(**good(chapters=[(0, "A"), (20, "B"), (20, "C")], total=60))


def test_film_frames_with_a_stub_ffmpeg(ev_ws, monkeypatch):
    v = lever_video(ev_ws, film=False)
    with pytest.raises(EVError, match="render the film first"):
        youtube.film_frames(v, None, [12])
    film = films.new_place(v, "en").film()
    film.parent.mkdir(parents=True, exist_ok=True)
    film.write_bytes(b"x")
    calls = []

    def fake_run(cmd, what):
        calls.append(cmd)
        open(cmd[-1], "wb").write(b"png")

    monkeypatch.setattr(youtube.finish, "_ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(youtube.finish, "_run", fake_run)
    assert youtube.film_frames(v, None, [12, 7.5]) == ["images/thumb-frame-12.png", "images/thumb-frame-7.5.png"]
    assert (v.source / "images" / "thumb-frame-7.5.png").is_file()
    assert calls[0][calls[0].index("-ss") + 1] == "12" and str(film) in calls[0]


def test_template_placeholders_are_refused(ev_ws):
    v = lever_video(ev_ws)  # the template's youtube.md, as `new` copied it
    with pytest.raises(EVError, match="placeholder"):
        youtube.description(v, None)
    for line in youtube.PLACEHOLDERS:
        assert line in (youtube.TEMPLATE / "youtube.md").read_text(encoding="utf-8")
    (v.dir / "youtube.md").write_text(YOUTUBE_MD.replace("- Friction at the pivot is ignored.",
                                                         "- " + youtube.PLACEHOLDERS[1]), encoding="utf-8")
    with pytest.raises(EVError, match="placeholder"):
        youtube.description(v, None)


def test_template_youtube_md_parses():
    from explainer.video import TEMPLATE
    sections = youtube.parse_youtube_md((TEMPLATE / "youtube.md").read_text(encoding="utf-8"), "en", "en")
    assert sections["title options"] and sections["description"].strip()


# ---- the page ---------------------------------------------------------------------------------------------------

def test_page_lists_files(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "youtube.md").write_text(YOUTUBE_MD, encoding="utf-8")
    out = place(v).dir
    youtube.write_captions(v, None)
    youtube.write_description(v, None)
    (out / "thumbnail.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (out / "youtube").mkdir()
    (out / "youtube" / "thumbnail.320.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (out / "youtube" / films.KEYS_FILE).write_text("thumbnail.jpg\tmain\n", encoding="utf-8")
    (out / "description.txt").write_text("Text with <script>alert(1)</script> & more", encoding="utf-8")
    page = youtube.page(v)
    assert page == out / "youtube" / "index.html"
    html = page.read_text(encoding="utf-8")
    for name in ("description.txt", "pinned-comment.txt", 'href="../captions.srt"', "captions.vtt",
                 'src="../thumbnail.jpg"', 'src="thumbnail.320.jpg"', "thumbnail.jpg (main)", out.name):
        assert name in html, name
    assert "Copy" in html and "navigator.clipboard" in html and "execCommand" in html
    assert "How a lever works" in html                            # the title options
    assert "<script>alert" not in html and "&lt;script&gt;alert(1)" in html
    assert not re.search(r"(?:src|href)=\"(?:https?:)?//", html)  # offline: nothing from outside the folder
    assert not re.search(r"<script[^>]+src=", html)


def test_page_needs_something_to_show(ev_ws):
    v = lever_video(ev_ws)
    with pytest.raises(EVError, match="nothing in"):
        youtube.page(v)
    (place(v).film()).unlink()
    with pytest.raises(EVError, match=r"no video\.mp4 for en"):
        youtube.page(v)


# ---- thumbnails -------------------------------------------------------------------------------------------------

def test_finish_thumb_makes_a_jpg_under_2mb_and_previews(ev_ws, tmp_path):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("ffmpeg not installed")
    png = tmp_path / "in.png"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=1",
                    "-frames:v", "1", str(png)], check=True)
    out = tmp_path / "film"
    files = youtube.finish_thumb(png, out / "thumbnail.jpg", [out / "youtube" / "thumbnail.320.jpg",
                                                             out / "youtube" / "thumbnail.168.jpg"])
    assert [f.relative_to(out).as_posix() for f in files] == ["thumbnail.jpg", "youtube/thumbnail.320.jpg",
                                                              "youtube/thumbnail.168.jpg"]
    sizes = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                            str(files[0])], capture_output=True, text=True, encoding="utf-8").stdout.strip()
    assert sizes == "1280,720"
    assert files[0].stat().st_size < 2_000_000
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width", "-of", "csv=p=0",
                            str(files[2])], capture_output=True, text=True, encoding="utf-8").stdout.strip()
    assert probe == "168"


def test_cli_youtube_registered(run_ev):
    r = run_ev("youtube", "--help")
    assert r.returncode == 0 and "captions" in r.stdout and "thumbs" in r.stdout


@pytest.mark.engine
def test_thumbs_render_through_the_engine(ev_ws, engine_env):
    """Needs the installed engine: `uv run pytest -q -m engine tests/explainer-videos/test_ev_youtube.py`."""
    from PIL import Image
    v = lever_video(ev_ws)
    files = youtube.thumbs(v, None)
    assert [f.relative_to(place(v).dir).as_posix() for f in files] == [
        "thumbnail.jpg", "youtube/thumbnail.320.jpg", "youtube/thumbnail.168.jpg"]
    with Image.open(files[0]) as im:
        assert im.size == (1280, 720) and im.format == "JPEG"
        assert im.convert("RGB").getpixel((640, 360)) != (0, 0, 0)  # the theme's background, not an empty frame
    assert files[0].stat().st_size < 2_000_000
    with Image.open(files[2]) as im:
        assert im.size[0] == 168


# ---- the deferred minors ------------------------------------------------------------------------------------------

def test_each_title_is_a_bullet_line(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "youtube.md").write_text(YOUTUBE_MD.replace("- How a lever works\n- Why a long handle helps",
                                                         "How a lever works, or why a long handle helps"),
                                      encoding="utf-8")
    with pytest.raises(EVError, match="Title options.*no `- ` line"):
        youtube.description(v, None)


def test_a_heading_that_is_not_one_of_the_videos_languages_is_an_ordinary_section(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "youtube.md").write_text(YOUTUBE_MD.replace("## Description", "## FAQ\nAsked often.\n\n## Description"),
                                      encoding="utf-8")
    sections = youtube.parse_youtube_md((v.dir / "youtube.md").read_text(encoding="utf-8"), "en", "en", ["en"])
    assert sections["faq"] == "Asked often." and sections["description"].startswith("A lever turns")
    md = YOUTUBE_MD + "\n## FAQ\n- not a title\n\n## pt-BR\n### Title options\n- Alavanca\n### Description\nTexto.\n"
    assert youtube.parse_youtube_md(md, "en", "en", ["en", "pt-BR"])["faq"] == "- not a title"
    assert youtube.parse_youtube_md(md, "pt-BR", "en", ["en", "pt-BR"])["title options"] == "- Alavanca"


def test_a_citation_ending_in_a_full_stop_gets_no_second_one(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "sources.md").write_text(
        "# Sources\n\n- **[S1]** A. Writer, How levers work, 2001 ed. — Read: chapter 1. Supports: \"a lever\".\n"
        "- **[S2]** B. Author, Why does torque add up? https://example.org/torque — Read: all. Supports: \"torque\".\n",
        encoding="utf-8")
    (v.dir / "youtube.md").write_text(YOUTUBE_MD, encoding="utf-8")
    _, pinned = youtube.description(v, None)
    assert ".." not in pinned and "[S1] A. Writer, How levers work, 2001 ed.\n" in pinned
    assert "[S2] B. Author, Why does torque add up? https://example.org/torque\n" in pinned


def test_no_pinned_file_when_there_is_nothing_to_pin(ev_ws):
    v = lever_video(ev_ws)
    (v.dir / "sources.md").write_text("# Sources\n", encoding="utf-8")
    (v.dir / "youtube.md").write_text(YOUTUBE_MD.split("## Notes on simplifications")[0], encoding="utf-8")
    out = place(v).dir
    (out / "pinned-comment.txt").write_text("an old comment\n", encoding="utf-8")
    assert [p.name for p in youtube.write_description(v, None)] == ["description.txt"]
    assert not (out / "pinned-comment.txt").exists()


@pytest.mark.skipif(not hasattr(__import__("os"), "umask") or __import__("sys").platform == "win32", reason="POSIX modes")
def test_package_files_get_the_usual_file_mode(ev_ws):
    import os
    v = lever_video(ev_ws)
    old = os.umask(0o022)
    try:
        f = youtube.write_captions(v, None)[0]
    finally:
        os.umask(old)
    assert f.stat().st_mode & 0o777 == 0o644


def _png(tmp_path, size):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("ffmpeg not installed")
    png = tmp_path / f"in-{size}.png"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=1",
                    "-frames:v", "1", str(png)], check=True)
    return png


def test_a_thumbnail_that_is_not_16_9_is_refused_not_stretched(ev_ws, tmp_path):
    out = tmp_path / "film"
    with pytest.raises(EVError, match="1080x1080.*16:9"):
        youtube.finish_thumb(_png(tmp_path, "1080x1080"), out / "thumbnail.jpg", [out / "thumbnail.320.jpg"])
    assert not out.exists()


def test_an_oversized_thumbnail_is_not_left_behind(ev_ws, tmp_path, monkeypatch):
    out = tmp_path / "film"
    monkeypatch.setattr(youtube, "THUMB_BYTES", 10)
    with pytest.raises(EVError, match="over 2 MB"):
        youtube.finish_thumb(_png(tmp_path, "1920x1080"), out / "thumbnail.jpg", [out / "thumbnail.320.jpg"])
    assert not list(out.glob("thumbnail*"))


def _fake_thumbs(monkeypatch, png, keys=("main",)):
    """The engine's thumbs tool: copies `png` to <key>.png for each key and writes order.txt."""
    import contextlib

    @contextlib.contextmanager
    def session(video, code):
        yield None, None, {}
    monkeypatch.setattr(youtube, "engine_session", session)
    monkeypatch.setattr(youtube.engine, "tool", lambda rt, name: ["tsx"])

    def render(cmd, rt, env):
        work = Path(cmd[cmd.index("--out") + 1])
        work.mkdir(parents=True, exist_ok=True)
        for old in work.glob("*.png"):
            old.unlink()
        for k in keys:
            shutil.copy(png, work / f"{k}.png")
        (work / "order.txt").write_text("\n".join(keys) + "\n", encoding="utf-8")
        return 0
    monkeypatch.setattr(youtube.engine, "run_node", render)


def test_thumbs_are_lettered_in_thumbs_tsx_order_and_the_previous_round_moves_aside(ev_ws, tmp_path, monkeypatch):
    v = lever_video(ev_ws, languages=("en", "pt-BR"))
    out, pt = place(v).dir, place(v, "pt-BR").dir
    (out / "youtube").mkdir()
    for name in ("thumbnail.jpg", "youtube/thumbnail.320.jpg", "thumbnail-b.jpg", "thumbnail-c.jpg"):
        (out / name).write_bytes(b"old")
    (out / "youtube" / films.KEYS_FILE).write_text("thumbnail.jpg\told\nthumbnail-b.jpg\tzeta\n"
                                                   "thumbnail-c.jpg\tmain\n", encoding="utf-8")
    (pt / "thumbnail.jpg").write_bytes(b"pt")
    _fake_thumbs(monkeypatch, _png(tmp_path, "1920x1080"), keys=("zeta", "main"))  # zeta first: not by name
    files = youtube.thumbs(v, None)
    assert [f.relative_to(out).as_posix() for f in files] == [
        "thumbnail.jpg", "youtube/thumbnail.320.jpg", "youtube/thumbnail.168.jpg",
        "thumbnail-b.jpg", "youtube/thumbnail-b.320.jpg", "youtube/thumbnail-b.168.jpg"]
    assert (out / "thumbnail.jpg").read_bytes() != b"old"
    assert sorted(p.name for p in (out / "youtube" / "earlier-thumbs").iterdir()) == [
        "thumb-main.jpg", "thumb-old.320.jpg", "thumb-old.jpg", "thumb-zeta.jpg"]
    assert not (out / "thumbnail-c.jpg").exists() and (pt / "thumbnail.jpg").read_bytes() == b"pt"
    assert (out / "youtube" / films.KEYS_FILE).read_text(encoding="utf-8") == "thumbnail.jpg\tzeta\nthumbnail-b.jpg\tmain\n"
    html = youtube.page(v).read_text(encoding="utf-8")
    assert "thumbnail.jpg (zeta)" in html and "thumb-old" not in html
    assert html.index("thumbnail.jpg (zeta)") < html.index("thumbnail-b.jpg (main)")


def test_thumbs_of_a_flat_video_keep_their_names_and_move_only_stale_ones_aside(ev_ws, tmp_path, monkeypatch):
    v = lever_video(ev_ws, languages=("en", "pt-BR"), film=False)
    out = v.results / "youtube"
    out.mkdir(parents=True)
    (v.results / "sky.mp4").write_bytes(b"a 0.1.x film")
    for name in ("thumb-old.jpg", "thumb-old.320.jpg", "thumb-old.168.jpg", "thumb-old.pt-BR.jpg", "thumb-main.jpg"):
        (out / name).write_bytes(b"old")
    _fake_thumbs(monkeypatch, _png(tmp_path, "1920x1080"))
    youtube.thumbs(v, None)
    assert sorted(p.name for p in out.iterdir()) == ["earlier-thumbs", "thumb-main.168.jpg", "thumb-main.320.jpg",
                                                     "thumb-main.jpg", "thumb-old.pt-BR.jpg"]
    assert sorted(p.name for p in (out / "earlier-thumbs").iterdir()) == ["thumb-old.168.jpg", "thumb-old.320.jpg",
                                                                          "thumb-old.jpg"]
    assert "thumb-old.jpg" not in youtube.page(v).read_text(encoding="utf-8")


def test_frame_is_refused_for_steps_that_do_not_use_it(ev_ws, run_ev):
    lever_video(ev_ws)
    r = run_ev("youtube", "sky", "captions", "--frame", "12")
    assert r.returncode != 0 and "--frame" in r.stderr and "thumbs" in r.stderr
