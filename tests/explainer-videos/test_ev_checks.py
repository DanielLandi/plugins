import os

import pytest
import yaml

from explainer.checks import names_check, numbers_check, script_check, sources_check
from explainer.video import load_video, new_video

SRC = ('# Sources\n\n- **[S1]** One. https://example.org/1 — Read: all. Supports: "a".\n'
       '- **[S2]** Two. https://example.org/2 — Read: all. Supports: "b".\n')


def make(ev_ws, script, sources=SRC, style=None, languages=None):
    v = new_video(ev_ws, "sky", "Sky")
    (v.dir / "script.md").write_text(script, encoding="utf-8")
    (v.dir / "sources.md").write_text(sources, encoding="utf-8")
    if style is not None:
        (v.dir / "style.md").write_text(style, encoding="utf-8")
    if languages:
        cfg = yaml.safe_load((v.dir / "video.yaml").read_text(encoding="utf-8"))
        cfg["languages"] = languages
        (v.dir / "video.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return load_video(ev_ws, "sky")


def scenes(*bodies):
    out = "# Sky\n\n"
    for i, body in enumerate(bodies, 1):
        out += f"## Scene {i}. T{i}\n> {body}\n\n**Show:** x. Sources: [S1]\n\n"
    return out


def test_sources_check_flags_missing_and_unread(ev_ws):
    v = make(ev_ws, scenes("a", "b [S9]"), sources=SRC + '- **[S3]** Three. https://example.org/3\n')
    problems = sources_check(v)
    assert any("S9" in p and "not in sources.md" in p for p in problems)
    assert any("S3" in p and "Read:" in p for p in problems)


def test_sources_check_lists_unused(ev_ws):
    problems = sources_check(make(ev_ws, scenes("a", "b")))
    assert problems == ["S2 is in sources.md but never cited"]


def test_script_check_estimates_length(ev_ws):
    body = " ".join(["word"] * 100)
    v = make(ev_ws, scenes(body, body, body), style="# Style\npace: 140-160\n")
    r = script_check(v, None)
    assert r.words == 300 and r.minutes_at_pace == 2.0 and r.scenes == 3
    assert r.problems == []


def test_script_check_uses_measured_wpm(ev_ws):
    body = " ".join(["word"] * 100)
    v = make(ev_ws, scenes(body, body, body))
    v.cfg["voice"] = {"wpm": 100}
    assert script_check(v, None).minutes_at_pace == 3.0


def test_script_check_chapters_rule(ev_ws):
    r = script_check(make(ev_ws, scenes("a", "b")), None)
    assert any("at least 3 scenes" in p for p in r.problems)


def test_script_check_localised(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c"), languages=["en", "pt-BR"])
    (v.dir / "script.pt-BR.md").write_text(scenes("a", "b", "c").replace("Scene", "Cena"), encoding="utf-8")
    assert script_check(v, "pt-BR").scenes == 3


def test_names_check_finds_banned_term_in_tsx(ev_ws):
    style = "# Style\n\n## Banned terms\n- deep dive\n\n## Banned words\n- delve\n"
    v = make(ev_ws, scenes("a", "b", "c"), style=style)
    (v.dir / "scenes" / "S01.tsx").write_text(
        "// a deep dive in a comment\nexport const t = 'A Deep  Dive';\nconst u = \"delving\";\nconst w = `Delve now`;\n",
        encoding="utf-8")
    (v.dir / "youtube.md").write_text("We delve.\n", encoding="utf-8")
    problems = names_check(v)
    assert any("S01.tsx" in p and "deep dive" in p for p in problems)
    assert any("S01.tsx" in p and "delve" in p.lower() for p in problems)
    assert any("youtube.md" in p for p in problems)
    assert not any("S01.tsx:1:" in p for p in problems)  # comment line ignored
    assert not any("S01.tsx:3:" in p for p in problems)  # "delving" is not the whole word


def test_names_check_scans_narration(ev_ws):
    v = make(ev_ws, scenes("let's Delve in", "b", "c"), style="# Style\n\n## Banned words\n- delve\n")
    assert any("script.md" in p for p in names_check(v))


TABLE = "## Every number and name on screen\n| Scene | Text on screen | Source |\n|---|---|---|\n"


def test_numbers_check_flags_unsourced_number(ev_ws):
    script = scenes("In 1969 we went, with 3.5 tonnes [S1].", "b", "c") + TABLE + "| 1 | 1969 | [S1] |\n| 1 | x | [S7] |\n"
    v = make(ev_ws, script)
    (v.dir / "scenes" / "S01.tsx").write_text(
        "import { A } from './S01';\nconst c = '#123456';\nconst d = 'rgb(10, 20, 30)';\nconst t = '2,318 km';\n",
        encoding="utf-8")
    problems = numbers_check(v)
    assert any("3.5" in p for p in problems)
    assert any("2,318" in p for p in problems)
    assert not any("1969" in p for p in problems)
    assert not any("123456" in p or "rgb" in p or "'10'" in p for p in problems)
    assert any("S7" in p for p in problems)
    assert not any("[S1]" in p and "number" in p for p in problems)


def test_cli_checks_exit_one_with_a_line_per_problem(ev_ws, run_ev):
    home = ev_ws.root
    make(ev_ws, scenes("a", "b"))
    env = {**os.environ, "EXPLAINER_VIDEOS_HOME": str(home)}
    r = run_ev("script", "check", "sky", env=env)
    assert r.returncode == 1 and "at least 3 scenes" in r.stdout
    r = run_ev("sources", "check", "sky", env=env)
    assert r.returncode == 1 and r.stdout.strip() == "S2 is in sources.md but never cited"


def test_template_script_and_plan_parse(ev_ws):
    from explainer.scriptdoc import parse_script
    v = new_video(ev_ws, "t", "T")
    s = parse_script(v.dir / "script.md")
    assert len(s.scenes) == 1 and s.scenes[0].part == "Hook" and s.on_screen[0].sources == ["S1"]


def test_numbers_check_ignores_css_and_svg_values(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(
        "const a = ['12px', '0 0 100 100', 'rotate(30deg)', '100%', '50% 50%', '0%', 'translate(10, 20)'];\n"
        "const b = '7777'; // numbers-ok\n", encoding="utf-8")
    assert numbers_check(v) == []


def test_numbers_check_flags_bare_figures_in_code(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(
        "const a = ['2,318', '42%', '5s', '3.5', '2318'];\n", encoding="utf-8")
    shown = {p.split("number ")[1].split(" ")[0] for p in numbers_check(v)}
    assert shown == {"2,318", "42", "5s", "3.5", "2318"}


def test_numbers_check_decades_match_the_year(ev_ws):
    ok = make(ev_ws, scenes("In the 1960s it began.", "b", "c") + TABLE + "| 1 | 1960 | [S1] |\n")
    assert numbers_check(ok) == []
    (ok.dir / "script.md").write_text(
        scenes("In the 1960s it began.", "b", "c") + TABLE + "| 1 | x | [S1] |\n", encoding="utf-8")
    assert any("1960" in p for p in numbers_check(ok))


def test_numbers_check_skips_svg_geometry_attributes(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(
        "export const S = () => (<svg>\n"
        "  <path d=\"M10,20 C30,40 50,40 70,20\" strokeDasharray=\"5150\" />\n"
        "  <polyline points=\"110,120 130,120 130,150\" />\n"
        "  <stop offset=\"0\" /><stop offset=\"0.5\" />\n"
        "  <path d='M-5,6 L-9,13 L3,6' />\n"
        "  <text x=\"10\">7777</text><Stamp text=\"8888\" />\n"
        "</svg>);\n", encoding="utf-8")
    shown = {p.split("number ")[1].split(" ")[0] for p in numbers_check(v)}
    assert shown == {"7777", "8888"}  # drawn text, and an attribute that carries words, are still read


def test_numbers_check_ignores_template_expressions(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(
        "const a = `${on ? 5 : 3}px solid ${on ?? '#123456'}`;\n"
        "const b = `0 0 13px ${on}`;\n"
        "const c = `translate(${x},${y}) scale(${s})`;\n"
        "const d = `${n} of 4242 lamps`;\n", encoding="utf-8")
    shown = {p.split("number ")[1].split(" ")[0] for p in numbers_check(v)}
    assert shown == {"4242"}


def test_numbers_check_reads_narration_not_show_lines(ev_ws):
    script = ("# Sky\n\n## Scene 1. A\n> We weighed 3.5 tonnes [S1].\n\n**Show:** a 1950s radio, 12 lamps. "
              "Sources: [S1]\n\n## Scene 2. B\n> b\n\n## Scene 3. C\n> c\n\n") + TABLE + "| 1 | x | [S1] |\n"
    shown = {p.split("number ")[1].split(" ")[0] for p in numbers_check(make(ev_ws, script))}
    assert shown == {"3.5"}  # what is drawn is checked in the scene code; the Show line only describes it


JSX = """import React from 'react';
export const S01: React.FC<{n: number}> = ({n}) => {
  const f = useState<number>(0);
  const on = f > 30 && f < 60 ? 1 : 0;
  return (
    <Scene id={1}>
      <Chip x={90} y={90} from={0} to={f < 40 ? 50 : 70}>9999 · Somewhere</Chip>
      <Say x={0} y={0} from={0} to={90}>{n} lamps · 8888 lit</Say>
      <Txt x={10} y={20}>
        7777
      </Txt>
      <Say x={0} y={0} from={0} to={90}>6666 here</Say>{/* // numbers-ok */}
    </Scene>
  );
};
"""


def test_numbers_check_reads_text_between_jsx_tags(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(JSX, encoding="utf-8")
    shown = {p.split("number ")[1].split(" ")[0] for p in numbers_check(v)}
    assert shown == {"9999", "8888", "7777"}  # not the comparisons, the generics or the line marked numbers-ok


def test_names_check_reads_text_between_jsx_tags(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c"), style="# Style\n\n## Banned words\n- Somewhere\n")
    (v.dir / "scenes" / "S01.tsx").write_text(JSX, encoding="utf-8")
    assert any("S01.tsx:7" in p and "Somewhere" in p for p in names_check(v))


def test_sources_check_accepts_an_unpublished_source_without_a_link(ev_ws):
    src = SRC + ("- **[S3]** Our analysis, unpublished. — Read: in full. Supports: \"c\".\n"
                 "- **[S4]** A page. — Read: all.\n")
    v = make(ev_ws, scenes("a [S2] [S3] [S4]", "b", "c"), sources=src)
    assert sources_check(v) == ["S4 has no URL"]


def test_numbers_check_reads_text_that_starts_like_path_data(ev_ws):
    # Only a whole string of path data is drawing; on-screen text that happens to start with "M4" is still read.
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(
        "const a = 'M4 chip, 1,999';\n"
        "const b = 'M 1858';\n"
        "const c = 'M10,20 C30,40 50,40 70,20 Z';\n"
        "const e = 'M 10 20 L 30 40';\n"
        "const f = 'm-5.5,6e1 l3,4';\n", encoding="utf-8")
    shown = {p.split("number ")[1].split(" ")[0] for p in numbers_check(v)}
    assert "1,999" in shown and "1858" in shown
    assert not shown & {"10", "20", "30", "40", "70", "5.5", "3"}


def test_unpublished_only_counts_in_the_citation(ev_ws):
    src = SRC + ("- **[S3]** A page. Supports: \"an unpublished draft\".\n"
                 "- **[S4]** Notes. — Read: all. Supports: \"they stayed unpublished\".\n"
                 "- **[S5]** Our analysis, unpublished. — Read: in full.\n"
                 "- **[S6]** A memo. Supports: \"never published, unpublished still\". — Read: all.\n")
    v = make(ev_ws, scenes("a [S2] [S3] [S4] [S5] [S6]", "b", "c"), sources=src)
    problems = sources_check(v)
    assert {"S3 has no URL", "S4 has no URL", "S6 has no URL"} <= set(problems) and "S5 has no URL" not in problems


def test_sources_check_names_the_unpublished_sources(ev_ws, capsys):
    from explainer import cli
    src = SRC + ("- **[S3]** Our analysis, unpublished. — Read: in full.\n"
                 "- **[S4]** Our notes (unpublished). — Read: all.\n")
    v = make(ev_ws, scenes("a [S2] [S3] [S4]", "b", "c"), sources=src)
    from explainer.checks import unpublished_note
    assert unpublished_note(v) == "2 unpublished sources, no link: S3, S4"
    assert cli.main(["sources", "check", v.slug]) == 0
    assert "2 unpublished sources, no link: S3, S4" in capsys.readouterr().out


def test_cli_checks_say_ok_when_clean(ev_ws, capsys):
    from explainer import cli
    make(ev_ws, scenes("a [S2]", "b", "c"))
    for cmd in ("sources", "names", "numbers"):
        assert cli.main([cmd, "check", "sky"]) == 0
        out = capsys.readouterr().out.splitlines()
        assert len(out) == 1 and out[0].startswith("ok"), (cmd, out)


def test_a_prose_number_beside_a_function_call_in_one_literal_is_still_checked(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(
        "const t = 'About 4,200 lamps, colour rgb(10, 20, 30)';\n"
        "const u = 'translate(10px, 20px) scale(2)';\n", encoding="utf-8")
    problems = numbers_check(v)
    assert any("4,200" in p for p in problems)
    assert not any(n in p for p in problems for n in ("'10'", "the number 10 ", "the number 20 ", "the number 2 "))


def test_hex_colours_are_exempt_but_a_hash_number_in_text_is_not_a_colour(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(
        "const a = ['#fff', '#b45309', '#12345678'];\nconst t = 'Seat 4242 is free';\n", encoding="utf-8")
    problems = numbers_check(v)
    assert problems == ["scenes/S01.tsx:2: the number 4242 is not in the on-screen table"]


def test_a_drawing_attribute_holding_text_is_still_checked(ev_ws):
    # y: '...' is a drawing value only when it looks like one; an object key named y holding words is text.
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text(
        "const rows = [{y: '3,406 people'}, {x: '42%', d: 'M10 20', width: '100%', values: '0;1;0'}];\n"
        "const p = <path d=\"M1,999\" transform=\"rotate(45deg)\" />;\n", encoding="utf-8")
    assert numbers_check(v) == ["scenes/S01.tsx:1: the number 3,406 is not in the on-screen table"]


def test_short_strings_that_start_like_a_path_are_text(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n")
    (v.dir / "scenes" / "S01.tsx").write_text("const t = 'M1,999';\nconst p = 'M10,20 L30,40';\n", encoding="utf-8")
    problems = numbers_check(v)  # 'M1,999' is a label (its figure is checked), 'M10,20 L30,40' a path
    assert len(problems) == 1 and problems[0].startswith("scenes/S01.tsx:1: the number ")


def test_names_check_without_style_md_says_so(ev_ws):
    v = make(ev_ws, scenes("a", "b", "c"))
    (v.dir / "style.md").unlink()
    with pytest.raises(Exception, match="style.md"):
        names_check(v)


def test_a_narration_citation_counts_in_the_sources_check(ev_ws):
    # [S2] cited only in the narration (no Show line) is used; [S9] only in the narration is flagged.
    v = make(ev_ws, "# Sky\n\n## Scene 1. A\n> one [S2] and [S9]\n\n**Show:** x. Sources: [S1]\n")
    assert sources_check(v) == ["S9 is cited in script.md but not in sources.md"]


def test_cli_names_and_numbers(ev_ws, run_ev):
    v = make(ev_ws, scenes("We delve into 1969.", "b", "c") + TABLE + "| 1 | x | [S1] |\n",
             style="# Style\n\n## Banned words\n- delve\n")
    env = {**os.environ, "EXPLAINER_VIDEOS_HOME": str(ev_ws.root)}
    r = run_ev("names", "check", "sky", env=env)
    assert r.returncode == 1 and "banned word 'delve'" in r.stdout
    r = run_ev("numbers", "check", "sky", env=env)
    assert r.returncode == 1 and "the number 1969 is not in the on-screen table" in r.stdout
    (v.dir / "script.md").write_text(scenes("a", "b", "c") + TABLE + "| 1 | x | [S1] |\n", encoding="utf-8")
    r = run_ev("numbers", "check", "sky", env=env)
    assert r.returncode == 0 and r.stdout.startswith("ok:")


def test_a_wikipedia_url_keeps_its_brackets():
    from explainer.scriptdoc import URL
    text = "- **[S1]** Foo. https://en.wikipedia.org/wiki/Mercury_(planet) — Read: all. (see https://x.org/a)"
    assert URL.findall(text) == ["https://en.wikipedia.org/wiki/Mercury_(planet)", "https://x.org/a"]
