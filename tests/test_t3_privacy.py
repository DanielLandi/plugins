"""terrain-3d is public: no place, property, owner or file name from the private projects it came from, no home paths,
emails, tokens or precise coordinates. The denylist is local and gitignored (`.private-terms-terrain.txt`)."""
import os
import re
import warnings

import pytest

from conftest import REPO
from t3_helpers import T3
from test_ev_privacy import _patterns, _text

TERMS_FILE = REPO / ".private-terms-terrain.txt"
ATTRIBUTION = {T3 / ".claude-plugin/plugin.json", T3 / "plugin.json", T3 / "LICENSE"}
SKIP_DIRS = {"node_modules", ".venv", "__pycache__", ".pytest_cache"}
# The README's "Made with this plugin" section links the two places the owner published on their own site (approved
# 2026-12-08). Only that section of that one file is exempt; the names stay blocked everywhere else.
SHOWCASE = re.compile(r"^## Made with this plugin\n.*?(?=^## )", re.M | re.S)
PUBLIC = re.compile(r"github\.com/DanielLandi/plugins|DanielLandi/plugins|@daniellandi\b|marketplace (?:add|update) \w+")
GENERIC = [
    (re.compile(r"/Users/|/home/[a-z]|[A-Za-z]:\\\\Users\\\\|/private/tmp"), "an absolute home path"),
    (re.compile(r"[\w.+-]+@(?!example\.(?:com|org)\b)[A-Za-z][\w-]*(?:\.[\w-]+)*\.[A-Za-z]{2,}\b"), "an email address"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[bp]-[A-Za-z0-9-]{10,})"), "a token"),
    # A latitude and longitude with three or more decimals (about 100 m or finer), with or without a sign, comma,
    # degree mark or hemisphere letter. Public examples in the plugin use two decimals at most.
    (re.compile(r"(?<![\w.])[-−]?(?:[1-8]\d|[1-9])\.\d{3,}°?\s*[NS]?\s*[,;]?\s+[-−]?(?:1[0-7]\d|[1-9]\d?)\.\d{3,}°?\s*[EW]?"
                r"(?![\w.])"), "a precise coordinate pair"),
]


def _files():
    for f in sorted(T3.rglob("*")):
        if f.is_file() and not SKIP_DIRS & set(f.relative_to(T3).parts):
            yield f
    tests = REPO / "tests"
    yield from sorted([*tests.glob("test_t3_*.py"), *tests.glob("t3_*.py")])


def _terms():
    if not TERMS_FILE.is_file():
        if os.environ.get("T3_PUBLISH"):
            pytest.fail(f"{TERMS_FILE.name} is missing: the publish check needs the denylist")
        warnings.warn(f"{TERMS_FILE.name} missing: the denylist scan is skipped (generic checks still run)")
        return []
    return _patterns(TERMS_FILE.read_text(encoding="utf-8").splitlines())


def _hits(files, terms):
    hits = []
    for f in files:
        if f in ATTRIBUTION:
            continue
        text = PUBLIC.sub("", _text(f)[0])
        if f == T3 / "README.md":
            text = SHOWCASE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
        name = f.relative_to(REPO) if f.is_relative_to(REPO) else f
        # Name the file and the line, never the term: the denylist itself stays private.
        for t in terms:
            if m := t.search(text):
                hits.append(f"{name}:{text.count(chr(10), 0, m.start()) + 1}")
    return hits


def test_denylist_is_gitignored():
    import subprocess
    r = subprocess.run(["git", "check-ignore", "-q", TERMS_FILE.name], cwd=REPO)
    assert r.returncode == 0, f"{TERMS_FILE.name} must be listed in .gitignore"


def test_no_private_terms():
    assert _hits(_files(), _terms()) == []


def test_tests_and_plugin_are_scanned():
    names = {f.name for f in _files()}
    assert {"t3_helpers.py", "test_t3_privacy.py", "test_t3_region.py"} <= names
    assert {"SKILL.md", "model_region.py", "cycle-physics.js", "README.md", "CREDITS.md"} <= names


def test_no_paths_emails_tokens_or_coordinates():
    hits = []
    for f in _files():
        if f.name == "test_t3_privacy.py":
            continue  # it spells out the patterns it looks for; the denylist scan still covers it
        text, is_text = _text(f)
        if not is_text:
            continue
        for pattern, what in GENERIC:
            if f in ATTRIBUTION and what == "an email address":
                continue
            if m := pattern.search(text):
                hits.append(f"{f.relative_to(REPO)}: {what} ({m.group(0)[:40]})")
    assert hits == []


def test_coordinate_check_bites():
    pattern = next(p for p, what in GENERIC if what == "a precise coordinate pair")
    for text in ("-12.345678 -45.678901", "12.3456, -45.6789", "12.345° S, 45.678° W", "at 1.2345 23.4567"):
        assert pattern.search(text), text
    for text in ("-21.37 -45.51", "v(0, 0.785, -0.315)", "version 1.0.534", "x 0.5 0.25"):
        assert not pattern.search(text), text


def test_scan_catches_a_planted_term(tmp_path):
    if not TERMS_FILE.is_file():
        pytest.skip("needs the local denylist")
    term = next(t.strip() for t in TERMS_FILE.read_text(encoding="utf-8").splitlines() if t.strip())
    planted = tmp_path / "planted.md"  # never inside the plugin: an interrupted run must not leave it there
    planted.write_text(f"a line with {term} in it\n", encoding="utf-8")
    hits = _hits([planted], _terms())
    assert hits and term not in hits[0]


def test_only_the_readme_showcase_is_exempt(tmp_path):
    showcase = "## Made with this plugin\n\n[Secret Farm](https://example.org/x/)\n\n## Install\nSecret Farm\n"
    other = tmp_path / "notes.md"
    other.write_text(showcase, encoding="utf-8")
    terms = _patterns(["Secret Farm"])
    assert _hits([other], terms) == [f"{other}:3"]  # another file: the showcase gives no cover
    assert SHOWCASE.sub("", showcase) == "## Install\nSecret Farm\n"  # the README: only the section goes
