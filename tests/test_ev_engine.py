"""The engine without its packages: sync, entry, environment, seeding, strings check and doctor."""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml

from explainer import build, engine
from explainer.errors import EVError
from explainer.video import load_video, new_video


def _tree(root, files):
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def _languages(ws, v, languages):
    cfg = yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))
    cfg["languages"] = list(languages)
    (v.dir / "video.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return load_video(ws, v.slug)


def test_sync_copies_engine_and_skips_node_modules(tmp_path):
    src, rt = tmp_path / "src", tmp_path / "rt"
    _tree(src, {"src/kit/index.ts": "a", "package-lock.json": "{}", "node_modules/x/i.js": "no",
                "tools/stills.mts": "s"})
    engine.sync_runtime(src, rt)
    assert (rt / "src/kit/index.ts").read_text(encoding="utf-8") == "a"
    assert not (rt / "node_modules/x/i.js").exists()  # never copied from the plugin
    _tree(rt, {"node_modules/keep/i.js": "installed", ".entries/v/index.ts": "e", "mine.txt": "not synced"})
    time.sleep(0.01)
    _tree(src, {"src/kit/index.ts": "changed", "src/kit/anim.ts": "b"})
    (src / "tools/stills.mts").unlink()
    engine.sync_runtime(src, rt)
    assert (rt / "src/kit/index.ts").read_text(encoding="utf-8") == "changed"
    assert (rt / "src/kit/anim.ts").exists() and not (rt / "tools").exists()
    assert (rt / "node_modules/keep/i.js").exists() and (rt / ".entries/v/index.ts").exists()
    assert (rt / "mine.txt").exists()  # a sync deletes only what an earlier sync copied


def test_plugin_engine_is_the_shipped_engine():
    assert (engine.PLUGIN_ENGINE / "package.json").is_file()
    assert (engine.PLUGIN_ENGINE / "package-lock.json").is_file()
    assert (engine.PLUGIN_ENGINE / "src" / "kit" / "index.ts").is_file()
    pkg = json.loads((engine.PLUGIN_ENGINE / "package.json").read_text(encoding="utf-8"))
    pins = {k: v for k, v in pkg["dependencies"].items() if k == "remotion" or k.startswith("@remotion/")}
    assert pins and set(pins.values()) == {"4.0.540"}


def test_not_installed_says_doctor(tmp_path, monkeypatch):
    src = tmp_path / "src"
    _tree(src, {"package-lock.json": '{"v": 1}'})
    monkeypatch.setattr(engine, "PLUGIN_ENGINE", src)
    with pytest.raises(EVError, match="doctor"):
        engine.ensure_ready()
    rt = engine.runtime_dir()
    assert rt == Path(os.environ["EV_INSTALL_DIR"]) / "engine"
    (rt / "node_modules").mkdir()
    (rt / engine.LOCK_STAMP).write_text(engine.lock_hash(rt), encoding="utf-8")
    assert engine.ensure_ready() == rt
    _tree(src, {"package-lock.json": '{"v": 2}'})  # a plugin update changed the packages
    with pytest.raises(EVError, match="doctor"):
        engine.ensure_ready()


def _lock(**versions):
    return json.dumps({"lockfileVersion": 3, "packages": {
        "": {"name": "explainer-videos-engine"},
        **{f"node_modules/{k}": {"version": v} for k, v in versions.items()}}})


def _mv_engine(root, **versions):
    for name, version in versions.items():
        _tree(root / "node_modules" / name, {"package.json": json.dumps({"name": name, "version": version}),
                                             "index.js": f"// {name}"})
    _tree(root, {"package-lock.json": "{}", ".installed-lock": "x"})
    return root


def test_seed_hard_links_music_video_modules_when_pins_match(tmp_path, monkeypatch):
    mv = tmp_path / "mv"
    monkeypatch.setenv("MV_INSTALL_DIR", str(mv))
    seed = _mv_engine(mv / "engines" / "a", remotion="4.0.540", react="19.3.0", three="0.1.0")
    _mv_engine(mv / "engine", remotion="4.0.534", react="19.3.0")  # another Remotion: never used
    rt = tmp_path / "rt"
    _tree(rt, {"package-lock.json": _lock(remotion="4.0.540", react="19.3.0")})
    calls = []
    assert engine.seed_modules(rt, run=lambda *a, **k: calls.append(a)) == seed
    assert calls == []  # every package was there: no npm
    a, b = seed / "node_modules/react/index.js", rt / "node_modules/react/index.js"
    assert os.stat(a).st_ino == os.stat(b).st_ino
    assert engine.is_installed(rt)


def test_seed_completes_missing_packages_with_npm(tmp_path, monkeypatch):
    mv = tmp_path / "mv"
    monkeypatch.setenv("MV_INSTALL_DIR", str(mv))
    monkeypatch.setattr(engine.shutil, "which", lambda name: f"/bin/{name}")
    seed = _mv_engine(mv / "engine", remotion="4.0.540", react="19.3.0")
    rt = tmp_path / "rt"
    _tree(rt, {"package-lock.json": _lock(remotion="4.0.540", react="19.3.0", katex="0.16.25")})
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)
    assert engine.seed_modules(rt, run=run) == seed
    assert calls[0][:2] == ["/bin/npm", "install"] and "--no-save" in calls[0]
    assert engine.is_installed(rt)


