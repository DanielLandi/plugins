"""building-reconstruction: manifests, skills and docs, plus the `batatais` alias it replaced."""
import json
import re

from conftest import REPO

BR = REPO / "building-reconstruction"
ALIAS = REPO / "batatais"
SKILL = BR / "skills" / "reconstruct-building"
ALIAS_SKILL = ALIAS / "skills" / "recreate-batatais-scene"
EXAMPLE = SKILL / "references" / "example-batatais.md"

BR_VERSION = "1.0.0"
ALIAS_VERSION = "2.0.0"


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


def test_alias_versions_agree_and_name_the_new_plugin():
    entry = _entry("batatais")
    for manifest in (ALIAS / ".claude-plugin/plugin.json", ALIAS / "plugin.json"):
        m = _json(manifest)
        assert m["name"] == "batatais"
        assert m["version"] == entry["version"] == ALIAS_VERSION
        assert m["description"] == entry["description"]
        assert "building-reconstruction" in m["description"]
    assert entry["source"] == "./batatais"


def test_alias_holds_only_the_forwarding_pieces():
    files = sorted(str(p.relative_to(ALIAS)) for p in ALIAS.rglob("*") if p.is_file())
    assert files == [".claude-plugin/plugin.json", "README.md", "install.sh", "plugin.json",
                     "skills/recreate-batatais-scene/SKILL.md"]


def test_skill_frontmatter():
    for skill in (SKILL, ALIAS_SKILL):
        fm = _frontmatter(skill / "SKILL.md")
        assert fm["name"] == skill.name
        assert 40 < len(fm["description"]) <= 1024


def test_alias_skill_forwards_to_the_new_skill():
    text = (ALIAS_SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "reconstruct-building" in text and "example-batatais.md" in text
    assert "/plugin install building-reconstruction@daniellandi" in text
    assert "codex plugin add building-reconstruction@daniellandi" in text
    assert len(text.splitlines()) < 60, "the alias is a pointer, not a second copy of the recipe"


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
    listed = set(re.search(r"SKILL_FILES=\(([^)]*)\)", script).group(1).split())
    present = {str(p.relative_to(SKILL)) for p in SKILL.rglob("*") if p.is_file()}
    assert listed == present


def test_old_urls_still_resolve_to_files():
    # HAIK's old links redirect to these two paths on main; they must keep existing.
    assert (ALIAS / "install.sh").is_file() and (ALIAS_SKILL / "SKILL.md").is_file()


def test_repo_docs_name_the_plugin_and_the_alias():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "[`building-reconstruction`](./building-reconstruction)" in readme
    assert "/plugin install building-reconstruction@daniellandi" in readme
    assert "renamed" in next(l for l in readme.splitlines() if l.startswith("| [`batatais`]"))
    agents = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    assert "## building-reconstruction ownership" in agents and "## Batatais ownership" not in agents
    assert "building-reconstruction" in (REPO / "SERVICES.md").read_text(encoding="utf-8")
