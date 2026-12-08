"""building-reconstruction and its `batatais` alias are public: no home paths, emails, tokens or denylisted terms.

The named site in the worked example (a public church, its squares and streets) is public on purpose. The local,
gitignored `.private-terms.txt` (see test_mv_privacy.py) adds the maintainer's private terms; without it only the
generic checks run.
"""
import os
import re
import warnings

import pytest

from conftest import REPO

ROOTS = [REPO / "building-reconstruction", REPO / "batatais"]
TERMS_FILE = REPO / ".private-terms.txt"
# The maintainer's public attribution in the manifests.
ATTRIBUTION = {"plugin.json"}
PUBLIC = re.compile(r"github\.com/DanielLandi/plugins|DanielLandi/plugins|@daniellandi\b|marketplace (?:add|update) \w+")
GENERIC = [
    (re.compile(r"/Users/|/home/[a-z]|[A-Za-z]:\\\\Users\\\\|/private/tmp"), "an absolute home path"),
    (re.compile(r"[\w.+-]+@(?!example\.(?:com|org)\b)[A-Za-z][\w-]*(?:\.[\w-]+)*\.[A-Za-z]{2,}\b"), "an email address"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[bp]-[A-Za-z0-9-]{10,})"), "a token"),
]


def _files():
    for root in ROOTS:
        yield from sorted(f for f in root.rglob("*") if f.is_file())
    yield from sorted((REPO / "tests").glob("test_br_*.py"))


def _terms():
    if not TERMS_FILE.is_file():
        if os.environ.get("MV_PUBLISH"):
            pytest.fail(f"{TERMS_FILE.name} is missing: the publish check needs the denylist")
        warnings.warn(f"{TERMS_FILE.name} missing: the denylist scan is skipped (generic checks still run)")
        return []
    terms = [t.strip() for t in TERMS_FILE.read_text(encoding="utf-8").splitlines() if t.strip()]
    return [re.compile(rf"(?<![a-z]){re.escape(t)}(?![a-z])", re.I) for t in terms]


def test_scan_covers_the_plugin_the_alias_and_these_tests():
    names = {f.name for f in _files()}
    assert {"SKILL.md", "install.sh", "README.md", "test_br_privacy.py", "test_br_install.py"} <= names


def test_no_paths_emails_or_tokens():
    hits = []
    for f in _files():
        if f.name == "test_br_privacy.py":
            continue  # it spells out the patterns it looks for
        text = f.read_text(encoding="utf-8")
        for pattern, what in GENERIC:
            if m := pattern.search(text):
                hits.append(f"{f.relative_to(REPO)}: {what} ({m.group(0)[:40]})")
    assert hits == []


def test_no_private_terms():
    terms = _terms()
    hits = []
    for f in _files():
        if f.name in ATTRIBUTION:
            continue
        text = PUBLIC.sub("", f.read_text(encoding="utf-8"))
        hits += [f"{f.relative_to(REPO)}: {m.group(0)}" for t in terms for m in [t.search(text)] if m]
    assert hits == []