def test_seed_from_another_remotion_is_refused(tmp_path, monkeypatch):
    mv = tmp_path / "mv"
    monkeypatch.setenv("MV_INSTALL_DIR", str(mv))
    _mv_engine(mv / "engine", remotion="4.0.534", react="19.3.0")
    rt = tmp_path / "rt"
    _tree(rt, {"package-lock.json": _lock(remotion="4.0.540", react="19.3.0")})
    assert engine.seed_modules(rt, run=lambda *a, **k: pytest.fail("no npm")) is None
    assert not engine.is_installed(rt)


def _is_dir_link(p) -> bool:
    """A symlink on macOS and Linux; on Windows `_link_dir` makes a junction, which is_symlink() does not report."""
    if os.name == "nt":
        if not hasattr(os.path, "isjunction"):  # Python before 3.12
            pytest.skip("this Python cannot tell a junction on Windows")
        return os.path.isjunction(p)
    return p.is_symlink()


def test_write_entry_links_video_with_accented_path(ev_ws, tmp_path):
    v = _languages(ev_ws, new_video(ev_ws, "sky", "Sky"), ["en", "pt-BR"])
    assert "Vídeos" in str(v.dir)
    v.timeline_path(None).write_text(json.dumps({"lang": "en", "fps": 30, "total": 0, "scenes": []}), encoding="utf-8")
    (v.dir / "cues.pt-BR.json").write_text("{}", encoding="utf-8")
    rt = tmp_path / "rt"
    entry = engine.write_entry(rt, v)
    link = rt / ".entries" / "sky" / "video"
    assert entry.parent == link.parent and _is_dir_link(link)
    assert link.resolve() == v.dir.resolve()
    text = entry.read_text(encoding="utf-8")
    for module in ("./video/scenes", "./video/theme", "./video/thumbs", "registerRoot"):
        assert module in text
    data = (entry.parent / "data.ts").read_text(encoding="utf-8")
    assert "./video/timeline.json" in data and "./video/cues.pt-BR.json" in data
    assert "timeline.pt-BR.json" not in data  # not made yet: the kit says which command makes it
    assert '["en", "pt-BR"]' in data
    assert "Vídeos" not in text + data  # everything goes through the link
    assert engine.write_entry(rt, v) == entry  # again: same files, link kept


def test_typecheck_config_reaches_the_video_through_its_link(ev_ws, tmp_path):
    v = new_video(ev_ws, "sky", "Sky")
    rt = tmp_path / "rt"
    engine.write_entry(rt, v)
    cfg = json.loads(engine.typecheck_config(rt, v).read_text(encoding="utf-8"))
    assert cfg["compilerOptions"]["preserveSymlinks"] is True
    assert cfg["compilerOptions"]["paths"]["@ev/kit"] == [f"{rt.as_posix()}/src/kit"]
    assert cfg["compilerOptions"]["paths"]["@ev/video-data"] == ["./data.ts"]
    assert "video/**/*.tsx" in cfg["include"]


