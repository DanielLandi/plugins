from conftest import REPO

EV = REPO / "explainer-videos"


def _read(p):
    return (EV / p).read_text(encoding="utf-8")


def test_required_files_exist():
    for name in ("LICENSE", "README.md", "CHANGELOG.md", "SECURITY.md", "THIRD_PARTY_NOTICES.md", ".gitattributes",
                 ".gitignore"):
        assert (EV / name).is_file(), name


def test_licence_and_notices():
    assert _read("LICENSE").startswith("MIT License")
    assert "Remotion" in _read("THIRD_PARTY_NOTICES.md")


def test_readme_says_remotion_licence_and_install():
    readme = _read("README.md")
    head = readme[:2500]
    assert "Remotion" in head and "licen" in head.lower()
    for must in ("/plugin marketplace add DanielLandi/plugins", "/plugin install explainer-videos@daniellandi",
                 "doctor", "ElevenLabs", "Gemini", "macOS"):
        assert must in readme, must


def test_gitattributes_and_ignore():
    assert "*.py text eol=lf" in _read(".gitattributes")
    ignore = _read(".gitignore")
    for must in ("node_modules/", ".env*"):
        assert must in ignore


def test_root_docs_mention_plugin():
    assert "explainer-videos" in (REPO / "README.md").read_text(encoding="utf-8")
    agents = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    assert "## explainer-videos" in agents and "EV_PUBLISH" in agents
    services = (REPO / "SERVICES.md").read_text(encoding="utf-8")
    for must in ("explainer-videos/scripts/explainer", "ElevenLabs", "Gemini", "Wikimedia Commons"):
        assert must in services, must


def test_gitattributes_name_only_folders_the_plugin_has():
    for line in _read(".gitattributes").splitlines():
        pattern = line.split()[0] if line.strip() else ""
        if "/" in pattern:
            assert (EV / pattern.split("/")[0]).is_dir(), line


def test_root_agents_md_is_wrapped_at_120_characters():
    lines = (REPO / "AGENTS.md").read_text(encoding="utf-8").splitlines()
    assert [i for i, line in enumerate(lines, 1) if len(line) > 120] == []
