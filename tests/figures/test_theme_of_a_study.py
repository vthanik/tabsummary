"""One theme for the study: footnotes and words of a figure, as in a table."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pdfplumber
import pytest
import tabreport as tr
from looking import texts
from test_study import PEOPLE

import tabsummary as ts

SOURCE = "Source: the trial."
OURS = (
    tr.Theme()
    .font("Arial", fontsize=8)
    .replace_text({"Placebo": "PBO"})
    .formats(decimal_mark=",")
    .add_footnote(SOURCE)
)


def study(theme: Any = OURS) -> Any:
    return ts.subject_data(PEOPLE, id="id", by="arm").theme(theme)


def printed(plot: Any) -> str:
    """What a file of the figure alone says."""
    if not hasattr(plot, "_sheet"):
        return " ".join(texts(plot._layout_of()))
    page, placed = plot._sheet()
    return " ".join([*texts(page), *(x for one in placed for x in texts(one.page))])


def in_a_report(given: Any) -> str:
    """The words of the PDF file."""
    with TemporaryDirectory() as folder:
        file = Path(folder) / "a.pdf"
        tr.Report(given).save(file)
        with pdfplumber.open(file) as pages:
            return " ".join(page.extract_text() for page in pages.pages)


def box(**words: Any) -> Any:
    return study().plot.boxplot("age", **words)


# ---- the footnotes


def test_a_figure_alone_has_the_footnote_of_the_study(tmp_path: Path) -> None:
    box().save(tmp_path / "a.svg")
    assert printed(box()).count(SOURCE) == 1
    text = printed(box().add_footnote("Draft."))
    assert text.index("Draft.") < text.index(SOURCE)
    assert printed(box().add_footnote(SOURCE)).count(SOURCE) == 1
    assert SOURCE not in printed(box().add_footnote(visible=False))


def test_each_page_has_it() -> None:
    for page in box(pages="sex")._pages():
        assert printed(page).count(SOURCE) == 1


def test_in_a_report_it_stands_once() -> None:
    for figure in (box(), box().theme("journal"), box().add_footnote("Draft.")):
        assert in_a_report(figure).count(SOURCE) == 1


def test_a_footnote_with_the_name_of_the_program() -> None:
    ours = tr.Theme().add_footnote("Made by {program}.", {"SD": "standard deviation"})
    text = printed(study(ours).plot.boxplot("age"))
    assert "Made by " in text and "{program}" not in text


def test_the_theme_of_one_figure_has_a_footnote_too() -> None:
    plot = box().theme(tr.Theme().add_footnote("Only here."))
    for text in (printed(plot), in_a_report(plot)):
        assert text.count("Only here.") == 1 and text.count(SOURCE) == 1


@pytest.mark.parametrize("letters", [True, False])
def test_a_combined_figure_has_it_once(letters: bool) -> None:
    both = ts.plot.combine([box(), box().add_footnote("Draft.")], letters=letters)
    for one in (both, both.theme("journal")):
        assert printed(one).count(SOURCE) == 1
        assert printed(one).index("Draft.") < printed(one).index(SOURCE)
        assert in_a_report(one).count(SOURCE) == 1


# ---- another look on top


@pytest.mark.parametrize("look", ["journal", tr.Theme("journal").font("Courier New")])
def test_the_words_of_the_study_stay_below_another_look(look: Any) -> None:
    table = study().table().add_summary("age", stats="mean").theme(look)
    assert "PBO" in str(table) and "Placebo" not in str(table)
    plots = [
        box().theme(look), study().plot_theme(look).plot.boxplot("age"),
        ts.plot.combine([box()]).theme(look),
    ]  # fmt: skip
    for plot in plots:
        text = printed(plot)
        assert "PBO" in text and "Placebo" not in text and SOURCE in text
        assert plot._looks().base().names[0] != "Arial"
        assert plot._looks().words("formats")["decimal_mark"] == ","


def test_the_letters_of_the_study_stay_below_a_theme_of_the_same_base() -> None:
    plot = box().theme(tr.Theme().replace_text({"Drug": "Active"}))
    assert plot._looks().base().names[0] == "Arial"
    assert "PBO" in printed(plot) and "Active" in printed(plot)


def test_an_object_as_a_theme_keeps_the_words() -> None:
    from types import SimpleNamespace

    plot = box().theme(SimpleNamespace(fontsize=10))
    assert plot._looks().base().size == 10
    assert "PBO" in printed(plot) and SOURCE in printed(plot)


# ---- a figure with p-values --------------------------------------------------------


def p_values(plot: Any) -> list[str]:
    found = plot._spec.statistics
    return [str(x["text"]) for x in found if x["statistic"] == "p-value"]


def test_a_comparison_leaves_the_theme_of_the_study() -> None:
    """It draws the figure anew."""
    plot = box().add_comparison("p-value")
    for one in (plot.theme("journal"), plot.precision(p=".4f").theme("journal")):
        assert one._looks().words("replace_text")["changes"] == {"Placebo": "PBO"}
        assert one._looks().last_notes() == plot._looks().last_notes() != []


def test_the_decimals_of_p_values_come_from_the_study() -> None:
    """The step of the figure itself wins, and the journal look leaves them."""
    exact = study(tr.Theme().precision(p=".5f", mean=".2f"))
    plain = box().add_comparison("p-value")
    plot = exact.plot.boxplot("age").add_comparison("p-value")
    (three,), (five,) = p_values(plain), p_values(plot)
    assert (len(three), len(five)) == (5, 7)
    assert abs(float(three) - float(five)) <= 0.0005
    assert p_values(plot.theme("journal")) == [five]
    assert [len(x) for x in p_values(plot.precision(p=".4f"))] == [6]


def test_the_last_format_of_the_study_counts() -> None:
    twice = study(tr.Theme().precision(p=".5f").precision(p=".4f"))
    plot = twice.plot.boxplot("age").add_comparison("p-value")
    assert [len(x) for x in p_values(plot)] == [6]


# ---- with .plot_theme(), and several studies in one figure


@pytest.mark.parametrize(
    "look", ["journal", "clinical", tr.Theme("journal").font("Courier New")]
)
def test_the_theme_and_the_plot_theme_in_any_order(look: Any) -> None:
    """The look of the figures was lost if ``.theme()`` came last."""
    plain = ts.subject_data(PEOPLE, id="id", by="arm")
    red = {"Placebo": "red"}
    first = plain.plot_theme(look, colors=red).theme(OURS).plot.boxplot("age")
    last = plain.theme(OURS).plot_theme(look, colors=red).plot.boxplot("age")
    assert first._looks().says == last._looks().says
    assert printed(first) == printed(last) and SOURCE in printed(first)
    again = plain.plot_theme(look).theme(tr.Theme()).theme(OURS).plot.boxplot("age")
    assert again._looks().says == study().plot_theme(look).plot.boxplot("age")._looks(
    ).says  # fmt: skip


def test_figures_of_studies_with_different_themes_do_not_stand_together() -> None:
    """One panel had "PBO" and the other one "Placebo", with the footnotes of both."""
    other = study(tr.Theme().add_footnote("Other.")).plot.boxplot("age")
    with pytest.raises(ts.InputError, match=r"combine\(\): .*different themes"):
        ts.plot.combine([box(), other])
    same = study(deepcopy(OURS)).plot.boxplot("age")
    assert printed(ts.plot.combine([box(), same])).count(SOURCE) == 1
    alone = ts.plot.boxplot(PEOPLE, "age")  # of no study
    assert printed(ts.plot.combine([box(), alone])).count(SOURCE) == 1