def test_tool_env_sets_lang(ev_ws, tmp_path, monkeypatch):
    v = _languages(ev_ws, new_video(ev_ws, "sky", "Sky"), ["en", "pt-BR"])
    rt = tmp_path / "rt"
    monkeypatch.setenv("NODE_OPTIONS", "--max-old-space-size=4096")
    env = engine.tool_env(rt, v, "pt-BR")
    assert env["EV_LANG"] == env["REMOTION_EV_LANG"] == "pt-BR"
    assert env["NODE_OPTIONS"].split() == ["--max-old-space-size=4096", "--preserve-symlinks"]
    assert env["EV_ENGINE"] == str(rt) and env["EV_ENTRY_DIR"] == str(engine.entry_dir(rt, v))
    assert env["EV_SOURCE"] == str(v.source) and env["EV_VIDEO"] == str(engine.entry_dir(rt, v) / "video")
    assert engine.tool_env(rt, v, None)["EV_LANG"] == "en"
    with pytest.raises(EVError, match="languages"):
        engine.tool_env(rt, v, "fr")


def _typescript(mv: Path) -> str | None:
    """A node_modules folder that holds typescript (the tool's only package), or None."""
    if not shutil.which("node"):
        return None
    candidates = [mv / "engine" / "node_modules", *sorted((mv / "engines").glob("*/node_modules"))]
    for c in candidates:
        if (c / "typescript" / "package.json").is_file():
            return str(c)
    return None


def test_strings_check_flags_unwrapped_literal(ev_ws, monkeypatch, ev_real_mv_install):
    modules = _typescript(ev_real_mv_install)
    if modules is None:
        pytest.skip("needs node and an installed typescript")
    monkeypatch.setenv("NODE_PATH", modules)
    v = _languages(ev_ws, new_video(ev_ws, "sky", "Sky"), ["en", "pt-BR"])
    (v.dir / "scenes" / "S01.tsx").write_text(
        "import React from 'react';\n"
        "import {Scene, Say, Txt, t, tr, same, cue} from '@ev/kit';\n"
        "const ID = 1;\n"
        "export const S01: React.FC = () => (\n"
        "  <Scene id={ID}>\n"
        "    <Say x={0} y={0} from={cue(ID, 'the sky')} to={90}>The sky is blue</Say>\n"
        "    <Say x={0} y={0} from={0} to={90}>{tr('red sun', 'sol vermelho')}</Say>\n"
        "    <Say x={0} y={0} from={0} to={90}>{t({en: 'warm light', 'pt-BR': 'luz quente'})}</Say>\n"
        "    <Say x={0} y={0} from={0} to={90}>{t({en: 'only one language'})}</Say>\n"
        "    <Say x={0} y={0} from={0} to={90}>{same('m/s')}</Say>\n"
        "    <Txt x={0} y={0}>{'left alone here'}</Txt>\n"
        "  </Scene>\n"
        ");\n", encoding="utf-8")
    problems = build.strings_check(v, rt=engine.PLUGIN_ENGINE)
    text = "\n".join(problems)
    assert "The sky is blue" in text and "left alone here" in text
    assert "pt-BR" in text and "only one language" in text  # t() without the second language
    for fine in ("red sun", "warm light", "m/s", "the sky"):
        assert fine not in text
    assert len([p for p in problems if p.startswith("scenes/S01.tsx:")]) == 3
    assert any(p.startswith("thumbs.tsx:") and "(title:)" in p for p in problems)  # the template's title, untranslated


