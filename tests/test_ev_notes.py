import base64
import io
import json
import os
import subprocess
import threading
import urllib.error
import urllib.request

import pytest

from explainer import notes
from explainer.cli import main
from explainer.errors import EVError
from test_ev_timeline import script_of, video

FPS = 10
STEP = 12   # each frame's grey level is N * STEP, so a grabbed frame says which one it is


def numbered_video(path, seconds=2.0):
    """A VP9 video whose frame N is a flat grey of level N * STEP (plays in the test browser, unlike H.264)."""
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"color=c=black:s=160x90:r={FPS}:d={seconds}", "-f", "lavfi", "-i",
                    f"sine=frequency=330:duration={seconds}",
                    "-vf", f"geq=lum='N*{STEP}':cb=128:cr=128", "-c:v", "libvpx-vp9", "-crf", "4", "-b:v", "0",
                    "-g", "5", "-pix_fmt", "yuv420p", "-c:a", "libopus", "-shortest", str(path)], check=True)
    return path


def level(n):
    return max(0.0, (n * STEP - 16) * 255 / 219)


def grey(png_bytes):
    from PIL import Image, ImageStat
    return ImageStat.Stat(Image.open(io.BytesIO(png_bytes)).convert("L")).mean[0]


def write_timeline(v, lang=None, fps=FPS):
    scenes = [{"id": 1, "title": "The street", "start": 0, "dur": 8},
              {"id": 2, "title": "The roof", "start": 8, "dur": 6},
              {"id": 3, "title": "The sky", "start": 14, "dur": 6}]
    v.timeline_path(lang).write_text(json.dumps({"lang": lang or v.primary, "fps": fps, "total": 20, "scenes": scenes}),
                                     encoding="utf-8")


def make_video(ev_ws, languages=("en",)):
    v = video(ev_ws, script_of(("The street", ["One."]), ("The roof", ["Two."]), ("The sky", ["Three."])),
              languages)
    write_timeline(v)
    return v


# --- the scenes and the film ------------------------------------------------------------------------------------

def test_scenes_from_timeline(ev_ws):
    v = make_video(ev_ws)
    secs = notes.scenes_from_timeline(v, None, 2.0)
    assert [(s["id"], s["title"], s["from"], s["to"]) for s in secs] == [
        (1, "The street", 0.0, 0.8), (2, "The roof", 0.8, 1.4), (3, "The sky", 1.4, 2.0)]
    # a film shorter than the timeline shows only the scenes it reaches, the last one cut short
    short = notes.scenes_from_timeline(v, None, 1.0)
    assert [(s["id"], s["to"]) for s in short] == [(1, 0.8), (2, 1.0)]
    v.timeline_path(None).unlink()
    with pytest.raises(EVError, match=r"no timeline\.json yet: run `timeline sky`"):
        notes.scenes_from_timeline(v, None, 2.0)


def test_newest_film_by_mtime_and_variants(ev_ws):
    v = make_video(ev_ws, ("en", "pt-BR"))
    v.results.mkdir(parents=True, exist_ok=True)
    with pytest.raises(EVError, match="no film of sky yet"):
        notes.pick_film(v, None, None)
    files = {n: v.results / n for n in ("sky.mp4", "sky.music.mp4", "sky-alt.mp4", "sky.pt-BR.mp4", "sky.pt-BR.music.mp4")}
    for i, f in enumerate(files.values()):
        f.write_bytes(b"x")
        os.utime(f, (1000 + i, 1000 + i))
    assert notes.pick_film(v, None, None).name == "sky-alt.mp4"          # newest of the primary language's
    os.utime(files["sky.music.mp4"], (5000, 5000))
    assert notes.pick_film(v, None, None).name == "sky.music.mp4"
    assert notes.pick_film(v, "pt-BR", None).name == "sky.pt-BR.music.mp4"  # never the other language's
    given = ev_ws.root / "mine.mp4"
    given.write_bytes(b"x")
    assert notes.pick_film(v, None, given) == given.resolve()
    with pytest.raises(EVError, match="does not exist"):
        notes.pick_film(v, None, ev_ws.root / "nope.mp4")


