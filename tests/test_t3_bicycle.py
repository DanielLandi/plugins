"""The portable bicycle: `bicycle copy` places the modules safely, and its own Node tests pass."""
import re
import shutil
import subprocess
import sys

import pytest

from t3_helpers import ENTRY, T3, load_cli

BICYCLE = T3 / "bicycle"
node = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")


def _run(*args):
    return subprocess.run([sys.executable, str(ENTRY), *args], capture_output=True, text=True, encoding="utf-8")


def test_the_modules_and_their_tests_are_there():
    cli = load_cli()
    for name in (*cli.BICYCLE_MODULES, *cli.BICYCLE_TESTS, "example.mjs", "package.json", "README.md", "DYNAMICS.md"):
        assert (BICYCLE / name).is_file(), name


def test_copy_places_the_modules_and_refuses_to_overwrite_changes(tmp_path):
    page = tmp_path / "my page"
    r = _run("bicycle", "copy", str(page))
    assert r.returncode == 0, r.stderr
    for name in load_cli().BICYCLE_MODULES:
        assert (page / name).read_bytes() == (BICYCLE / name).read_bytes()
    assert _run("bicycle", "copy", str(page)).returncode == 0  # same files: nothing to protect
    (page / "cyclist.js").write_text("// edited\n", encoding="utf-8")
    r = _run("bicycle", "copy", str(page))
    assert r.returncode == 2 and "cyclist.js" in r.stderr and "--force" in r.stderr
    assert (page / "cyclist.js").read_text(encoding="utf-8") == "// edited\n"
    assert _run("bicycle", "copy", str(page), "--force").returncode == 0
    assert (page / "cyclist.js").read_bytes() == (BICYCLE / "cyclist.js").read_bytes()


def test_modules_import_only_each_other():
    for name in load_cli().BICYCLE_MODULES:
        text = (BICYCLE / name).read_text(encoding="utf-8")
        for spec in re.findall(r"""^\s*import .*?from ['"]([^'"]+)['"]""", text, flags=re.M):
            assert spec.startswith("./"), f"{name} imports {spec}"


@node
def test_bicycle_tests_pass():
    r = _run("bicycle", "test")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]


@node
def test_example_runs():
    r = _run("bicycle", "example")
    assert r.returncode == 0 and r.stdout.count("km/h") == 3