def _bin(folder: Path, names: dict[str, str]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, out in names.items():
        f = folder / name
        f.write_text(f"#!/bin/sh\necho {out}\n", encoding="utf-8")
        f.chmod(0o755)
    return folder


@pytest.mark.skipif(sys.platform == "win32", reason="fake tools are shell scripts")
def test_doctor_reports_missing_ffmpeg(tmp_path, run_ev):
    path = _bin(tmp_path / "bin", {"uv": "uv 0.9", "node": "v22.1.0", "npm": "10", "ffprobe": "ffprobe"})
    r = run_ev("doctor", "--no-install", "--no-keys", env={**os.environ, "PATH": str(path)})
    lines = r.stdout.splitlines()
    assert r.returncode == 1, r.stdout + r.stderr
    assert any(l.startswith("fix") and "ffmpeg" in l for l in lines), lines
    assert not any("ffprobe" in l and l.startswith("fix") for l in lines)
    assert any(l.startswith("note") and "blender" in l.lower() for l in lines)


@pytest.mark.skipif(sys.platform == "win32", reason="fake tools are shell scripts")
def test_doctor_reports_old_node_and_no_engine(tmp_path, run_ev, ev_ws):
    path = _bin(tmp_path / "bin", {"uv": "uv", "node": "v18.2.0", "npm": "9", "ffprobe": "x", "ffmpeg": "x"})
    env = {**os.environ, "PATH": str(path), "EXPLAINER_VIDEOS_HOME": str(ev_ws.root)}
    r = run_ev("doctor", "--no-install", "--no-keys", env=env)
    assert r.returncode == 1
    assert any(l.startswith("fix") and "Node" in l and "20" in l for l in r.stdout.splitlines()), r.stdout
    assert f"ok   explainers folder {ev_ws.root}" in r.stdout


def test_cli_build_commands_parse():
    from explainer.cli import build_parser
    p = build_parser()
    a = p.parse_args(["stills", "sky", "3", "40", "90", "--lang", "pt-BR", "--cues", "--every", "60"])
    assert (a.slug, a.scene, a.frames, a.lang, a.cues, a.every) == ("sky", 3, [40, 90], "pt-BR", True, 60)
    assert p.parse_args(["strings", "check", "sky"]).slug == "sky"
    assert p.parse_args(["typecheck", "sky"]).slug == "sky"
    assert p.parse_args(["studio", "sky", "--lang", "pt-BR"]).lang == "pt-BR"
    a = p.parse_args(["doctor", "--no-install", "--no-keys"])
    assert a.no_install and a.no_keys


# Words, examples and colours from the reference films' code that once leaked into the kit's comments and tools.
# Encoded so that this file does not carry them either.
REFERENCE_FRAGMENTS = [base64.b64decode(x).decode("utf-8") for x in (
    "Zm9vdCBoaXRzIHRoZSBicmFrZQ==",
    "YWxsIG9mIGl0cyBwYXN0",
    "VGhlIGxhZGRlcg==",
    "aHViYmxlLWRyaWZ0",
    "PT09ICd0ZWFyJw==",
    "cmVwbGljYXRvcg==",
    "I2I0NTMwOQ==",
    "I2U5ZTFjYw==",
    "cG9zacOnw6Nv",
)]


def test_no_reference_film_fragments_in_the_plugin():
    root = Path(__file__).resolve().parents[1] / "explainer-videos"
    hits = []
    for f in sorted(root.rglob("*")):
        if not f.is_file() or "node_modules" in f.parts or f.name == "package-lock.json":
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        hits += [f"{f.relative_to(root)}: fragment {i}" for i, frag in enumerate(REFERENCE_FRAGMENTS) if frag in text]
    assert hits == []


def test_public_dir_is_source_without_links(ev_ws):
    v = new_video(ev_ws, "sky", "Sky")
    (v.source / "images" / "a.png").write_bytes(b"png")
    assert engine.public_dir(v) == v.source
    assert not (v.work / "public").exists()


def _linked_source(v, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "take.mp3").write_bytes(b"mp3")
    (elsewhere / "pics").mkdir()
    (elsewhere / "pics" / "b.png").write_bytes(b"b")
    (v.source / "images" / "a.png").write_bytes(b"png")
    (v.source / "narration" / "scene-01.take-1.mp3").symlink_to(elsewhere / "take.mp3")
    (v.source / "linked").symlink_to(elsewhere / "pics", target_is_directory=True)
    return elsewhere


LINKED = pytest.mark.skipif(sys.platform == "win32", reason="symbolic links need admin rights on Windows")


@LINKED
def test_public_dir_mirrors_linked_files_as_separate_copies(ev_ws, tmp_path):
    # Remotion's file server answers 404 for a file that is a link, so a take or picture linked into _source would be
    # missing from every still and render. The renderer is given a mirror of copies (clones where the disk can), never
    # files that share the paid original's data: Studio can write into the folder it serves.
    v = new_video(ev_ws, "sky", "Sky")
    elsewhere = _linked_source(v, tmp_path)
    pub = engine.public_dir(v)
    assert pub == v.work / "public"
    for rel, real in (("narration/scene-01.take-1.mp3", elsewhere / "take.mp3"), ("images/a.png", v.source / "images" / "a.png"),
                      ("linked/b.png", elsewhere / "pics" / "b.png")):
        f = pub / rel
        assert f.is_file() and not f.is_symlink() and not os.path.samefile(f, real), rel
        assert f.read_bytes() == real.read_bytes() and f.stat().st_mtime_ns == real.stat().st_mtime_ns, rel
    assert engine.tool_env(tmp_path / "rt", v, None)["EV_SOURCE"] == str(pub)
    (v.source / "narration" / "scene-01.take-1.mp3").unlink()  # gone from _source: gone from the mirror
    (v.source / "images" / "a.png").unlink()
    (v.source / "images" / "a.png").symlink_to(elsewhere / "pics" / "b.png")  # a link that now points elsewhere
    engine.public_dir(v)
    assert not (pub / "narration" / "scene-01.take-1.mp3").exists()
    assert (pub / "images" / "a.png").read_bytes() == b"b"
    assert (elsewhere / "take.mp3").read_bytes() == b"mp3"  # clearing the mirror never touches the originals
    assert (elsewhere / "pics" / "b.png").read_bytes() == b"b"


@LINKED
def test_public_dir_copies_once_and_falls_back_to_a_plain_copy(ev_ws, tmp_path, monkeypatch):
    v = new_video(ev_ws, "sky", "Sky")
    _linked_source(v, tmp_path)
    copies = []
    monkeypatch.setattr(engine, "_clone", lambda src, dst: False)  # a disk that cannot clone
    real_copy2 = engine.shutil.copy2
    monkeypatch.setattr(engine.shutil, "copy2", lambda s, d, **k: copies.append(Path(d).name) or real_copy2(s, d, **k))
    pub = engine.public_dir(v)
    assert sorted(copies) == ["a.png", "b.png", "scene-01.take-1.mp3"]
    assert (pub / "linked" / "b.png").read_bytes() == b"b"
    copies.clear()
    engine.public_dir(v)
    assert copies == []  # same size and time: not copied again


@LINKED
def test_public_dir_replaces_a_file_that_shares_the_original(ev_ws, tmp_path):
    # A mirror made by an earlier version held hard links: same size and time, but the same data as the original.
    v = new_video(ev_ws, "sky", "Sky")
    elsewhere = _linked_source(v, tmp_path)
    pub = v.work / "public"
    (pub / "narration").mkdir(parents=True)
    os.link(elsewhere / "take.mp3", pub / "narration" / "scene-01.take-1.mp3")
    engine.public_dir(v)
    assert not os.path.samefile(pub / "narration" / "scene-01.take-1.mp3", elsewhere / "take.mp3")


@pytest.mark.skipif(sys.platform != "darwin", reason="the copy-on-write clone path (cp -c) is macOS's; elsewhere it is a plain copy")
def test_writing_into_the_mirror_leaves_the_original_alone(ev_ws, tmp_path):
    v = new_video(ev_ws, "sky", "Sky")
    elsewhere = _linked_source(v, tmp_path)
    pub = engine.public_dir(v)
    with open(pub / "narration" / "scene-01.take-1.mp3", "r+b") as fh:
        fh.write(b"XYZ")
    assert (elsewhere / "take.mp3").read_bytes() == b"mp3"


@pytest.mark.skipif(sys.platform == "win32", reason="fake tools are shell scripts")
def test_doctor_reaches_the_engine_and_says_it_is_not_installed(tmp_path, run_ev, ev_ws):
    path = _bin(tmp_path / "bin", {"uv": "uv", "node": "v22.1.0", "npm": "10", "ffprobe": "x", "ffmpeg": "x"})
    env = {**os.environ, "PATH": str(path), "EXPLAINER_VIDEOS_HOME": str(ev_ws.root)}
    r = run_ev("doctor", "--no-install", "--no-keys", env=env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "todo video engine not installed: run `doctor` (without --no-install)" in r.stdout


def test_doctor_fails_when_the_explainers_folder_needs_fixing(tmp_path, monkeypatch, capsys):
    from explainer import doctor
    home = tmp_path / "home"
    home.mkdir()
    (home / "config.yaml").write_text("results_dir: [unclosed\n", encoding="utf-8")
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(home))
    monkeypatch.setattr(doctor.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(doctor, "_node_major", lambda: 22)
    monkeypatch.setattr(doctor, "_engine", lambda install: (["ok   video engine installed"], True))
    assert doctor.run(no_install=True, no_keys=True) == 1
    assert any(l.startswith("fix  explainers folder") for l in capsys.readouterr().out.splitlines())


def _strings_check_ready(ev_ws, monkeypatch, ev_real_mv_install, languages):
    modules = _typescript(ev_real_mv_install)
    if modules is None:
        pytest.skip("needs node and an installed typescript")
    monkeypatch.setenv("NODE_PATH", modules)
    return _languages(ev_ws, new_video(ev_ws, "sky", "Sky"), languages)


def test_strings_check_runs_without_langs(ev_ws, monkeypatch, ev_real_mv_install):
    # The usage line allows leaving --langs out; the folder must not be taken for --langs' value then.
    v = _strings_check_ready(ev_ws, monkeypatch, ev_real_mv_install, ["en"])
    r = subprocess.run([shutil.which("node"), str(engine.PLUGIN_ENGINE / "tools" / "strings-check.mjs"), str(v.dir)],
                       cwd=engine.PLUGIN_ENGINE, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert isinstance(json.loads(r.stdout), list)


def test_strings_check_flags_tr_in_a_video_with_three_languages(ev_ws, monkeypatch, ev_real_mv_install):
    v = _strings_check_ready(ev_ws, monkeypatch, ev_real_mv_install, ["en", "pt-BR", "es"])
    (v.dir / "scenes" / "S01.tsx").write_text(
        "import React from 'react';\nimport {Txt, tr, t} from '@ev/kit';\n"
        "export const S01: React.FC = () => <>\n"
        "  <Txt x={0} y={0}>{tr('red sun', 'sol vermelho')}</Txt>\n"
        "  <Txt x={0} y={0}>{t({en: 'warm', 'pt-BR': 'quente', es: 'caliente'})}</Txt>\n"
        "</>;\n", encoding="utf-8")
    problems = [p for p in build.strings_check(v, rt=engine.PLUGIN_ENGINE) if p.startswith("scenes/S01.tsx:")]
    assert problems == ['scenes/S01.tsx:4  "red sun"  (tr() has two languages; this video has 3: use t({...}))']


def test_stills_refuses_frames_outside_the_scene(ev_ws, monkeypatch):
    v = new_video(ev_ws, "sky", "Sky")
    v.timeline_path().write_text(json.dumps({"lang": "en", "fps": 30, "total": 90,
                                             "scenes": [{"id": 1, "start": 0, "dur": 90}]}), encoding="utf-8")
    monkeypatch.setattr(build, "engine_session", lambda *a: pytest.fail("rendered"))
    for bad in ([-1], [0, 90], [120]):
        with pytest.raises(EVError, match=r"scene 1 has frames 0 to 89"):
            build.stills(v, 1, None, False, None, bad)


def test_stills_and_thumbs_open_one_browser_for_all_their_frames():
    for tool in ("stills.mts", "thumbs.mts"):
        code = (engine.PLUGIN_ENGINE / "tools" / tool).read_text(encoding="utf-8")
        assert "openBrowser(" in code and "puppeteerInstance" in code and ".close(" in code, tool


@LINKED
def test_public_dir_follows_a_file_that_became_a_folder_and_back(ev_ws, tmp_path):
    v = new_video(ev_ws, "sky", "Sky")
    _linked_source(v, tmp_path)
    (v.source / "images" / "map").write_bytes(b"a file")
    pub = engine.public_dir(v)
    assert (pub / "images" / "map").read_bytes() == b"a file"
    (v.source / "images" / "map").unlink()
    (v.source / "images" / "map").mkdir()
    (v.source / "images" / "map" / "tile.png").write_bytes(b"tile")
    engine.public_dir(v)
    assert (pub / "images" / "map" / "tile.png").read_bytes() == b"tile"
    shutil.rmtree(v.source / "images" / "map")
    (v.source / "images" / "map").write_bytes(b"a file again")
    engine.public_dir(v)
    assert (pub / "images" / "map").read_bytes() == b"a file again"


def test_clone_ends_its_options_before_the_paths(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(engine.subprocess, "run", lambda cmd, **k: seen.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(engine.sys, "platform", "darwin")
    engine._clone(tmp_path / "-a.png", tmp_path / "b.png")
    monkeypatch.setattr(engine.sys, "platform", "linux")
    engine._clone(tmp_path / "-a.png", tmp_path / "b.png")
    for cmd in seen:
        assert cmd[-3:] == ["--", str(tmp_path / "-a.png"), str(tmp_path / "b.png")], cmd
