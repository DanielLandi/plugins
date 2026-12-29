"""building-reconstruction: manifests, skills and docs. It replaced `batatais`, which is gone with no alias."""
import json
import re

from conftest import REPO

BR = REPO / "building-reconstruction"
SKILL = BR / "skills" / "reconstruct-building"
EXAMPLE = SKILL / "references" / "example-batatais.md"

BR_VERSION = "1.1.0"


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _entry(name):
    return next(p for p in _json(REPO / ".claude-plugin/marketplace.json")["plugins"] if p["name"] == name)


def _frontmatter(path):
    text = path.read_text(encoding="utf-8")
    block = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
    return dict(line.split(": ", 1) for line in block.splitlines())


def test_versions_agree():
    entry = _entry("building-reconstruction")
    for manifest in (BR / ".claude-plugin/plugin.json", BR / "plugin.json"):
        m = _json(manifest)
        assert m["name"] == "building-reconstruction"
        assert m["version"] == entry["version"] == BR_VERSION
        assert m["homepage"].endswith("/plugins/tree/main/building-reconstruction")
        assert m["description"] == entry["description"]
    assert entry["source"] == "./building-reconstruction"


def test_the_old_batatais_plugin_is_gone():
    assert not (REPO / "batatais").exists()
    names = [p["name"] for p in _json(REPO / ".claude-plugin/marketplace.json")["plugins"]]
    assert "batatais" not in names


def test_skill_frontmatter():
    fm = _frontmatter(SKILL / "SKILL.md")
    assert fm["name"] == SKILL.name
    assert 40 < len(fm["description"]) <= 1024


def test_every_reference_is_linked_and_exists():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    linked = set(re.findall(r"\((references/[\w.-]+\.md)\)", text))
    present = {f"references/{p.name}" for p in (SKILL / "references").glob("*.md")}
    assert linked == present and EXAMPLE.is_file()


def test_method_is_building_agnostic():
    """Place names live in the worked example; the method files only point at it."""
    place = re.compile(r"Batatais|Raytur|praça|Matriz", re.I)
    for f in (SKILL / "references").glob("*.md"):
        if f != EXAMPLE:
            assert not place.search(f.read_text(encoding="utf-8")), f.name
    for line in (SKILL / "SKILL.md").read_text(encoding="utf-8").splitlines():
        if place.search(line):
            assert "example-batatais.md" in line, line


def test_installer_lists_every_skill_file():
    script = (BR / "install.sh").read_text(encoding="utf-8")
    listed = set(re.search(r'SKILL_FILES="([^"]*)"', script).group(1).split())
    present = {p.relative_to(SKILL).as_posix() for p in SKILL.rglob("*") if p.is_file()}
    assert listed == present


def test_repo_docs_name_the_plugin_and_no_alias():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "[`building-reconstruction`](./building-reconstruction)" in readme
    assert "/plugin install building-reconstruction@daniellandi" in readme
    assert "./batatais" not in readme
    agents = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    assert "## building-reconstruction ownership" in agents and "## Batatais ownership" not in agents
    assert "batatais/" not in agents.replace("example-batatais.md", "")
    assert "kept as an alias" not in agents and "alias only" not in agents
    assert "renamed from Batatais" in agents
    services = (REPO / "SERVICES.md").read_text(encoding="utf-8")
    assert "building-reconstruction" in services and "batatais" not in services
    br_readme = (BR / "README.md").read_text(encoding="utf-8")
    assert "../batatais" not in br_readme and "--batatais-alias" not in br_readme