def test_rough_cuts_belong_to_their_own_language_and_parts_are_never_shown(ev_ws):
    v = make_video(ev_ws, ("en", "pt-BR"))
    v.results.mkdir(parents=True, exist_ok=True)
    with pytest.raises(EVError, match=r"run `render sky final --lang pt-BR`, or pass"):
        notes.pick_film(v, "pt-BR", None)
    for i, name in enumerate(("sky.mp4", "sky.rough.mp4", "sky.pt-BR.rough.mp4", "sky.pt-BR.part.mp4", "sky.part.mp4",
                              "sky.music.part.mp4")):
        (v.results / name).write_bytes(b"x")
        os.utime(v.results / name, (1000 + i, 1000 + i))
    assert notes.pick_film(v, None, None).name == "sky.rough.mp4"  # never the other language's rough cut
    assert notes.pick_film(v, "pt-BR", None).name == "sky.pt-BR.rough.mp4"
    os.utime(v.results / "sky.mp4", (9000, 9000))
    assert notes.pick_film(v, None, None).name == "sky.mp4"


# --- the notes ---------------------------------------------------------------------------------------------------

SECS = [{"id": 1, "title": "The street", "from": 0.0, "to": 0.8}, {"id": 2, "title": "The roof", "from": 0.8, "to": 2.0}]


def test_notes_are_numbered_placed_in_their_scene_and_numbers_are_not_reused(tmp_path):
    store = notes.Notes(tmp_path / "notes")
    src = {"file": tmp_path / "sky.mp4", "label": "sky", "key": "k1"}
    a = store.add({"frame": 12, "text": " the roof is too dark "}, src, FPS, SECS)
    b = store.add({"frame": 3, "text": "", "drawing": [{"tool": "pen", "points": [[1, 2]]}]}, src, FPS, SECS)
    assert (a["id"], a["section"], a["time"], a["text"], a["render"]) == ("n1", 2, 1.2, "the roof is too dark", "sky")
    assert b["id"] == "n2" and b["section"] == 1
    with pytest.raises(EVError, match="needs words or a drawing"):
        store.add({"frame": 1, "text": "  "}, src, FPS, SECS)
    store.edit("n1", "far too dark")
    store.delete("n2")
    c = store.add({"frame": 5, "text": "later"}, src, FPS, SECS)
    assert c["id"] == "n3"
    with pytest.raises(EVError, match="no note"):
        store.delete("../notes")
    assert [x["text"] for x in store.all()] == ["far too dark", "later"]


def test_a_frame_image_must_be_a_jpeg_data_url(tmp_path):
    store = notes.Notes(tmp_path / "notes")
    src = {"file": tmp_path / "d.mp4", "label": "d", "key": "k"}
    with pytest.raises(EVError, match="JPEG data URL"):
        store.add({"frame": 1, "text": "x", "drawing": [{}], "marked": "data:text/html;base64,PGI+"}, src, FPS, SECS)


def test_deleting_a_note_removes_only_its_own_frames(tmp_path):
    store = notes.Notes(tmp_path / "notes")
    src = {"file": tmp_path / "d.mp4", "label": "d", "key": "k"}
    note = store.add({"frame": 1, "text": "x"}, src, FPS, SECS)
    (store.folder / "frames").mkdir(parents=True)
    (store.folder / "frames" / "n1.jpg").write_bytes(b"frame")
    outside = tmp_path / "keep.txt"
    outside.write_text("mine", encoding="utf-8")
    data = json.loads(store.file.read_text(encoding="utf-8"))
    data["notes"][0]["marked"] = "../../keep.txt"          # a hand-edited notes.json
    store.file.write_text(json.dumps(data), encoding="utf-8")
    store.delete(note["id"])
    assert outside.is_file() and not (store.folder / "frames" / "n1.jpg").exists() and store.all() == []


# --- the server --------------------------------------------------------------------------------------------------

@pytest.fixture
def notes_server(ev_ws, tmp_path):
    v = make_video(ev_ws)
    film = numbered_video(tmp_path / "sky.webm")
    app = notes.NotesPage(v, None, film, log=lambda *_: None)
    server = notes.make_server(app, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}", app, v
    server.shutdown()
    server.server_close()


