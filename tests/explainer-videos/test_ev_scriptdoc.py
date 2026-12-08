
from explainer.scriptdoc import parse_script, parse_sources
from explainer.style import load_style

SCRIPT = """# Sky

## Pronunciation
- Rayleigh → RAY-lee
- Mie -> mee

## Scene 1. Why blue
> The sky is blue.
> It is not the sea.

**Show:** a blue gradient. Sources: [S1][S3]

## Scene 2. Sunset
> Light travels further at dusk.

**Show:** a red horizon. Sources: [S2]

## Scene table
| # | Title | Part |
|---|---|---|
| 1 | Why blue | Hook |
| 2 | Sunset | Answer |

## Every number and name on screen
| Scene | Text on screen | Source |
|---|---|---|
| 1 | 2,318 | [S1] |
| 2 | Rayleigh | [S2][S3] |
"""

def test_parse_scenes_paras_show_cites(tmp_path):
    (tmp_path / "script.md").write_text(SCRIPT, encoding="utf-8")
    s = parse_script(tmp_path / "script.md")
    assert [(x.n, x.title) for x in s.scenes] == [(1, "Why blue"), (2, "Sunset")]
    assert s.scenes[0].paras == ["The sky is blue.", "It is not the sea."]
    assert s.scenes[0].show == ["a blue gradient."]
    assert s.scenes[0].cites == ["S1", "S3"]
    assert s.scenes[0].part == "Hook" and s.scenes[1].part == "Answer"
    assert [(r.item, r.sources) for r in s.on_screen] == [("2,318", ["S1"]), ("Rayleigh", ["S2", "S3"])]


def test_parse_localised_heading(tmp_path):
    text = ("# Céu\n\n## Pronunciation\n- a → b\n\n## Cena 1. Início\n> Olá.\n\n**Show:** x. Sources: [S1]\n\n"
            "## Cena 2. Fim\n> Tchau.\n\n## Sources\n- 2 not a scene\n")
    (tmp_path / "script.pt-BR.md").write_text(text, encoding="utf-8")
    s = parse_script(tmp_path / "script.pt-BR.md")
    assert [(x.n, x.title) for x in s.scenes] == [(1, "Início"), (2, "Fim")]
    assert s.scenes[0].part is None


def test_parse_pronunciation(tmp_path):
    (tmp_path / "script.md").write_text(SCRIPT, encoding="utf-8")
    assert parse_script(tmp_path / "script.md").pronunciation == {"Rayleigh": "RAY-lee", "Mie": "mee"}


def test_parse_sources_entry(tmp_path):
    f = tmp_path / "sources.md"
    f.write_text('# Sources\n\n- **[S1]** A. Author, Title, 1999. https://example.org/a?b=1 — Read: chapter 2. '
                 'Supports: "light bends". Caveat: old.\n- **[S2]** Plain. https://example.org/b\n', encoding="utf-8")
    src = parse_sources(f)
    s1 = src["S1"]
    assert s1.id == "S1" and s1.citation == "A. Author, Title, 1999" and s1.url == "https://example.org/a?b=1"
    assert s1.read == "chapter 2" and s1.supports == "light bends" and s1.note == "Caveat: old."
    assert src["S2"].read == "" and src["S2"].supports == ""


def test_load_style(tmp_path):
    f = tmp_path / "style.md"
    f.write_text("# Style\n\npace: 140-160\nloudness: -16\ncaption_chars: 38\nnarrator: I\n\n## Banned terms\n"
                 "Prose.\n- let us explore\n- \n\n## Banned words\n- Delve\n\n## Numbers\n- spell out one to nine\n",
                 encoding="utf-8")
    st = load_style(f)
    assert st.banned_terms == ["let us explore"] and st.banned_words == ["Delve"]
    assert st.pace == (140, 160) and st.loudness == -16 and st.caption_chars == 38 and st.narrator == "I"
    d = tmp_path / "empty.md"
    d.write_text("# Style\n", encoding="utf-8")
    assert load_style(d).pace == (140, 175) and load_style(d).loudness == -14


def test_parse_translated_on_screen_heading_and_scene_table(tmp_path):
    text = ("# Céu\n\n## Cena 1. A\n> Olá.\n\n**Show:** x. Sources: [S1]\n\n## Tabela de cenas\n"
            "| # | Título | Part |\n|---|---|---|\n| 1 | A | Gancho |\n\n## Números e nomes na tela\n"
            "| Cena | Texto | Fonte |\n|---|---|---|\n| 1 | 1.729 | [S1] |\n")
    (tmp_path / "script.pt-BR.md").write_text(text, encoding="utf-8")
    s = parse_script(tmp_path / "script.pt-BR.md")
    assert [(r.item, r.sources) for r in s.on_screen] == [("1.729", ["S1"])]
    assert s.scenes[0].part == "Gancho"


def test_show_cites_survive_a_closing_full_stop(tmp_path):
    text = ("# Sky\n\n## Scene 1. A\n> The sky is blue.\n\n**Show:** a blue gradient. Sources: [S1][S3].\n\n"
            "## Scene 2. B\n> Red at dusk.\n\n**Show:** a red horizon. Sources: [S2];\n")
    (tmp_path / "script.md").write_text(text, encoding="utf-8")
    s = parse_script(tmp_path / "script.md")
    assert s.scenes[0].cites == ["S1", "S3"] and s.scenes[0].show == ["a blue gradient."]
    assert s.scenes[1].cites == ["S2"] and s.scenes[1].show == ["a red horizon."]


def test_parse_sources_entry_wrapped_over_lines(tmp_path):
    f = tmp_path / "sources.md"
    f.write_text("# Sources\n\n- **[S1]** A. Author, \"A long title that wraps\",\n"
                 "  1999. https://example.org/a — Read: chapter 2\n"
                 "  and the appendix. Supports: \"light bends\n  near the sun\". Caveat: old.\n"
                 "- **[S2]** Plain. https://example.org/b — Read: all.\n\n"
                 "  A paragraph after a blank line is not part of S2.\n\n"
                 "## Not verified\n\n- something else\n", encoding="utf-8")
    src = parse_sources(f)
    s1 = src["S1"]
    assert s1.citation == 'A. Author, "A long title that wraps", 1999' and s1.url == "https://example.org/a"
    assert s1.read == "chapter 2 and the appendix" and s1.supports == "light bends near the sun"
    assert s1.note == "Caveat: old."
    assert src["S2"].read == "all" and set(src) == {"S1", "S2"}


def test_parse_sources_doi_arxiv_and_no_link(tmp_path):
    f = tmp_path / "sources.md"
    f.write_text("# Sources\n\n- **[S1]** A. Author (2022), Title, *Journal* 1, doi:10.1000/xyz123 — Read: "
                 "abstract. Supports: \"x\".\n"
                 "- **[S2]** B. Author (2017), Title, arXiv:2101.00001 — Read: section 4. Supports: \"y\".\n"
                 "- **[S3]** Our working paper, unpublished. — Read: in full. Supports: \"z\".\n"
                 "- **[S4]** A talk nobody recorded. — Read: notes.\n", encoding="utf-8")
    src = parse_sources(f)
    assert src["S1"].url == "https://doi.org/10.1000/xyz123" and src["S1"].read == "abstract"
    assert src["S2"].url == "https://arxiv.org/abs/2101.00001" and src["S2"].supports == "y"
    assert src["S3"].url == "" and src["S3"].read == "in full" and src["S3"].citation == "Our working paper, unpublished"
    assert src["S3"].unpublished and not src["S4"].unpublished and src["S4"].read == "notes"
