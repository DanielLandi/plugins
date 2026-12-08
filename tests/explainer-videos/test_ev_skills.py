"""The explainer-videos skills: they call only commands that exist, in a form the CLI accepts, with no bash-only
syntax, link only references that exist, and teach file formats the plugin's own parsers read."""
import json
import re
import shlex

import pytest

from conftest import REPO

SKILLS = REPO / "explainer-videos" / "skills"
NAMES = ("make", "research", "setup")
ENTRY = '"${CLAUDE_PLUGIN_ROOT}/scripts/explainer-videos.py"'
CALL = re.compile(r'uv run "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/explainer-videos\.py" ([a-z][a-z-]*)')
STAGES = ("Brief", "Research", "Script", "Visual plan", "Recording", "Build", "Finish", "YouTube package")
# Anywhere in a skill: no bash-only command syntax, no personal paths.
BANNED = [r"\$\(", r"\bexport\s+\w+=", r"~/Projects", r"/User[s]/", r"(?m)^\s*open\s"]
# Only in shell commands (TSX and JSON snippets may use && legitimately).
SHELL_BANNED = [r"&&", r"\|\|", r"\\\s*$", r"\bfor \w+ in\b", r"\bcd \S"]
SHELLS = {"", "bash", "sh", "shell", "zsh", "console"}
REF = re.compile(r"`((?:\.\./[\w-]+/)?references/[\w-]+\.md)`")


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


def test_three_skills_with_frontmatter():
    for name in NAMES:
        text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
        head = text.split("\n---\n", 1)[0]
        assert text.startswith("---\n"), name
        assert re.search(rf"(?m)^name: {name}$", head), name
        assert re.search(r"(?m)^description: Use ", head), name


def test_every_command_exists():
    from explainer.cli import build_parser
    sub = next(a for a in build_parser()._actions if a.dest == "command")
    used = {m for f in _docs() for m in CALL.findall(f.read_text(encoding="utf-8"))}
    assert used, "skills must call the CLI"
    assert used <= set(sub.choices), used - set(sub.choices)


def _command_lines():
    for f in _docs():
        for line in _shell(f.read_text(encoding="utf-8")).splitlines():
            if line.strip().startswith("uv run "):
                yield f, line.strip()


def test_every_command_line_parses():
    """Each command a skill gives, with its <placeholders> filled in, is one the CLI's parser accepts."""
    from explainer.cli import build_parser
    bad = []
    lines = list(_command_lines())
    assert len(lines) > 20
    for f, line in lines:
        assert ENTRY in line, f"{f.relative_to(REPO)}: {line}"
        rest = line.split(ENTRY, 1)[1]
        if rest.strip() == "<command>":  # the generic form, in the prose that introduces the CLI
            continue
        rest = re.sub(r"<[^<>]+>", "1", rest)
        try:
            build_parser().parse_args(shlex.split(rest))
        except SystemExit:
            bad.append(f"{f.relative_to(REPO)}: {line}")
    assert bad == []


def test_no_bash_only_syntax_or_personal_paths():
    hits = []
    for f in _docs():
        text = f.read_text(encoding="utf-8")
        hits += [f"{f.relative_to(REPO)}: {p}" for p in BANNED if re.search(p, text)]
        shell = _shell(text)
        hits += [f"{f.relative_to(REPO)} (shell): {p}" for p in SHELL_BANNED if re.search(p, shell, re.M)]
    assert hits == []


def test_shell_check_bites():
    assert re.search(SHELL_BANNED[0], _shell("```bash\nnpm ci && npm test\n```"))
    assert not _shell("```tsx\na && b\n```")
    assert _shell("```bash\nls\n```\n\nprose && more\n\n```text\ncard\n```") == "ls"


def test_skills_run_only_the_plugin():
    for f in _docs():
        for line in _shell(f.read_text(encoding="utf-8")).splitlines():
            assert not line.strip() or line.strip().startswith("uv run "), f"{f.relative_to(REPO)}: {line}"