def get(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=30) as r:
        return r.status, dict(r.headers), r.read()


def post(url, payload, headers=None):
    origin = url.split("/api/")[0]
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Origin": origin, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def test_state_carries_scenes_filmstrip_and_posters(notes_server):
    url, app, v = notes_server
    status, _, body = get(url + "/api/state")
    state = json.loads(body)
    assert status == 200 and state["render"] == "sky" and state["fps"] == FPS
    assert [(s["id"], s["title"], s["from"]) for s in state["sections"]] == [(1, "The street", 0.0), (2, "The roof", 0.8),
                                                                              (3, "The sky", 1.4)]
    assert len(state["thumbs"]) == 2 and state["thumbs"][1]["t"] == 1.0
    assert get(url + "/" + state["posters"][0])[0] == 200 and get(url + "/" + state["thumbs"][0]["src"])[0] == 200
    assert str(v.work) in str(app.build)               # posters and filmstrip live in the work folder
    assert b"notes" in get(url + "/")[2]


def test_range_request(notes_server):
    url, app, _ = notes_server
    status, headers, body = get(url + f"/video?r={app.source['key']}", {"Range": "bytes=10-19"})
    size = app.source["file"].stat().st_size
    assert status == 206 and len(body) == 10 and headers["Content-Range"] == f"bytes 10-19/{size}"
    assert body == app.source["file"].read_bytes()[10:20]


@pytest.mark.parametrize("n", [2, 7, 13])
def test_a_grabbed_frame_is_exactly_that_frame(notes_server, n):
    url, app, _ = notes_server
    status, headers, body = get(url + f"/frame?n={n}&r={app.source['key']}")
    assert status == 200 and headers["Content-Type"] == "image/png"
    assert grey(body) == pytest.approx(level(n), abs=4)


