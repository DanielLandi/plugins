"""terrain-3d packaging: the manifests, the marketplace entry and the script agree; the command line runs."""
import json
import os
import re
import subprocess
import sys
import tomllib

from conftest import REPO
from t3_helpers import ENTRY, T3, load_cli
from test_ev_packaging import _text_io_misses

VERSION = "0.1.1"


def _inline(script):
    block = re.search(r"# /// script\n(.*?)# ///", script.read_text(encoding="utf-8"), re.S).group(1)
    return tomllib.loads("\n".join(l[2:] if l.startswith("# ") else "" for l in block.splitlines()))


def _name(requirement):
    return re.match(r"[A-Za-z0-9_.-]+", requirement).group(0).lower()


def test_versions_agree():
    claude = json.loads((T3 / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    portable = json.loads((T3 / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((REPO / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    entry = next(p for p in market["plugins"] if p["name"] == "terrain-3d")
    assert claude["name"] == portable["name"] == "terrain-3d"
    assert claude["version"] == portable["version"] == entry["version"] == load_cli().__version__ == VERSION
    assert entry["source"] == "./terrain-3d"
    assert claude["description"] == portable["description"]


def test_root_readme_lists_the_plugin():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "[`terrain-3d`](./terrain-3d)" in readme and "/plugin install terrain-3d@daniellandi" in readme


def test_both_scripts_declare_the_same_deps_and_the_root_env_has_them():
    entry, region = _inline(ENTRY), _inline(T3 / "scripts/model_region.py")
    assert entry == region
    project = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    names = {_name(d) for d in project["project"]["dependencies"]}
    assert {_name(d) for d in entry["dependencies"]} <= names
    assert "terrain-3d/scripts" in project["tool"]["pytest"]["ini_options"]["pythonpath"]


def test_help_and_version_run():
    r = subprocess.run([sys.executable, str(ENTRY), "--help"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "region" in r.stdout and "bicycle" in r.stdout
    r = subprocess.run([sys.executable, str(ENTRY), "--version"], capture_output=True, text=True, encoding="utf-8")
    assert r.stdout.strip() == f"terrain-3d {VERSION}"


def test_region_help_lists_the_study_options():
    r = subprocess.run([sys.executable, str(ENTRY), "region", "--help"], capture_output=True, text=True,
                       encoding="utf-8")
    for option in ("--width-m", "--cell-m", "--brazil-2021", "--land-use", "--imagery", "--class-only", "--no-canopy"):
        assert option in r.stdout, option


def test_every_subcommand_has_a_handler():
    cli = load_cli()
    sub = next(a for a in cli.build_parser()._actions if a.dest == "command")
    assert set(sub.choices) == cli.HANDLERS
    for argv in (["region", "1", "2", "x"], ["bicycle", "copy", "x"], ["bicycle", "test"], ["bicycle", "example"],
                 ["paths"]):
        assert callable(cli.build_parser().parse_args(argv).handler), argv


def test_region_rejects_bad_combinations_before_any_download(tmp_path):
    out = tmp_path / "study"
    r = subprocess.run([sys.executable, str(ENTRY), "region", "10", "20", str(out), "--width-m", "1000",
                        "--cell-m", "300"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2 and "divisible by cell size" in r.stderr and not out.exists()
    r = subprocess.run([sys.executable, str(ENTRY), "region", "10", "20", str(out), "--class-only",
                        "--imagery-date", "2025-01-01"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2 and "one optical mode" in r.stderr


def test_cli_prints_utf8_even_when_the_locale_is_not(tmp_path):
    # On Windows a piped stderr uses the ANSI code page (cp1252), so the en dash in "2–500 cells" reached a caller
    # reading UTF-8 as the byte 0x96 and it got nothing (stderr None). PYTHONIOENCODING simulates it.
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    r = subprocess.run([sys.executable, str(ENTRY), "region", "10", "20", str(tmp_path / "study"), "--width-m", "1000",
                        "--cell-m", "300"], capture_output=True, env=env)
    assert r.returncode == 2 and "2–500 cells" in r.stderr.decode("utf-8")


def test_text_io_names_encoding():
    files = sorted((T3 / "scripts").rglob("*.py"))
    assert len(files) == 2
    # rasterio.open reads rasters, not text: hide it from the shared check, which flags any `x.open(...)`.
    misses = [f"{f.relative_to(T3)}:{n}" for f in files
              for n in _text_io_misses(f.read_text(encoding="utf-8").replace("rasterio.open(", "rasterio.open_("))]
    assert misses == []


def test_entry_sets_dont_write_bytecode():
    src = ENTRY.read_text(encoding="utf-8")
    assert src.index("sys.dont_write_bytecode = True") < src.index("import model_region")
