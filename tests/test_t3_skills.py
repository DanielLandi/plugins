"""The terrain-3d skill: frontmatter, commands that exist in a form the CLI accepts, no bash-only syntax or personal
paths, and only references that exist."""
import re
import shlex

import pytest

from conftest import REPO
from t3_helpers import T3, load_cli

SKILLS = T3 / "skills"
NAMES = ("model-terrain-vegetation",)
ENTRY = '"${CLAUDE_PLUGIN_ROOT}/scripts/terrain-3d.py"'
CALL = re.compile(r'uv run "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/terrain-3d\.py" ([a-z][a-z-]*)')
BANNED = [r"\$\(", r"\bexport\s+\w+=", r"~/Projects", r"/User[s]/", r"(?m)^\s*open\s", r"--script\b"]
SHELL_BANNED = [r"&&", r"\|\|", r"\\\s*$", r"\bfor \w+ in\b", r"\bcd \S", r"\$\w+", r"\bcp\b", r"\bnpm\b"]
SHELLS = {"", "bash", "sh", "shell", "zsh", "console"}
REF = re.compile(r"`(references/[\w-]+\.md)`")
PLUGIN_FILE = re.compile(r"`((?:bicycle|scripts)/[\w.-]+)`")


def _docs():
    return sorted(SKILLS.rglob("*.md"))


def _blocks(text, langs):
    blocks, lang, body = [], None, []
    for line in text.splitlines():
        fence = re.match(r"\s*```(\w*)\s*$", line)
        if fence and lang is None:
            lang, body = fence.group(1), []
        elif fence:
            if lang in langs:
                blocks.append("\n".join(body))
            lang = None
        elif lang is not None:
            body.append(line)
    return blocks


def _shell(text):
    inline = re.findall(r"`(uv run [^`]*)`", text)
    return "\n".join(_blocks(text, SHELLS) + inline)


def _command_lines():
    for f in _docs():
        for line in _shell(f.read_text(encoding="utf-8")).splitlines():
            if line.strip():
                yield f, line.strip()


def test_skills_have_frontmatter():
    assert sorted(p.name for p in SKILLS.iterdir() if p.is_dir()) == sorted(NAMES)
    for name in NAMES:
        text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
        head = text.split("\n---\n", 1)[0]
        assert text.startswith("---\n"), name
        assert re.search(rf"(?m)^name: {name}$", head), name
        assert re.search(r"(?m)^description: Use ", head), name


def test_every_command_exists():
    sub = next(a for a in load_cli().build_parser()._actions if a.dest == "command")
    used = {m for f in _docs() for m in CALL.findall(f.read_text(encoding="utf-8"))}
    assert {"region", "bicycle"} <= used
    assert used <= set(sub.choices), used - set(sub.choices)


def test_every_command_line_parses():
    """Each command a skill gives, with its <placeholders> filled in, is one the CLI's parser accepts."""
    bad = []
    lines = list(_command_lines())
    assert len(lines) >= 5
    for f, line in lines:
        assert line.startswith("uv run ") and ENTRY in line, f"{f.relative_to(REPO)}: {line}"
        rest = re.sub(r"<[^<>]+>", "1", line.split(ENTRY, 1)[1])
        argv = shlex.split(rest)
        if argv[-1] == "--help":
            continue
        try:
            load_cli().build_parser().parse_args(argv)
        except SystemExit:
            bad.append(f"{f.relative_to(REPO)}: {line}")
    assert bad == []


def test_no_bash_only_syntax_or_personal_paths():
    hits = []
    for f in _docs():
        text = f.read_text(encoding="utf-8")
        hits += [f"{f.relative_to(REPO)}: {p}" for p in BANNED if re.search(p, text)]
        shell = _shell(text).replace("${CLAUDE_PLUGIN_ROOT}", "")
        hits += [f"{f.relative_to(REPO)} (shell): {p}" for p in SHELL_BANNED if re.search(p, shell, re.M)]
    assert hits == []


def test_shell_check_bites():
    assert re.search(SHELL_BANNED[0], _shell("```sh\nnpm ci && npm test\n```"))
    assert not _shell("```js\na && b\n```")


def test_references_and_plugin_files_exist():
    for f in _docs():
        text = f.read_text(encoding="utf-8")
        for ref in REF.findall(text):
            assert (f.parent / ref).is_file() or (f.parent.parent / ref).is_file(), f"{f}: {ref}"
        for path in PLUGIN_FILE.findall(text):
            assert (T3 / path).exists(), f"{f}: {path}"


def test_skill_routes_its_reference():
    text = (SKILLS / "model-terrain-vegetation" / "SKILL.md").read_text(encoding="utf-8")
    refs = sorted(p.name for p in (SKILLS / "model-terrain-vegetation" / "references").glob("*.md"))
    assert refs and [r for r in refs if f"`references/{r}`" not in text] == []


def test_skill_keeps_project_content_out_of_the_plugin():
    text = " ".join((SKILLS / "model-terrain-vegetation" / "SKILL.md").read_text(encoding="utf-8").split())
    assert "never into the plugin folder" in text
    assert "credits" in text


@pytest.mark.parametrize("doc", ["README.md", "bicycle/README.md"])
def test_plugin_docs_use_the_same_commands(doc):
    text = (T3 / doc).read_text(encoding="utf-8")
    sub = next(a for a in load_cli().build_parser()._actions if a.dest == "command")
    used = set(re.findall(r"terrain-3d\.py\"? ([a-z][a-z-]*)", text))
    assert used and used <= set(sub.choices), used
