import argparse
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path

from . import __version__, art, blender, build, commons, music, checks, cues, doctor, films, finish, keys, narration, notes, timeline, transcribe, youtube
from .errors import EVError
from .spend import Ledger, effective_cap
from .video import load_video, new_video
from .workspace import init_workspace, load_workspace


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(2)


def cmd_doctor(args) -> int:
    return doctor.run(no_install=args.no_install, no_keys=args.no_keys)


def cmd_init(args) -> int:
    asked = Path(args.results_dir).expanduser().resolve() if args.results_dir else None
    ws = init_workspace(Path(args.path), asked)
    if asked and asked != ws.results_dir:
        print(f"kept the existing {ws.root / 'config.yaml'}: its results_dir is {ws.results_dir}, not {asked}. "
              "Edit results_dir there to change it.", file=sys.stderr)
    print(f"explainers folder: {ws.root}\nresults folder: {ws.results_dir}")
    return 0


def cmd_new(args) -> int:
    v = new_video(load_workspace(), args.slug, args.title)
    print(f"made {v.dir}")
    return 0


def cmd_where(args) -> int:
    v = load_video(load_workspace(), args.slug)
    print(f"project: {v.dir}\nresults: {v.results}\nsource: {v.source}\nwork: {v.work}")
    for code in v.languages:
        try:
            place = films.find(v, code)
        except EVError:
            print(f"film {code}: none yet")
            continue
        print(f"film {code}: {place.film() if place.flat else place.dir}")
    return 0


def _film_arg(target: str, lang: str | None, name: str | None) -> Path:
    """A file, else a video's newest finished film of the language (and --as name)."""
    if Path(target).is_file():
        return Path(target)
    if not lang and not name and (Path(target).suffix or os.sep in target or "/" in target):
        raise EVError(f"{target} does not exist")
    return films.find(load_video(load_workspace(), target), lang, name).film(name)


def cmd_keys(args) -> int:
    if args.action == "paste":
        if not args.service:
            raise EVError("say which key: `keys paste elevenlabs` or `keys paste gemini`")
        var, cleared = keys.paste(args.service)
        print(f"saved {keys.NAMES[var]} key ({keys.mask(keys.saved(var))})")
        if os.environ.get(var, "").strip():
            print(f"note: {var} in the environment still wins over the keys file; unset it to use the saved key")
        print("clipboard cleared" if cleared else "clipboard NOT cleared: clear it yourself")
        return 0
    if args.action == "check":
        rows = keys.check()
        for name, ok, msg in rows:
            print(f"{'ok' if ok else 'FAIL'} {name}: {msg}")
        return 0 if all(ok for _, ok, _ in rows) else 1
    print(f"keys file: {keys.ensure_file()}")
    for var, label in keys.VARS.items():
        v = keys.get(var, required=False)
        print(f"{label}: {keys.mask(v) if v else 'not set'}")
    return 0


def cmd_spend(args) -> int:
    v = load_video(load_workspace(), args.slug)
    ledger = Ledger(v.dir / "spend.md", effective_cap(v, args.cap))
    print(f"spent ${ledger.total():.2f} of ${ledger.cap:.2f} cap")
    return 0


def _report(problems: list[str], ok: str | None = None) -> int:
    for p in problems:
        print(p)
    if ok and not problems:
        print(f"ok: {ok}")
    return 1 if problems else 0


def cmd_sources(args) -> int:
    v = load_video(load_workspace(), args.slug)
    if note := checks.unpublished_note(v):
        print(note)
    return _report(checks.sources_check(v), "every citation has a read source, and every source is cited")


def cmd_script(args) -> int:
    v = load_video(load_workspace(), args.slug)
    r = checks.script_check(v, args.lang)
    print(f"{r.words} words, about {r.minutes_at_pace:.1f} min at pace, {r.scenes} scenes")
    return _report(r.problems)


def cmd_names(args) -> int:
    return _report(checks.names_check(load_video(load_workspace(), args.slug)), "no banned term or word")


def cmd_numbers(args) -> int:
    return _report(checks.numbers_check(load_video(load_workspace(), args.slug)),
                   "every number is in the on-screen table, with a source")


