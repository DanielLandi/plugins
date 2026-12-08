"""The curl-to-bash installers: the new one, and the old `batatais` URL that now forwards to it.

Both read their files from BUILDING_RECONSTRUCTION_BASE_URL, so a file:// URL to this checkout tests them
without the network.
"""
import shutil
import subprocess
import sys

import pytest

from conftest import REPO

pytestmark = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash") or not shutil.which("curl"),
                                reason="the installers are bash + curl scripts")

SKILL = REPO / "building-reconstruction" / "skills" / "reconstruct-building"
ALIAS_SKILL = REPO / "batatais" / "skills" / "recreate-batatais-scene" / "SKILL.md"


def _run(script, home, *args, cwd=None):
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(home),
           "BUILDING_RECONSTRUCTION_BASE_URL": REPO.as_uri()}
    return subprocess.run(["bash", str(REPO / script), *args], cwd=cwd or home, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


def _skill_files():
    files = sorted(p.relative_to(SKILL) for p in SKILL.rglob("*") if p.is_file())
    assert len(files) > 1, "the skill has its SKILL.md and reference files"
    return files


def _assert_new_skill(dest):
    for rel in _skill_files():
        assert (dest / rel).read_bytes() == (SKILL / rel).read_bytes(), rel


def test_all_installs_every_file_everywhere(tmp_path):
    r = _run("building-reconstruction/install.sh", tmp_path, "--all")
    assert r.returncode == 0, r.stderr
    for cli in (".claude", ".gemini", ".codex"):
        _assert_new_skill(tmp_path / cli / "skills" / "reconstruct-building")
        assert not (tmp_path / cli / "skills" / "recreate-batatais-scene").exists()


def test_auto_installs_only_where_a_cli_exists(tmp_path):
    (tmp_path / ".codex").mkdir()
    r = _run("building-reconstruction/install.sh", tmp_path)
    assert r.returncode == 0, r.stderr
    _assert_new_skill(tmp_path / ".codex" / "skills" / "reconstruct-building")
    assert not (tmp_path / ".claude").exists() and not (tmp_path / ".gemini").exists()


def test_an_old_batatais_copy_is_replaced_by_the_alias(tmp_path):
    old = tmp_path / ".codex" / "skills" / "recreate-batatais-scene" / "SKILL.md"
    old.parent.mkdir(parents=True)
    old.write_text("the old self-contained recipe\n", encoding="utf-8")
    r = _run("building-reconstruction/install.sh", tmp_path, "--codex")
    assert r.returncode == 0, r.stderr
    assert old.read_bytes() == ALIAS_SKILL.read_bytes()


def test_old_batatais_url_forwards_and_installs_both(tmp_path):
    r = _run("batatais/install.sh", tmp_path, "--claude")
    assert r.returncode == 0, r.stderr
    assert "renamed" in r.stdout
    skills = tmp_path / ".claude" / "skills"
    _assert_new_skill(skills / "reconstruct-building")
    assert (skills / "recreate-batatais-scene" / "SKILL.md").read_bytes() == ALIAS_SKILL.read_bytes()


def test_project_mode_installs_into_the_working_folder(tmp_path):
    project = tmp_path / "work"
    project.mkdir()
    r = _run("batatais/install.sh", tmp_path, "--project", cwd=project)
    assert r.returncode == 0, r.stderr
    for root in (project / ".claude" / "skills", project / "skills"):
        _assert_new_skill(root / "reconstruct-building")
        assert (root / "recreate-batatais-scene" / "SKILL.md").is_file()
    assert not (tmp_path / ".claude").exists()


def test_unknown_option_is_refused(tmp_path):
    r = _run("building-reconstruction/install.sh", tmp_path, "--everywhere")
    assert r.returncode == 2 and "--everywhere" in r.stderr
    assert not any(tmp_path.iterdir())


def test_help_names_the_options(tmp_path):
    r = _run("building-reconstruction/install.sh", tmp_path, "--help")
    assert r.returncode == 0
    for opt in ("--claude", "--gemini", "--codex", "--all", "--project", "--batatais-alias"):
        assert opt in r.stdout