def test_references_exist():
    for f in _docs():
        for ref in REF.findall(f.read_text(encoding="utf-8")):
            assert (f.parent / ref).is_file() or (f.parent.parent / ref).is_file(), f"{f}: {ref}"


def test_every_reference_is_routed_from_make():
    make = (SKILLS / "make" / "SKILL.md").read_text(encoding="utf-8")
    refs = sorted(p.name for p in (SKILLS / "make" / "references").glob("*.md"))
    expected = ["blender", "brief", "finish", "languages", "narration", "remotion", "research", "review", "script",
                "spending", "style", "visuals", "youtube"]
    assert refs == sorted(f"{n}.md" for n in expected)
    assert [r for r in refs if f"`references/{r}`" not in make] == []


def test_make_names_every_stage():
    text = (SKILLS / "make" / "SKILL.md").read_text(encoding="utf-8")
    heads = re.findall(r"(?m)^## (\d)\. (.+?)\s*$", text)
    assert [(int(n), t) for n, t in heads] == list(enumerate(STAGES, 1))


def test_make_keeps_the_hard_rules():
    text = " ".join((SKILLS / "make" / "SKILL.md").read_text(encoding="utf-8").split())
    for words in ("Never upload", "spend.md", "report.md", "Decided without you", "cap"):
        assert words in text, words


def _example(name, lang="markdown"):
    blocks = _blocks((SKILLS / "make" / "references" / name).read_text(encoding="utf-8"), {lang})
    assert blocks, f"{name} needs a ```{lang} example"
    return blocks


def test_research_example_is_what_sources_check_reads(tmp_path):
    from explainer.scriptdoc import parse_sources
    f = tmp_path / "sources.md"
    f.write_text("\n\n".join(_example("research.md")) + "\n", encoding="utf-8")
    sources = parse_sources(f)
    assert len(sources) >= 2
    for s in sources.values():
        assert s.url.startswith("https://") and s.read and s.supports, s


def test_script_example_is_what_the_checks_read(tmp_path):
    from explainer.scriptdoc import parse_script
    f = tmp_path / "script.md"
    f.write_text(max(_example("script.md"), key=len) + "\n", encoding="utf-8")
    s = parse_script(f)
    assert len(s.scenes) >= 3 and all(sc.paras for sc in s.scenes)
    assert all(sc.part for sc in s.scenes), "the scene table's Part column"
    assert any(sc.cites for sc in s.scenes) and s.pronunciation and s.on_screen
    assert all(r.sources for r in s.on_screen)


@pytest.mark.parametrize("name", ["remotion.md", "languages.md"])
def test_json_examples_are_valid(name):
    for block in _example(name, "json"):
        json.loads(block)


def test_prices_stay_in_the_price_module():
    """Prices live only in scripts/explainer/prices.py; the skills point there instead of copying them."""
    from explainer import prices
    rates = {f"${v:.2f}" for v in (prices.ELEVENLABS_PER_1K_CHARS, prices.GEMINI_IMAGE, prices.LYRIA_TRACK)}
    hits = [f"{f.relative_to(REPO)}: {r}" for f in _docs() for r in rates if r in f.read_text(encoding="utf-8")]
    assert hits == []
    assert "prices.py" in (SKILLS / "make" / "references" / "spending.md").read_text(encoding="utf-8")


GATED = {1, 3, 4, 5, 6, 7}  # stage 2 has no gate (its sources are approved with the script); stage 8 ends it


def _stage(text, n):
    return re.search(rf"(?ms)^## {n}\. .*?(?=^## \d\. |\Z)", text).group(0)


def test_every_gated_stage_has_its_gate_line():
    text = (SKILLS / "make" / "SKILL.md").read_text(encoding="utf-8")
    for n in GATED:
        assert re.search(r"(?m)^✋ \*\*Gate:\*\* \S", _stage(text, n)), f"stage {n} has no ✋ gate line"


