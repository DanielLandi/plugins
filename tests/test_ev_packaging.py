import json
import re
import tomllib

from conftest import REPO

EV = REPO / "explainer-videos"


def _inline(script):
    block = re.search(r"# /// script\n(.*?)# ///", script.read_text(encoding="utf-8"), re.S).group(1)
    return tomllib.loads("\n".join(l[2:] if l.startswith("# ") else "" for l in block.splitlines()))


def _subcommands(parser):
    return next(a for a in parser._actions if a.dest == "command").choices


def test_versions_agree():
    import explainer
    plugin = json.loads((EV / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    market = json.loads((REPO / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    entry = next(p for p in market["plugins"] if p["name"] == "explainer-videos")
    assert plugin["name"] == "explainer-videos"
    assert plugin["version"] == entry["version"] == explainer.__version__ == "0.1.1"
    assert entry["source"] == "./explainer-videos" and entry["category"] == "education"


def test_inline_deps_are_in_root_pyproject():
    toml = _inline(EV / "scripts/explainer-videos.py")
    project = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert set(toml["dependencies"]) <= set(project["dependencies"])
    assert toml["requires-python"] == project["requires-python"]


def test_pytest_config_knows_the_engine_marker():
    cfg = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["pytest"]["ini_options"]
    assert "explainer-videos/scripts" in cfg["pythonpath"]
    assert any(m.startswith("engine:") for m in cfg["markers"])
    assert "not engine" in cfg["addopts"] and "not studio" in cfg["addopts"]


def test_help_runs(run_ev):
    r = run_ev("--help")
    assert r.returncode == 0 and "explainer-videos" in r.stdout


def test_version_and_doctor_first_line(run_ev):
    assert run_ev("--version").stdout.strip().endswith("0.1.1")
    r = run_ev("doctor", "--no-install", "--no-keys")
    assert r.stdout.splitlines()[0] == "ok   explainer-videos 0.1.1"


def test_error_is_one_line(run_ev):
    r = run_ev("no-such")
    assert r.returncode == 2 and r.stderr.count("\n") <= 2


def test_ev_error_prints_one_line(capsys):
    from explainer import cli
    from explainer.errors import EVError

    def boom(args):
        raise EVError("nothing here")
    assert cli.main(["doctor"], handlers={"doctor": boom}) == 2
    assert capsys.readouterr().err == "error: nothing here\n"


def test_entry_sets_dont_write_bytecode():
    src = (EV / "scripts" / "explainer-videos.py").read_text(encoding="utf-8")
    assert src.index("sys.dont_write_bytecode = True") < src.index("from explainer")


def test_every_subcommand_has_handler():
    from explainer import cli
    assert set(_subcommands(cli.build_parser())) == set(cli.HANDLERS)


def _text_io_misses(source: str) -> list[int]:
    """Lines of text reads/writes and text subprocesses that do not name their encoding."""
    import ast
    misses = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = getattr(func, "attr", getattr(func, "id", ""))
        keys = {k.arg for k in node.keywords}
        mode_kw = next((k.value.value for k in node.keywords if k.arg == "mode" and isinstance(k.value, ast.Constant)), None)
        if name == "open" and isinstance(func, ast.Name):
            mode = node.args[1].value if len(node.args) > 1 and isinstance(node.args[1], ast.Constant) else mode_kw
        elif name == "open" and isinstance(func, ast.Attribute) and not (
                isinstance(func.value, ast.Name) and func.value.id in {"os", "io", "codecs", "tarfile", "gzip", "webbrowser", "ledger"}):
            mode = node.args[0].value if node.args and isinstance(node.args[0], ast.Constant) else mode_kw
        else:
            mode = "b"
        text_open = name == "open" and "b" not in str(mode or "r")
        text_run = name in ("run", "Popen", "check_output") and keys & {"text", "universal_newlines"}
        if (name in ("read_text", "write_text") or text_run or text_open) and "encoding" not in keys:
            misses.append(node.lineno)
    return misses


def test_the_encoding_check_reads_open_modes_right():
    sample = "\n".join(["open(p)", "open(p, 'rb')", "p.open()", "p.open('rb')", "os.open(p, 0)",
                        "subprocess.Popen(c, text=True)", "subprocess.check_output(c)", "p.read_text()",
                        "open(p, 'w', encoding='utf-8')"])
    assert _text_io_misses(sample) == [1, 3, 6, 8]


def test_text_io_names_encoding():
    files = sorted((EV / "scripts").rglob("*.py"))
    assert files
    misses = [f"{f.relative_to(EV)}:{n}" for f in files for n in _text_io_misses(f.read_text(encoding="utf-8"))]
    assert misses == []
