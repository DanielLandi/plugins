"""The curl-to-shell installer for the reconstruct-building skill.

It reads its files from BUILDING_RECONSTRUCTION_BASE_URL, so a file:// URL to this checkout tests it without the
network. HAIK's old Batatais installer URL redirects here and is run as `curl ... | sh` with no arguments, so the
script must also work when piped to a plain POSIX sh (dash where available).
"""
import shutil
import subprocess
import sys

import pytest

from conftest import REPO

pytestmark = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash") or not shutil.which("curl"),
                                reason="the installer is a shell + curl script")

SCRIPT = REPO / "building-reconstruction" / "install.sh"
SKILL = REPO / "building-reconstruction" / "skills" / "reconstruct-building"
OLD_NAME = "recreate-batatais-scene"


def _env(home):
    return {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(home),
            "BUILDING_RECONSTRUCTION_BASE_URL": REPO.as_uri()}


def _run(home, *args, cwd=None):
    return subprocess.run(["bash", str(SCRIPT), *args], cwd=cwd or home, env=_env(home),
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


def _pipe(shell, home):
    """`curl ... | <shell>`: the script arrives on stdin, with no arguments."""
    return subprocess.run([shell], input=SCRIPT.read_text(encoding="utf-8"), cwd=home, env=_env(home),
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


def _skill_files():
    files = sorted(p.relative_to(SKILL) for p in SKILL.rglob("*") if p.is_file())
    assert len(files) > 1, "the skill has its SKILL.md and reference files"
    return files


def _assert_new_skill(dest):
    for rel in _skill_files():
        assert (dest / rel).read_bytes() == (SKILL / rel).read_bytes(), rel


def test_all_installs_every_file_everywhere(tmp_path):
    r = _run(tmp_path, "--all")
    assert r.returncode == 0, r.stderr
    for cli in (".claude", ".gemini", ".codex"):
        _assert_new_skill(tmp_path / cli / "skills" / "reconstruct-building")
        assert not (tmp_path / cli / "skills" / OLD_NAME).exists()


def test_auto_installs_only_where_a_cli_exists(tmp_path):
    (tmp_path / ".codex").mkdir()
    r = _run(tmp_path)
    assert r.returncode == 0, r.stderr
    _assert_new_skill(tmp_path / ".codex" / "skills" / "reconstruct-building")
    assert not (tmp_path / ".claude").exists() and not (tmp_path / ".gemini").exists()


@pytest.mark.parametrize("flag, clis", [("--claude", [".claude"]), ("--gemini", [".gemini"]), ("--codex", [".codex"]),
                                        ("--all", [".claude", ".gemini", ".codex"])])
def test_each_cli_flag_installs_only_there(tmp_path, flag, clis):
    assert not (REPO / "batatais").exists(), "the installer must not need the removed batatais/ folder"
    r = _run(tmp_path, flag)
    assert r.returncode == 0, r.stderr
    for cli in (".claude", ".gemini", ".codex"):
        dest = tmp_path / cli / "skills" / "reconstruct-building"
        if cli in clis:
            _assert_new_skill(dest)
        else:
            assert not dest.exists()


@pytest.mark.parametrize("shell", ["sh", "dash"])
def test_piped_to_sh_with_no_arguments(tmp_path, shell):
    if not shutil.which(shell):
        pytest.skip(f"{shell} is not installed")
    (tmp_path / ".claude").mkdir()
    r = _pipe(shell, tmp_path)
    assert r.returncode == 0, r.stderr
    _assert_new_skill(tmp_path / ".claude" / "skills" / "reconstruct-building")
    assert not (tmp_path / ".codex").exists() and not (tmp_path / ".gemini").exists()


def test_an_old_batatais_copy_is_removed(tmp_path):
    old = tmp_path / ".codex" / "skills" / OLD_NAME
    old.mkdir(parents=True)
    (old / "SKILL.md").write_text("the old self-contained recipe\n", encoding="utf-8")
    r = _run(tmp_path, "--codex")
    assert r.returncode == 0, r.stderr
    assert not old.exists()
    assert OLD_NAME in r.stdout
    _assert_new_skill(tmp_path / ".codex" / "skills" / "reconstruct-building")


def test_project_mode_installs_into_the_working_folder(tmp_path):
    project = tmp_path / "work"
    project.mkdir()
    r = _run(tmp_path, "--project", cwd=project)
    assert r.returncode == 0, r.stderr
    for root in (project / ".claude" / "skills", project / "skills"):
        _assert_new_skill(root / "reconstruct-building")
        assert not (root / OLD_NAME).exists()
    assert not (tmp_path / ".claude").exists()


@pytest.mark.parametrize("opt", ["--everywhere", "--batatais-alias"])
def test_unknown_option_is_refused(tmp_path, opt):
    r = _run(tmp_path, opt)
    assert r.returncode == 2 and opt in r.stderr
    assert not any(tmp_path.iterdir())


def test_help_names_the_options(tmp_path):
    r = _run(tmp_path, "--help")
    assert r.returncode == 0
    for opt in ("--claude", "--gemini", "--codex", "--all", "--project"):
        assert opt in r.stdout
    assert "batatais" not in r.stdout