def test_the_voice_gate_comes_before_any_full_recording():
    stage = _stage((SKILLS / "make" / "SKILL.md").read_text(encoding="utf-8"), 5)
    gate = stage.index("✋")
    assert "narration sample" in stage[:gate]
    assert "narration record" in stage[gate:] and "narration record" not in stage[:gate]
    assert "one take per scene" not in stage[:gate]


def test_the_voice_is_never_decided_without_the_person():
    for name in ("brief.md", "spending.md", "style.md"):
        text = (SKILLS / "make" / "references" / name).read_text(encoding="utf-8")
        assert not re.search(r"\(\s*\"the voice:", text), name
    assert "never the voice" in (SKILLS / "make" / "references" / "brief.md").read_text(encoding="utf-8")


def test_no_reference_film_page_range():
    for f in _docs():
        assert "pages 1 to 24" not in f.read_text(encoding="utf-8"), f.relative_to(REPO)


def test_pictures_are_fetched_and_bought_with_runnable_commands():
    used = {m for f in _docs() for m in CALL.findall(f.read_text(encoding="utf-8"))}
    assert {"art", "commons", "music", "blender", "narration"} <= used
    lines = [l for _, l in _command_lines()]
    assert any(" commons get " in l for l in lines) and any(re.search(r" art <slug> <name>", l) for l in lines)


def test_credits_shape_is_given_once_with_the_reader_keys():
    yt = (SKILLS / "make" / "references" / "youtube.md").read_text(encoding="utf-8")
    entry = next(json.loads(b) for b in _blocks(yt, {"json"}))
    assert set(entry) == {"file", "title", "author", "licence", "source_url", "kind"}
    for name in ("blender.md", "research.md"):
        text = (SKILLS / "make" / "references" / name).read_text(encoding="utf-8")
        assert "`references/youtube.md`" in text and "source URL" not in text, name


def test_resuming_trusts_the_report_over_the_files():
    text = " ".join((SKILLS / "make" / "SKILL.md").read_text(encoding="utf-8").split())
    resume = text.split("## Resuming", 1)[1].split("## ", 1)[0]
    assert "Stage:" in resume and "win" in resume and "only when" in resume


def test_finish_says_what_strings_check_does_with_one_language():
    text = " ".join((SKILLS / "make" / "references" / "finish.md").read_text(encoding="utf-8").split())
    assert "only warns" not in text and "one language" in text


def test_finish_never_overwrites_the_approved_film():
    text = " ".join((SKILLS / "make" / "references" / "finish.md").read_text(encoding="utf-8").split())
    assert "rename only when" not in text
    assert "moved aside" in text or "move" in text and "aside" in text


def test_sample_guidance_fits_a_small_budget():
    text = " ".join((SKILLS / "make" / "references" / "narration.md").read_text(encoding="utf-8").split())
    assert "two or three sentences" not in text and "110 characters" in text


def _prose(text):
    """(line number, line) of the prose: not the front matter, code blocks or table rows."""
    out, fence, front = [], False, text.startswith("---\n")
    for i, line in enumerate(text.splitlines(), 1):
        if front:
            front = not (i > 1 and line == "---")
            continue
        if re.match(r"\s*```", line):
            fence = not fence
        elif not fence and not line.lstrip().startswith("|"):
            out.append((i, line))
    return out


def test_skill_prose_is_wrapped_at_120_characters():
    long = [f"{f.relative_to(REPO)}:{i} ({len(line)})" for f in _docs()
            for i, line in _prose(f.read_text(encoding="utf-8")) if len(line) > 120]
    assert long == []


def test_research_asks_before_starting_a_video_for_a_claim_check():
    text = " ".join((SKILLS / "research" / "SKILL.md").read_text(encoding="utf-8").split())
    step = text[text.index("1. **Find the video.**"):text.index("2. **List the claims**")]
    assert "ask" in step and "one claim" in step


def test_the_brief_says_plainly_that_only_the_voice_is_never_decided_for_the_person():
    text = " ".join((SKILLS / "make" / "references" / "brief.md").read_text(encoding="utf-8").split())
    assert "Decide anything for them, never the voice" not in text
    assert "never the voice" in text