def cmd_narration(args) -> int:
    action = args.action
    if action == "voices":
        for vid, name, labels in narration.voices():
            print(f"{vid}  {name:<28} {labels.get('gender', ''):<8} {labels.get('accent', ''):<12} {labels.get('description', '')}")
        return 0
    if not args.slug:
        raise EVError(f"`narration {action}` needs the video's name")
    v = load_video(load_workspace(), args.slug)
    need_n = action in ("record", "use")
    if need_n and args.n is None:
        raise EVError(f"`narration {action}` needs the scene number: narration {action} {args.slug} 3")
    if action == "extract":
        print(f"wrote {narration.extract(v, args.lang)}")
    elif action == "record":
        mp3 = narration.record(v, args.n, args.lang, voice=args.voice, speed=args.speed, respell=args.respell, cap=args.cap)
        print(f"scene {args.n}: {mp3.name}")
    elif action == "sample":
        for vid, name, p in narration.sample(v, args.voice_ids, args.line or "", args.cap):
            print(f"{name} ({vid}): {p}" if name else f"{vid}: {p}")
    elif action == "check":
        info, problems = narration.check_report(v, args.lang)
        for line in info:
            print(line)
        return _report(problems)
    else:
        print(f"scene {args.n}: using take {narration.use(v, args.n, args.lang, args.take)}")
    return 0


def cmd_transcribe(args) -> int:
    v = load_video(load_workspace(), args.slug)
    for line in transcribe.transcribe(v, args.lang):
        print(line)
    return 0


def cmd_transcribe_film(args) -> int:
    v = load_video(load_workspace(), args.slug)
    mp4 = Path(args.mp4) if args.mp4 else films.find(v, args.lang).film()
    for line in transcribe.transcribe_film(v, mp4, args.lang):
        print(line)
    return 0


def cmd_timeline(args) -> int:
    v = load_video(load_workspace(), args.slug)
    tl = timeline.build(v, args.lang)
    def clock(frames: int, places: int = 0) -> str:
        m, s = divmod(round(frames / tl["fps"], places), 60)  # rounded first: never 0:60
        return f"{int(m)}:{s:0{3 + places if places else 2}.{places}f}"
    for sc in tl["scenes"]:
        print(f"scene {sc['id']:>2}: starts {clock(sc['start'])}, lasts {sc['dur'] / tl['fps']:5.1f} s  {sc['title']}")
    print(f"total {tl['total']} frames = {clock(tl['total'], 1)} -> {v.timeline_path(args.lang)}")
    return 0


def cmd_cues(args) -> int:
    v = load_video(load_workspace(), args.slug)
    lines = cues.check(v, args.lang, args.scenes, args.all)
    bad = sum(l.startswith("MISSING") for l in lines)
    for l in lines:
        print(l)
    print(f"{bad} missing")
    return 1 if bad else 0


def cmd_typecheck(args) -> int:
    return build.typecheck(load_video(load_workspace(), args.slug))


def cmd_studio(args) -> int:
    return build.studio(load_video(load_workspace(), args.slug), args.lang)


def cmd_stills(args) -> int:
    v = load_video(load_workspace(), args.slug)
    out = build.stills(v, args.scene, args.lang, args.cues, args.every, args.frames, args.after)
    print(f"stills in {out}")
    return 0


def cmd_strings(args) -> int:
    v = load_video(load_workspace(), args.slug)
    problems = build.strings_check(v)
    for p in problems:
        print(p)
    note = " (one language: these matter once you add a second)" if len(v.languages) < 2 else ""
    print(f"{len(problems)} on-screen string(s) not ready for translation{note}")
    return 1 if problems else 0


def cmd_render(args) -> int:
    v = load_video(load_workspace(), args.slug)
    if args.bed and args.what != "music":
        raise EVError(f"`render {args.what}` takes no music file; a bed goes under the film with "
                      f"`render {args.slug} music {args.bed}`")
    if args.what == "music":
        if not args.bed:
            raise EVError(f"`render {args.slug} music` needs the bed: render {args.slug} music <bed.mp3>")
        out = finish.music(v, Path(args.bed), args.lang, args.name, replace=args.replace)
    elif args.what == "sheets":
        film = films.find(v, args.lang, args.name).film(args.name)
        for f in finish.sheets(film, v.work / "sheets", films.key(v, film)):
            print(f)
        return 0
    else:
        out = finish.render(v, args.what, args.lang, args.name, replace=args.replace)
        for f in finish.sheets(out, v.work / "sheets", films.key(v, out)):
            print(f)
    lufs, peak = finish.measure(out)
    print(f"{out}: {lufs:.1f} LUFS, true peak {peak:.1f} dBTP")
    return 0