def test_rejects_foreign_host(notes_server):
    url, _, _ = notes_server
    with pytest.raises(urllib.error.HTTPError) as e:
        get(url + "/api/state", {"Host": "evil.example"})
    assert e.value.code == 403
    req = urllib.request.Request(url + "/api/notes", data=b'{"action":"add","frame":1,"text":"x"}', method="POST",
                                 headers={"Content-Type": "application/json", "Origin": "http://evil.example"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=10)
    assert e.value.code == 403


def test_the_server_listens_on_this_computer_only_and_defaults_to_8656(notes_server):
    _, app, _ = notes_server
    server = notes.make_server(app, port=0)
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()
    assert notes.PORT == 8656


def test_post_note_saves_frame_and_json(notes_server):
    url, app, v = notes_server
    from PIL import Image, ImageStat
    buf = io.BytesIO()
    Image.new("RGB", (160, 90), (255, 0, 0)).save(buf, "JPEG")
    marked = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    status, data = post(url + "/api/notes", {"action": "add", "frame": 9, "text": "the roof flickers here",
                                             "drawing": [{"tool": "circle", "colour": "#ff4d4d",
                                                          "points": [[100, 100], [300, 300]]}], "marked": marked})
    assert status == 200
    note = data["note"]
    assert (note["section"], note["time"], note["frame"]) == (2, 0.9, 9)
    folder = v.dir / "notes"
    assert app.notes.folder == folder and (folder / "notes.json").is_file()
    assert note["image"] == "frames/n1.jpg" and (folder / "frames" / "n1.jpg").is_file()
    assert ImageStat.Stat(Image.open(folder / note["image"]).convert("L")).mean[0] == pytest.approx(level(9), abs=5)
    assert (folder / note["marked"]).read_bytes() == buf.getvalue()
    assert get(url + "/notes/" + note["marked"])[0] == 200
    assert notes.read_notes(v)[0]["text"] == "the roof flickers here"
    status, data = post(url + "/api/notes", {"action": "edit", "id": note["id"], "text": "it flickers"})
    assert status == 200 and data["notes"][0]["text"] == "it flickers"
    status, data = post(url + "/api/notes", {"action": "delete", "id": note["id"]})
    assert status == 200 and data["notes"] == [] and not (folder / note["image"]).exists()
    assert post(url + "/api/notes", {"action": "nope"})[0] == 400


def test_a_page_opened_on_another_film_cannot_change_notes(notes_server):
    url, _, _ = notes_server
    status, data = post(url + "/api/notes", {"action": "add", "frame": 1, "text": "x", "page": "0123456789ab"})
    assert status == 400 and "reload" in data["error"]


# --- the command -------------------------------------------------------------------------------------------------

def test_notes_cli_lists(ev_ws, monkeypatch, capsys):
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    v = make_video(ev_ws)
    assert main(["notes", "sky"]) == 0
    assert "no notes yet" in capsys.readouterr().out
    store = notes.Notes(v.dir / "notes")
    src = {"file": v.results / "sky.mp4", "label": "sky", "key": "k"}
    store.add({"frame": 12, "text": "the roof is too dark"}, src, FPS, notes.scenes_from_timeline(v, None, 2.0))
    assert main(["notes", "sky"]) == 0
    out = capsys.readouterr().out
    assert "n1 · scene 2 The roof · 0:01.2 · frame 12 of sky" in out and '"the roof is too dark"' in out
    assert main(["notes", "sky", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["notes"][0]["id"] == "n1"
    assert [n["id"] for n in notes.read_notes(v)] == ["n1"]


def test_notes_cli_serve_needs_a_film(ev_ws, monkeypatch, capsys):
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    make_video(ev_ws)
    assert main(["notes", "sky", "serve", "--port", "0"]) == 2
    assert "no film of sky yet" in capsys.readouterr().err


# --- the page ----------------------------------------------------------------------------------------------------

def test_the_page_loads_lists_the_scenes_and_saves_a_note(notes_server, browser_ok):
    from playwright.sync_api import sync_playwright
    url, app, _ = notes_server
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        # A loaded machine: the browser presents a sought frame late. A note saved before it is shown still belongs
        # to the scene that was opened (it once landed in the scene before, when the save beat the frame).
        page.add_init_script("""(() => {
            const real = HTMLVideoElement.prototype.requestVideoFrameCallback;
            if (real) HTMLVideoElement.prototype.requestVideoFrameCallback = function (cb) {
                return real.call(this, (now, meta) => setTimeout(() => cb(now, meta), 1500));
            };
        })();""")
        page.goto(url + "/")
        page.evaluate("notesPage.ready")
        assert page.locator(".card").count() == 3
        assert "The roof" in page.locator(".card").nth(1).inner_text()
        page.locator(".card").nth(1).get_by_text("Open").click()
        page.wait_for_selector("#detail:not([hidden])")
        page.fill("#text", "too dark")
        page.click("#save")
        page.wait_for_function("notesPage.D.notes.length === 1", timeout=8000)
        note = app.notes.all()[0]
        assert (note["text"], note["section"]) == ("too dark", 2)
        assert note["frame"] == int(app.sections[1]["from"] * app.facts["fps"] + 1e-6)  # the scene's first frame
        assert errors == []
        browser.close()


# --- the review's findings --------------------------------------------------------------------------------------

def test_a_stored_note_with_markup_in_its_numbers_is_coerced_or_dropped(notes_server):
    url, app, v = notes_server
    key = app.source["key"]
    evil = {"id": "n1", "n": 1, "section": 1, "title": "t", "time": "<b>x</b>", "frame": "<img src=x onerror=alert(1)>",
            "text": "ok", "drawing": [], "render": "sky", "key": key}
    bad_id = {**evil, "id": "<i>", "n": 2}
    (v.dir / "notes").mkdir(exist_ok=True)
    (v.dir / "notes" / "notes.json").write_text(json.dumps({"notes": [evil, bad_id], "next": 3}), encoding="utf-8")
    state = json.loads(get(url + "/api/state")[2])
    assert [n["id"] for n in state["notes"]] == ["n1"]            # the note with a made-up id is dropped
    assert state["notes"][0]["frame"] == 0 and isinstance(state["notes"][0]["time"], (int, float))


def test_the_page_inserts_no_element_from_a_stored_frame(notes_server, browser_ok):
    from playwright.sync_api import sync_playwright
    url, app, v = notes_server
    other = {"id": "n1", "n": 1, "section": 1, "title": "<u>t</u>", "time": 1, "frame": "<img id=pwn src=x>",
             "text": "<b id=pwn2>x</b>", "drawing": [], "render": "old", "key": "otherfilm"}
    (v.dir / "notes").mkdir(exist_ok=True)
    (v.dir / "notes" / "notes.json").write_text(json.dumps({"notes": [{**other, "key": app.source["key"]},
                                                                      {**other, "id": "n2", "n": 2}], "next": 3}),
                                                encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url + "/")
        page.evaluate("notesPage.ready")
        page.click("#notesBtn")
        page.locator("#drawer details summary").click()
        assert page.locator("#pwn, #pwn2").count() == 0
        browser.close()


def test_frame_and_video_need_the_film_key_and_cross_site_requests_do_nothing(notes_server):
    url, app, _ = notes_server
    for path in ("/frame?n=3", "/video"):
        with pytest.raises(urllib.error.HTTPError) as e:
            get(url + path)
        assert e.value.code in (400, 409)
    key = app.source["key"]
    assert get(url + f"/frame?n=3&r={key}")[0] == 200
    for site in ("cross-site", "same-site"):
        with pytest.raises(urllib.error.HTTPError) as e:
            get(url + f"/frame?n=4&r={key}", {"Sec-Fetch-Site": site})
        assert e.value.code == 403
        assert not (app.build / app.assets["key"] / "frames" / "4.png").exists()
    assert get(url + "/api/state", {"Sec-Fetch-Site": "same-origin"})[0] == 200
    assert get(url + "/", {"Sec-Fetch-Site": "none"})[0] == 200


def test_the_frame_cache_is_capped(notes_server, monkeypatch):
    _, app, _ = notes_server
    monkeypatch.setattr(notes, "FRAME_CACHE", 2)
    for n in (1, 2, 3, 4, 5):
        app.frame(n)
    assert len(list((app.build / app.assets["key"] / "frames").glob("*.png"))) <= 2


def test_post_origin_must_be_this_server_s_own_port_and_present(notes_server):
    url, _, _ = notes_server
    port = url.rsplit(":", 1)[1]
    body = b'{"action":"add","frame":1,"text":"x"}'
    for origin in (f"http://127.0.0.1:{int(port) + 1}", "http://localhost:1", None):
        headers = {"Content-Type": "application/json", **({"Origin": origin} if origin else {})}
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(url + "/api/notes", data=body, method="POST",
                                                          headers=headers), timeout=10)
        assert e.value.code == 403
    assert post(url + "/api/notes", {"action": "add", "frame": 1, "text": "x"},
                {"Origin": f"http://localhost:{port}"})[0] == 200


# --- the deferred minors --------------------------------------------------------------------------------------------

def _raw_post(url, length, body=b"{}"):
    import http.client
    host, port = url.removeprefix("http://").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=5)
    conn.putrequest("POST", "/api/notes")
    conn.putheader("Origin", url)
    conn.putheader("Content-Type", "application/json")
    conn.putheader("Content-Length", length)
    conn.endheaders()
    conn.send(body)
    r = conn.getresponse()
    status = r.status
    conn.close()
    return status


@pytest.mark.parametrize("length", ["abc", "-5"])
def test_a_bad_content_length_is_refused_at_once(notes_server, length):
    url, _, _ = notes_server
    assert _raw_post(url, length) == 400  # never a dropped connection, never a read that waits for the end


def test_a_backwards_range_serves_the_whole_file(notes_server):
    url, app, _ = notes_server
    status, headers, body = get(url + f"/video?r={app.source['key']}", {"Range": "bytes=50-10"})
    assert status == 200 and body == app.source["file"].read_bytes()
    assert notes._range_of("bytes=50-10", 100) is None and notes._range_of("bytes=10-19", 100) == (10, 19)


def test_a_post_with_a_foreign_host_is_refused(notes_server):
    url, _, v = notes_server
    req = urllib.request.Request(url + "/api/notes", data=b'{"action":"add","frame":1,"text":"x"}', method="POST",
                                 headers={"Content-Type": "application/json", "Origin": url, "Host": "evil.example"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=10)
    assert e.value.code == 403 and not (v.dir / "notes" / "notes.json").exists()


@pytest.mark.parametrize("path", ["/notes/../video.yaml", "/notes/frames/../../video.yaml", "/notes/notes.json",
                                  "/a/../../video.yaml", "/notes/frames/n1.jpg/..%2F..%2Fnotes.json"])
def test_paths_out_of_the_notes_and_filmstrip_are_not_served(notes_server, path):
    url, _, _ = notes_server
    import http.client
    host, port = url.removeprefix("http://").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=5)
    conn.request("GET", path)  # sent as written: urllib would tidy the dots away
    assert conn.getresponse().status == 404
    conn.close()


def test_a_note_on_another_film_cannot_be_edited_or_deleted(notes_server):
    url, app, v = notes_server
    old = {"id": "n1", "n": 1, "section": 1, "title": "t", "time": 0.1, "frame": 1, "text": "keep me", "drawing": [],
           "render": "old", "render_file": "old.mp4", "key": "otherfilm"}
    (v.dir / "notes").mkdir(exist_ok=True)
    (v.dir / "notes" / "notes.json").write_text(json.dumps({"notes": [old], "next": 2}), encoding="utf-8")
    for action in ({"action": "edit", "id": "n1", "text": "changed"}, {"action": "delete", "id": "n1"}):
        status, data = post(url + "/api/notes", action)
        assert status == 400 and "can be read here, not changed" in data["error"]
    assert notes.read_notes(v)[0]["text"] == "keep me"


def test_a_bad_marked_image_leaves_no_frame_behind(tmp_path):
    store = notes.Notes(tmp_path / "notes")
    src = {"file": tmp_path / "d.mp4", "label": "d", "key": "k"}
    grabbed = []

    def grab(n):
        grabbed.append(n)
        return tmp_path / "never.png"
    with pytest.raises(EVError, match="JPEG data URL"):
        store.add({"frame": 1, "text": "x", "marked": "data:image/jpeg;base64,***"}, src, FPS, SECS, grab=grab)
    assert grabbed == [] and not (store.folder / "frames").exists() and store.all() == []


@pytest.mark.parametrize("drawing", [{"tool": "pen"}, "a circle", 7])
def test_a_drawing_must_be_a_list(tmp_path, drawing):
    store = notes.Notes(tmp_path / "notes")
    with pytest.raises(EVError, match="drawing"):
        store.add({"frame": 1, "text": "x", "drawing": drawing}, {"file": tmp_path / "d.mp4", "label": "d", "key": "k"},
                  FPS, SECS)


def test_describe_reads_a_hand_edited_note_with_missing_fields(tmp_path):
    out = notes.describe([{"id": "n4", "text": "too fast"}], tmp_path)
    assert out.startswith("n4 · scene ? ") and '"too fast"' in out


def test_a_stored_note_with_infinite_or_missing_numbers_still_loads(notes_server):
    url, app, v = notes_server
    note = {"id": "n1", "n": 1, "title": "t", "time": float("inf"), "frame": 3, "fps": float("nan"), "text": "ok",
            "drawing": [], "render": "sky", "key": app.source["key"]}
    (v.dir / "notes").mkdir(exist_ok=True)
    (v.dir / "notes" / "notes.json").write_text(json.dumps({"notes": [note], "next": 2}), encoding="utf-8")
    body = get(url + "/api/state")[2]
    shown = json.loads(body.decode("utf-8"), parse_constant=lambda c: pytest.fail(f"{c} in the page's JSON"))
    assert shown["notes"][0]["time"] == 0 and shown["notes"][0]["fps"] == 0 and shown["notes"][0]["section"] == 0


def test_a_note_id_or_image_with_a_trailing_newline_is_not_taken():
    assert not notes.NOTE_ID_RE.fullmatch("n1\n") and notes._note_id("n1\n") is False
    assert notes._note_id("n12") is True and notes._note_image("frames/n1.jpg\n") is None
    assert notes._note_image("frames/n1-marked.jpg") == "frames/n1-marked.jpg"
