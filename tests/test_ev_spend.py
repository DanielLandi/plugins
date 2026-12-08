import pytest

from explainer import cli, prices, spend
from explainer.errors import EVError
from explainer.spend import Ledger, effective_cap
from explainer.video import load_video, new_video


def test_cost_of_rounds_up_to_the_cent():
    assert prices.cost_of("elevenlabs", 1000) == 0.30
    assert prices.cost_of("elevenlabs", 1001) == 0.31
    assert prices.cost_of("gemini-image", 3) == 0.21
    assert prices.cost_of("lyria", 1) == 0.08
    with pytest.raises(EVError):
        prices.cost_of("nope", 1)


def test_ledger_writes_before_and_closes(tmp_path):
    led = Ledger(tmp_path / "spend.md", 5.0)
    row = led.begin("elevenlabs", "S01 narration", "1200 chars", 0.36)
    assert row == 1
    text = (tmp_path / "spend.md").read_text(encoding="utf-8")
    assert "| Time | Service | What | Units | Cost | Running total | State |" in text
    assert "Running total before it: $0.00" in text
    assert "| $0.36 | $0.36 | open |" in text
    led.close(row, "done")
    assert "| $0.36 | $0.36 | done |" in (tmp_path / "spend.md").read_text(encoding="utf-8")
    assert led.begin("gemini-image", "thumb", "1 image", 0.07) == 2
    assert led.total() == 0.43


def test_ledger_failed_counts(tmp_path):
    led = Ledger(tmp_path / "spend.md", 1.0)
    led.close(led.begin("lyria", "bed", "1 track", 0.08), "failed")
    assert led.total() == 0.08
    assert "failed" in (tmp_path / "spend.md").read_text(encoding="utf-8")


def test_ledger_refuses_over_cap_before_writing(tmp_path):
    f = tmp_path / "spend.md"
    led = Ledger(f, 0.10)
    led.begin("lyria", "bed", "1 track", 0.08)
    before = f.read_text(encoding="utf-8")
    with pytest.raises(EVError, match=r"cap \$0\.10 would be passed"):
        led.begin("lyria", "bed 2", "1 track", 0.08)
    assert f.read_text(encoding="utf-8") == before


def test_cap_zero_refuses_everything_and_writes_nothing(tmp_path):
    with pytest.raises(EVError, match="would be passed"):
        Ledger(tmp_path / "spend.md", 0).begin("lyria", "bed", "1 track", 0.01)
    assert not (tmp_path / "spend.md").exists()


def test_ledger_works_on_the_template_file(ev_ws):
    v = new_video(ev_ws, "sky", "Sky")
    led = Ledger(v.dir / "spend.md", 1.0)
    assert led.total() == 0.0
    led.begin("lyria", "bed", "1 track", 0.08)
    assert led.total() == 0.08
    assert (v.dir / "spend.md").read_text(encoding="utf-8").count("| Time |") == 1


def test_effective_cap_is_the_smaller(ev_ws):
    v = new_video(ev_ws, "sky", "Sky")
    assert effective_cap(v, None) == 0.0 and effective_cap(v, 5.0) == 0.0  # --cap never raises video.yaml's
    v.cfg["cap"] = 3.0
    assert effective_cap(v, None) == 3.0
    assert effective_cap(v, 1.5) == 1.5
    assert effective_cap(v, 9) == 3.0
    v.cfg["cap"] = "lots"
    with pytest.raises(EVError):
        effective_cap(v, None)


def test_cli_spend_prints_total(ev_ws, monkeypatch, capsys):
    monkeypatch.setenv("EXPLAINER_VIDEOS_HOME", str(ev_ws.root))
    v = new_video(ev_ws, "sky", "Sky")
    (v.dir / "video.yaml").write_text((v.dir / "video.yaml").read_text(encoding="utf-8").replace("cap: 0.0", "cap: 2.0"),
                                      encoding="utf-8")
    Ledger(v.dir / "spend.md", 2.0).begin("elevenlabs", "S01", "1000 chars", 0.30)
    assert cli.main(["spend", "sky"]) == 0
    assert "spent $0.30 of $2.00 cap" in capsys.readouterr().out
    assert cli.main(["spend", "sky", "--cap", "1"]) == 0
    assert "of $1.00 cap" in capsys.readouterr().out
    assert load_video(ev_ws, "sky").cfg["cap"] == 2.0


def test_effective_cap_rejects_nan_and_infinite(ev_ws):
    v = new_video(ev_ws, "sky", "Sky")
    for bad in (float("nan"), float("inf")):
        v.cfg["cap"] = bad
        with pytest.raises(EVError):
            effective_cap(v, None)
    v.cfg["cap"] = 3.0
    for bad in (float("nan"), float("-inf")):
        with pytest.raises(EVError):
            effective_cap(v, bad)


def test_ledger_open_rejects_bad_cost(tmp_path):
    led = Ledger(tmp_path / "spend.md", 5.0)
    for bad in (-0.01, float("nan"), float("inf")):
        with pytest.raises(EVError):
            led.begin("lyria", "bed", "1 track", bad)
    assert not (tmp_path / "spend.md").exists()


def test_cost_of_rejects_bad_units():
    for bad in (-1, float("nan"), float("inf")):
        with pytest.raises(EVError):
            prices.cost_of("elevenlabs", bad)


ROWS = ("| 2026-12-07 10:00:00 | Lyria | bed 1 | 1 track | $0.95 | $0.95 | done |\n"
        "| 2026-12-07 10:01:00 | Lyria | bed 2 | 1 track | $0.95 | $1.90 | done |\n")


