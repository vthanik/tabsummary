"""The last note of a figure explains the short forms that the figure prints."""

from __future__ import annotations

import pandas as pd
import pytest
import tabular_report as tr

import tabular_summary as ts
from tabular_summary._abbreviations import of_figure
from tabular_summary.plot._base import note_lines

LAB = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5, 6] * 2,
        "arm": ["A", "A", "A", "B", "B", "B"] * 2,
        "week": [1] * 6 + [2] * 6,
        "value": [1.0, 2, 4, 3, 5, 4, 2, 3, 6, 5, 7, 8],
    }
)
TIMES = pd.DataFrame(
    {"months": [2, 4, 5, 9, 3, 8], "died": [1, 1, 0, 1, 1, 0], "arm": list("AAABBB")}
)
BEST = pd.DataFrame(
    {"id": range(1, 7), "change": [-60, -20, 5, 30, -10, 12.0],
     "best": ["PR", "SD", "SD", "PD", "SD", "NE"]}
)  # fmt: skip


def means(**words):
    data = {"id": "id", "by": "arm", "time": "week"}
    return ts.plot.means(LAB, "value", **(data | words))


def test_a_figure_of_means_explains_the_interval_and_the_size():
    plot = means()
    assert plot.notes[-1] == (
        "Abbreviations: CI, confidence interval; N, number of subjects in the group."
    )
    assert not any("Abbreviations" in note for note in plot.notes[:-1])


def test_only_what_the_figure_prints_is_explained():
    plot = ts.plot.hazard(TIMES, time="months", event={"died": 1}, by="arm", width=5)
    assert not any("quartile" in note or "estimable" in note for note in plot.notes)
    curve = ts.plot.survival(TIMES, time="months", event={"died": 1}, by="arm")
    assert "Q1" not in " ".join(curve.notes)
    # The upper limit of the median is not reached, and the legend prints it.
    assert "NE, not estimable" in curve.notes[-1]


@pytest.mark.parametrize("short", ["SD", "NE"])
def test_a_response_with_the_name_of_a_statistic_is_not_explained(short):
    plot = ts.plot.waterfall(BEST, "change", id="id", color="best")
    drawn = [t.label for s in plot._draft.sections for t in s.entries]
    assert any(short in text for text in drawn)
    assert not any("standard" in n or "estimable" in n for n in plot.notes)


def test_the_statistic_sd_is_explained():
    assert "SD, standard deviation" in means(stats="mean (sd)").notes[-1]


def test_a_note_that_defines_it_is_enough():
    line = of_figure(["n = 12", "N = 5"], ["r = Pearson. n = subjects with both."])
    assert line == "Abbreviations: N, number of subjects."
    assert "n, number of subjects" in of_figure([], ["n = 189."])


def test_the_line_stands_alone_below_the_other_notes():
    lines = note_lines(means().notes, 1000)
    assert lines[-1].startswith("Abbreviations:") and len(lines) > 1
    assert not any("Abbreviations" in text for text in lines[:-1])
    assert note_lines([], 1000) == []


def test_your_own_text_replaces_or_removes_the_line():
    line = means().notes[-1]
    assert means(texts={line: "CI, credible interval."}).notes[-1] == (
        "CI, credible interval."
    )
    assert not any("Abbreviations" in n for n in means(texts={line: None}).notes)


def test_a_report_prints_it_below_the_footnotes_of_the_user(tmp_path):
    plot = means()
    _, said = plot.__tabular_report__()
    assert said["last_footnotes"] == [plot.notes[-1]]
    assert plot.notes[-1] not in said["footnotes"]
    path = tmp_path / "one.rtf"
    tr.figure(plot).footnote("Source: ADLB").save(path)
    text = path.read_text()
    assert text.index("Source: ADLB") < text.index("Abbreviations:")