def cmd_measure(args) -> int:
    mp4 = _film_arg(args.mp4, args.lang, args.name)
    lufs, peak = finish.measure(mp4)
    secs = finish._duration(mp4)
    m, s = divmod(secs, 60)
    print(f"{int(m)}:{s:05.2f} ({secs:.2f} s), {lufs:.1f} LUFS, true peak {peak:.1f} dBTP")
    return 0


def cmd_art(args) -> int:
    v = load_video(load_workspace(), args.slug)
    prompt, style = art.prompt_for(v, args.name)
    print(f"wrote {art.make(v, args.name, prompt, style, args.cap)}")
    return 0


def cmd_music(args) -> int:
    v = load_video(load_workspace(), args.slug)
    print(f"wrote {music.make(v, args.n, args.prompt, args.cap)}")
    return 0


def cmd_commons(args) -> int:
    if args.action == "search":
        for r in commons.search(args.target):
            print(f"{'ok' if r['free'] else 'no'}  {r['title']}  ({r['licence'] or 'licence unknown'})")
        return 0
    if not args.title:
        raise EVError("`commons get` needs the video and the file: commons get <slug> \"File:Name.jpg\"")
    v = load_video(load_workspace(), args.target)
    print(f"wrote {commons.get(v, args.title)}")
    return 0


def cmd_blender(args) -> int:
    return blender.run(load_video(load_workspace(), args.slug), args.script, args.mode, args.lang, args.frame)


def cmd_notes(args) -> int:
    v = load_video(load_workspace(), args.slug)
    if args.action == "serve":
        notes.serve(v, args.lang, Path(args.video) if args.video else None, args.port, args.open)
        return 0
    found = notes.read_notes(v)
    if args.json:
        print(json.dumps({"notes": found}, indent=1, ensure_ascii=False))
    elif not found:
        print(f"no notes yet: open the page with `notes {v.slug} serve`")
    else:
        print(f"{len(found)} note(s) in {v.dir / 'notes'}")
        print(notes.describe(found, v.dir / "notes"))
    return 0


def cmd_youtube(args) -> int:
    if args.frame and args.what not in ("thumbs", "all"):
        raise EVError(f"--frame is for `youtube {args.slug} thumbs` (or all): {args.what} takes no film frames")
    v = load_video(load_workspace(), args.slug)
    made: list[Path] = []
    for step in (("captions", "description", "thumbs", "page") if args.what == "all" else (args.what,)):
        if step == "captions":
            made += youtube.write_captions(v, args.lang)
        elif step == "description":
            made += youtube.write_description(v, args.lang)
        elif step == "thumbs":
            made += youtube.thumbs(v, args.lang, args.frame or [])
        else:
            made.append(youtube.page(v, args.lang))
    for f in made:
        print(f)
    return 0


def cmd_tidy(args) -> int:
    v = load_video(load_workspace(), args.slug)
    moves, kept = films.tidy(v, apply=args.apply)
    for src, dst in moves:
        print(f"{'moved' if args.apply else 'would move'} {src.relative_to(v.results).as_posix()} -> "
              f"{dst.relative_to(v.results).as_posix()}")
    for src, why in kept:
        print(f"{src.relative_to(v.results).as_posix()}: {why}")
    if not moves and not kept:
        print(f"nothing to tidy in {v.results}: no film of the flat layout is left")
    elif not args.apply:
        print(f"nothing moved yet: run `tidy {v.slug} --apply` to make these moves (logged in {films.MOVES})")
    else:
        print(f"logged in {v.results / films.MOVES}; run `youtube {v.slug} page` (with --lang for each other "
              "language) for each film folder's copy page")
    return 0


HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "doctor": cmd_doctor, "init": cmd_init, "new": cmd_new, "where": cmd_where,
    "keys": cmd_keys, "spend": cmd_spend, "sources": cmd_sources, "script": cmd_script,
    "names": cmd_names, "numbers": cmd_numbers, "narration": cmd_narration,
    "timeline": cmd_timeline, "cues": cmd_cues, "transcribe": cmd_transcribe, "transcribe-film": cmd_transcribe_film,
    "typecheck": cmd_typecheck, "studio": cmd_studio, "stills": cmd_stills, "strings": cmd_strings,
    "render": cmd_render, "measure": cmd_measure, "art": cmd_art, "music": cmd_music, "commons": cmd_commons,
    "blender": cmd_blender, "notes": cmd_notes, "youtube": cmd_youtube, "tidy": cmd_tidy}


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="explainer-videos", description="Narrated explainer videos from a topic.")
    parser.add_argument("--version", action="version", version=f"explainer-videos {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)
    p = sub.add_parser("doctor", help="check the tools, the explainers folder and the keys; install the video engine")
    p.add_argument("--no-install", action="store_true", help="report a missing engine instead of installing it")
    p.add_argument("--no-keys", action="store_true", help="skip the keys check (it calls each service once, free)")
    p = sub.add_parser("init", help="set up the explainers folder")
    p.add_argument("--path", required=True)
    p.add_argument("--results-dir")
    p = sub.add_parser("new", help="start a new video")
    p.add_argument("slug")
    p.add_argument("--title", required=True)
    p = sub.add_parser("where", help="print a video's folders and the newest film folder of each language")
    p.add_argument("slug")
    p = sub.add_parser("keys", help="show, check or save the API keys")
    p.add_argument("action", nargs="?", choices=["check", "paste"])
    p.add_argument("service", nargs="?", choices=sorted(keys.SERVICES))
    p = sub.add_parser("spend", help="print what a video has spent against its cap")
    p.add_argument("slug")
    p.add_argument("--cap", type=float, help="lower the cap for this run (never raises video.yaml's)")
    for name, text in (("sources", "check every citation against sources.md"),
                       ("script", "check length, scenes and chapters"),
                       ("names", "find banned terms and words everywhere a viewer meets words"),
                       ("numbers", "find numbers that are not in the on-screen table (end a code line with `// numbers-ok` to exempt its literals)")):
        p = sub.add_parser(name, help=text)
        p.add_argument("action", choices=["check"])
        p.add_argument("slug")
        if name == "script":
            p.add_argument("--lang", help="language code; default is the primary language")
    p = sub.add_parser("narration", help="extract the narration, record takes, check and pick them")
    p.add_argument("action", choices=["extract", "voices", "sample", "record", "check", "use"])
    p.add_argument("slug", nargs="?")
    p.add_argument("n", nargs="?", type=int, help="scene number (record, use)")
    p.add_argument("--lang", help="language code; default is the primary language")
    p.add_argument("--voice", help="voice id (record); default is video.yaml's")
    p.add_argument("--voice-ids", nargs="+", default=[], help="voice ids to hear (sample)")
    p.add_argument("--line", help="the line to hear (sample)")
    p.add_argument("--speed", type=float)
    p.add_argument("--respell", action="store_true", help="send the script's Pronunciation respellings (record)")
    p.add_argument("--take", type=int, help="the take to pin (use); default is the newest")
    p.add_argument("--cap", type=float, help="lower the cap for this run (never raises video.yaml's)")
    p = sub.add_parser("timeline", help="cut the chosen takes into paragraphs and write timeline.json")
    p.add_argument("slug")
    p.add_argument("--lang", help="language code; default is the primary language")
    p = sub.add_parser("cues", help="check that every phrase the scene code is timed to is still narrated")
    p.add_argument("action", choices=["check"])
    p.add_argument("slug")
    p.add_argument("scenes", nargs="*", type=int, help="only these scene numbers")
    p.add_argument("--lang", help="language code; default is the primary language")
    p.add_argument("--all", action="store_true", help="list every phrase per scene")
    p = sub.add_parser("transcribe", help="hear each scene's take and list the words that differ from the script")
    p.add_argument("slug")
    p.add_argument("--lang")
    p = sub.add_parser("transcribe-film", help="hear a finished film and compare it with the whole script")
    p.add_argument("slug")
    p.add_argument("mp4", nargs="?", help="the film; default is the language's newest video.mp4")
    p.add_argument("--lang")
    p = sub.add_parser("typecheck", help="type-check a video's scene code against the kit")
    p.add_argument("slug")
    p = sub.add_parser("studio", help="open Remotion Studio on a video")
    p.add_argument("slug")
    p.add_argument("--lang", help="language code; default is the primary language")
    p = sub.add_parser("stills", help="render stills of one scene, tiled four to a sheet, into the work folder")
    p.add_argument("slug")
    p.add_argument("scene", type=int)
    p.add_argument("frames", nargs="*", type=int, help="frames relative to the scene's start")
    p.add_argument("--lang", help="language code; default is the primary language")
    p.add_argument("--cues", action="store_true", help="one still just after every phrase the scene is timed to")
    p.add_argument("--after", type=int, default=14, help="frames after each cue (default 14)")
    p.add_argument("--every", type=int, help="one still every N frames")
    p = sub.add_parser("strings", help="find on-screen strings not ready for translation")
    p.add_argument("action", choices=["check"])
    p.add_argument("slug")
    p = sub.add_parser("render", help="render the film (rough, final), redo its sound (audio), mix a music bed or make contact sheets")
    p.add_argument("slug")
    p.add_argument("what", choices=["rough", "final", "audio", "music", "sheets"])
    p.add_argument("bed", nargs="?", help="the music file (music)")
    p.add_argument("--lang", help="language code; default is the primary language")
    p.add_argument("--as", dest="name", help="write <name>.mp4 instead of video.mp4 in the film folder, leaving the "
                   "published file alone (music, audio, sheets: use that round)")
    p.add_argument("--replace", action="store_true",
                   help="overwrite the published film (final, audio, music); without it they refuse to")
    p = sub.add_parser("measure", help="print a film's length, integrated loudness and true peak")
    p.add_argument("mp4", help="a file, or a video's name for its newest finished film")
    p.add_argument("--lang", help="with a video's name: the language; default is the primary language")
    p.add_argument("--as", dest="name", help="with a video's name: the round rendered with --as <name>")
    p = sub.add_parser("art", help="make one picture from plan.md's Pictures section (paid)")
    p.add_argument("slug")
    p.add_argument("name")
    p.add_argument("--cap", type=float, help="lower the cap for this run (never raises video.yaml's)")
    p = sub.add_parser("music", help="make one music bed with Lyria (paid)")
    p.add_argument("slug")
    p.add_argument("n", type=int, help="bed number")
    p.add_argument("prompt", help="what the music is like")
    p.add_argument("--cap", type=float, help="lower the cap for this run (never raises video.yaml's)")
    p = sub.add_parser("commons", help="search Wikimedia Commons, or download a public-domain or CC0 image")
    p.add_argument("action", choices=["search", "get"])
    p.add_argument("target", help="the search words (search) or the video's name (get)")
    p.add_argument("title", nargs="?", help="the file title (get)")
    p = sub.add_parser("blender", help="run a video's Blender script: a still, or the whole clip")
    p.add_argument("slug")
    p.add_argument("script")
    p.add_argument("mode", choices=["still", "render"])
    p.add_argument("--frame", type=int, help="the frame a still shows (default 0)")
    p.add_argument("--lang", help="language code; default is the primary language")
    p = sub.add_parser("notes", help="open the notes page on a finished film (serve), or list the notes left on it")
    p.add_argument("slug")
    p.add_argument("action", nargs="?", choices=["serve"])
    p.add_argument("--video", help="the film to show; default is the newest film of the language (any film folder, "
                   "or a rough cut)")
    p.add_argument("--lang", help="language code; default is the primary language")
    p.add_argument("--port", type=int, default=notes.PORT, help=f"default {notes.PORT}")
    p.add_argument("--open", action="store_true", help="open the page in the browser")
    p.add_argument("--json", action="store_true", help="print the notes as JSON (when listing)")
    p = sub.add_parser("youtube", help="the YouTube package: captions, description and pinned comment, thumbnails, page")
    p.add_argument("slug")
    p.add_argument("what", choices=["captions", "description", "thumbs", "page", "all"])
    p.add_argument("--lang", help="language code; default is the primary language")
    p.add_argument("--frame", type=float, action="append",
                   help="a second of the finished film to save as a picture for the thumbnails (thumbs; repeat for more)")
    p = sub.add_parser("tidy", help="move a results folder of the flat layout (before 0.2.0) into film folders")
    p.add_argument("slug")
    p.add_argument("--apply", action="store_true", help="make the moves (without it, only list them)")
    return parser


def main(argv: list[str] | None = None, parser: argparse.ArgumentParser | None = None,
         handlers: dict | None = None) -> int:
    # UTF-8 whatever the locale: on Windows a piped stdout is cp1252, so an accented folder name ("Vídeos") reached the
    # caller as bytes it could not read. Line-buffered so a background run's progress shows as it is printed.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
        except AttributeError:  # a replaced stream without reconfigure (some test captures)
            pass
    args = (parser or build_parser()).parse_args(argv)
    try:
        return (handlers or HANDLERS)[args.command](args)
    except EVError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