def _ledger_text(header="| Time | Service | What | Units | Cost | Running total | State |",
                 rule="|---|---|---|---|---|---|---|", rows=ROWS):
    return "# Spend\n\nRunning total before it: $0.00\n\n" + header + "\n" + rule + "\n" + rows


def test_ledger_with_a_renamed_header_keeps_its_rows_and_refuses(tmp_path):
    f = tmp_path / "spend.md"
    text = _ledger_text(header="| When | Service | What | Units | Cost | Running total | State |")
    f.write_text(text, encoding="utf-8")
    led = Ledger(f, 1.0)
    with pytest.raises(EVError, match=r"spend\.md.*\| Time \| Service"):
        led.begin("lyria", "bed 3", "1 track", 0.01)
    assert f.read_text(encoding="utf-8") == text  # never wiped
    with pytest.raises(EVError, match=r"spend\.md"):
        led.total()


def test_ledger_reads_a_spaced_rule_line(tmp_path):
    f = tmp_path / "spend.md"
    f.write_text(_ledger_text(rule="| --- | :---: | --- | --- | ---: | --- | --- |"), encoding="utf-8")
    led = Ledger(f, 2.0)
    assert led.total() == 1.90
    with pytest.raises(EVError, match="would be passed"):
        led.begin("lyria", "bed 3", "1 track", 0.11)
    assert led.begin("lyria", "bed 3", "1 track", 0.10) == 3


@pytest.mark.parametrize("cell", ["$abc", "", "$nan", "$inf", "about $1"])
def test_ledger_refuses_an_unreadable_cost_cell(tmp_path, cell):
    f = tmp_path / "spend.md"
    text = _ledger_text(rows=ROWS + f"| 2026-12-07 10:02:00 | Lyria | bed 3 | 1 track | {cell} | $1.90 | done |\n")
    f.write_text(text, encoding="utf-8")
    led = Ledger(f, 100.0)
    with pytest.raises(EVError, match=r"spend\.md.*cost"):
        led.total()
    with pytest.raises(EVError, match=r"spend\.md.*cost"):
        led.begin("lyria", "bed 4", "1 track", 0.01)
    assert f.read_text(encoding="utf-8") == text


def test_ledger_keeps_text_without_a_table(tmp_path):
    f = tmp_path / "spend.md"
    f.write_text("# Spend\n\nMy own notes about the budget.\n", encoding="utf-8")
    Ledger(f, 1.0).begin("lyria", "bed", "1 track", 0.08)
    text = f.read_text(encoding="utf-8")
    assert "My own notes about the budget." in text and Ledger(f, 1.0).total() == 0.08


_RACER = r"""
import sys, time
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from explainer.errors import EVError
from explainer import spend
real_read = spend.Ledger._read
def slow_read(self):  # widen the window between reading the total and writing the row
    text = real_read(self)
    time.sleep(0.5)
    return text
spend.Ledger._read = slow_read
start = Path(sys.argv[3])
while not start.exists():
    time.sleep(0.01)
try:
    spend.Ledger(Path(sys.argv[2]), 1.0).begin("lyria", "bed", "1 track", 0.60)
    print("PASSED")
except EVError as e:
    print("REFUSED", e)
"""


def test_two_processes_racing_on_the_cap_only_one_passes(tmp_path):
    import subprocess
    import sys
    from conftest import REPO
    scripts = REPO / "explainer-videos" / "scripts"
    script = tmp_path / "racer.py"
    script.write_text(_RACER, encoding="utf-8")
    go = tmp_path / "go"
    procs = [subprocess.Popen([sys.executable, str(script), str(scripts), str(tmp_path / "spend.md"), str(go)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
             for _ in range(2)]
    go.write_text("", encoding="utf-8")
    outs = [p.communicate(timeout=60) for p in procs]
    said = sorted(o[0].split()[0] if o[0] else o[1] for o in outs)
    assert said == ["PASSED", "REFUSED"], outs
    assert Ledger(tmp_path / "spend.md", 1.0).total() == 0.60


def test_a_stale_claim_names_the_part_file_to_delete(tmp_path):
    # A process killed mid-call leaves its claim; music would refuse that bed number for good without a way out.
    out = tmp_path / "music" / "bed-1.mp3"
    out.parent.mkdir()
    (out.parent / "bed-1.mp3.part").write_text("", encoding="utf-8")
    with pytest.raises(EVError) as e:
        spend.claim(out)
    assert str(out.parent / "bed-1.mp3.part") in str(e.value) and "delete" in str(e.value)
    out.write_bytes(b"made")
    (out.parent / "bed-1.mp3.part").unlink()
    with pytest.raises(EVError, match=r"bed-1\.mp3 exists: it is never overwritten"):
        spend.claim(out)


def test_ledger_closes_only_an_open_row(tmp_path):
    led = Ledger(tmp_path / "spend.md", 5.0)
    row = led.begin("lyria", "bed", "1 track", 0.08)
    led.close(row, "done")
    with pytest.raises(EVError, match=r"row 1 is already done"):
        led.close(row, "failed")
    assert "| done |" in (tmp_path / "spend.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("cap", [float("nan"), float("inf"), -1.0, "5", None, True])
def test_ledger_refuses_a_cap_that_is_not_an_amount(tmp_path, cap):
    with pytest.raises(EVError, match="cap"):
        Ledger(tmp_path / "spend.md", cap)


@pytest.mark.parametrize("cost", ["0.08", None])
def test_ledger_open_refuses_a_cost_that_is_not_a_number(tmp_path, cost):
    with pytest.raises(EVError, match="cost"):
        Ledger(tmp_path / "spend.md", 5.0).begin("lyria", "bed", "1 track", cost)
    with pytest.raises(EVError, match="units"):
        prices.cost_of("lyria", cost)
