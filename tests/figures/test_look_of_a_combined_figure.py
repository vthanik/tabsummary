"""The look and the title of several figures in one, said once for the whole."""

from __future__ import annotations

from types import SimpleNamespace as Look
from typing import Any

import numpy as np
import pandas as pd
import pytest
import tabreport as tr
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

R = np.random.default_rng(3)
N = 80
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": R.choice(["Drug", "Placebo"], N),
        "age": R.normal(60, 9, N).round(1),
        "weight": R.normal(75, 9, N).round(1),
    }
)
STUDY = ts.subject_data(PEOPLE, id="id", by="arm")
SERIF = "Times New Roman"


@pytest.fixture
def ages() -> Any:
    return STUDY.plot.boxplot("age")


@pytest.fixture
def both(ages: Any) -> Any:
    return ts.plot.combine([ages, STUDY.plot.ecdf("weight")], letters=True)


def every(whole: Any) -> list[Any]:
    return [one for row in whole._rows for one in row]


def title_of(whole: Any) -> list[tuple[str, float]]:
    """Each line of the title, and where it stands, from 0 at the lower edge to 1."""
    page = whole._sheet()[0]
    found = [t for t in page.texts if t.part == "title"]
    assert faults(page) == []
    return [
        (line, round(t.y / page.height, 2))
        for line, t in zip(texts(page, "title"), found, strict=True)
    ]


# ---- .theme() and .font()


def test_a_theme_changes_each_figure(both: Any, ages: Any) -> None:
    for one in every(both.theme("journal")):
        assert one._looks().base().names[0] == SERIF
    look = Look(fontsize=7, colors=["black", "#777777"])
    for one in every(both.theme(look)):
        assert one._looks().base().size == 7
        assert one._looks().words("lines", "Placebo")["color"] == "#777777"
    assert ages._looks().base().names[0] != SERIF  # the single one stays


def test_a_theme_of_the_whole_leaves_what_a_figure_says(ages: Any) -> None:
    large = ts.plot.combine([ages.font(fontsize=10), ages]).theme(Look(fontsize=7))
    assert [f._looks().base().size for f in every(large)] == [10, 7]


def test_the_title_of_a_part_stays_above_it_with_a_theme(ages: Any) -> None:
    named = ts.plot.combine([ages.title("Age"), ages.title("Again")]).theme("journal")
    for one in every(named):
        assert not one._looks().words("title")["below"]


def test_a_font_changes_each_figure_and_the_letters(both: Any) -> None:
    small = both.font(fontsize=6)
    assert {f._looks().base().size for f in every(small)} == {6}
    letters = [t for t in small._sheet()[0].texts if t.part == "letters"]
    assert {t.font.size for t in letters} == {8}
    assert {f._looks().base().color for f in every(both.font(color="navy"))} == {"navy"}


@pytest.mark.parametrize(
    "wrong", [lambda f: f.theme("dark"), lambda f: f.font("No such font")]
)
def test_a_wrong_theme_or_font_stops(both: Any, wrong: Any) -> None:
    with pytest.raises(InputError, match=r"dark|No such font"):
        wrong(both)


# ---- .title()


def test_a_title_stands_above_all_figures(both: Any) -> None:
    (first, high), (second, lower) = title_of(both.title("Figure 1", "Age and weight"))
    assert (first, second) == ("Figure 1", "Age and weight")
    assert 1 > high > lower > 0.9


def test_the_title_has_its_own_room(both: Any) -> None:
    plain, named = both._sheet()[0], both.title("Figure 1")._sheet()[0]
    assert named.height > plain.height + 10
    fixed = both.title("Figure 1").layout(height=5)
    assert fixed._sheet()[0].height == 360
    assert title_of(fixed)


def test_the_title_of_an_article_stands_below(both: Any) -> None:
    for whole in (
        both.theme("journal").title("Figure 1", "Age and weight"),
        both.title("Figure 1", "Age and weight").theme("journal"),
    ):
        ((line, high),) = title_of(whole)
        assert line == "Figure 1. Age and weight"
        assert high < 0.3


def test_the_title_of_the_first_figure_is_not_that_of_the_whole(ages: Any) -> None:
    parts = ts.plot.combine([ages.title("Age", color="red"), ages.title("Again")])
    whole = parts.title("Both")
    assert [line for line, _ in title_of(whole)] == ["Both"]
    page, placed = whole._sheet()
    (title,) = (t for t in page.texts if t.part == "title")
    assert title.font.color != "red"
    assert [texts(one.page, "title") for one in placed] == [["Age"], ["Again"]]


def test_a_second_title_replaces_the_first_and_a_look_keeps_the_text(both: Any) -> None:
    whole = both.title("One").title("Two").title(color="navy", fontsize=14)
    assert [line for line, _ in title_of(whole)] == ["Two"]
    (title,) = (t for t in whole._sheet()[0].texts if t.part == "title")
    assert (title.font.color, title.font.size) == ("navy", 14)


def test_a_report_takes_the_title(both: Any, tmp_path: Any) -> None:
    whole = both.title("Figure 1", "Age and weight")
    told = whole.__tabreport__()
    assert told["title"] == ["Figure 1", "Age and weight"]
    assert "title" not in both.__tabreport__()
    drawn = told["data"].combined._sheet()[0]
    assert texts(drawn, "title") == []
    tr.Report(whole).save(tmp_path / "both.pdf")


def test_the_plain_figure_stays_the_same(both: Any) -> None:
    before = both._repr_png_()
    both.title("Figure 1").theme("journal")
    assert both._repr_png_() == before


def test_other_changes_belong_to_each_figure(both: Any) -> None:
    with pytest.raises(AttributeError, match=r"no \.grid\(\).*\.theme\(\)"):
        both.grid()


# ---- one rule: what a figure says itself lies on top of the whole


def fonts(whole: Any) -> list[tuple[str, float]]:
    bases = [one._looks().base() for one in every(whole)]
    return [(base.names[0], base.size) for base in bases]


def test_a_figure_keeps_its_own_theme_and_font(ages: Any) -> None:
    usual = ages._looks().base().names[0]
    one = ts.plot.combine([ages.theme("clinical"), ages]).theme("journal")
    assert [name for name, _ in fonts(one)] == [usual, SERIF]
    two = ts.plot.combine([ages.font(fontsize=14), ages]).font(fontsize=9)
    assert [size for _, size in fonts(two)] == [14, 9]
    three = ts.plot.combine([ages.font("Courier New"), ages]).theme("journal")
    assert [name for name, _ in fonts(three)] == ["Courier New", SERIF]
    four = ts.plot.combine([ages.theme(Look(fontsize=7)), ages])
    assert fonts(four.font("Courier New", fontsize=9)) == [
        ("Courier New", 7), ("Courier New", 9)
    ]  # fmt: skip


def test_the_second_look_of_the_whole_replaces_the_first(both: Any) -> None:
    usual = fonts(both)[0][0]
    again = both.theme("journal").theme("clinical").font(fontsize=6).font(fontsize=9)
    assert fonts(again) == [(usual, 9)] * 2
    assert fonts(both.font(fontsize=6).theme("journal")) == [(SERIF, 6)] * 2
    two = both.font(fontsize=6).font("Courier New")
    assert fonts(two) == [("Courier New", 6)] * 2


def test_the_theme_of_a_study_is_not_that_of_a_figure() -> None:
    plot = STUDY.plot_theme(Look(fontsize=7)).plot.boxplot("age")
    whole = ts.plot.combine([plot, plot.font(fontsize=10)])
    assert [name for name, _ in fonts(whole.theme("journal"))] == [SERIF] * 2
    assert [size for _, size in fonts(whole.font(fontsize=9))] == [9, 10]


@pytest.mark.parametrize(
    "own", [lambda f: f.theme("clinical"), lambda f: f.theme(Look(fontsize=12))]
)
def test_the_title_of_the_whole_has_the_look_of_the_whole(ages: Any, own: Any) -> None:
    """Title, letters and notes are those of figures that say nothing themselves."""
    found = []
    for first in (own(ages), ages):
        whole = ts.plot.combine([first, ages], letters=True).theme("journal")
        whole = whole.title("Figure 1", "Age").font(fontsize=9)
        ((line, high),) = title_of(whole)
        assert line == "Figure 1. Age"
        assert high < 0.3
        found.append({(t.part, t.font) for t in whole._sheet()[0].texts})
    assert found[0] == found[1]
    assert {font.names[0] for _, font in found[0]} == {SERIF}


# ---- title, notes and letters: the whole, then the study, then the default


def around(whole: Any) -> tuple[set[tuple[Any, ...]], bool]:
    """Each text around the figures with its letters, and if the title is below."""
    page = whole.title("Whole")._sheet()[0]
    (title,) = (t for t in page.texts if t.part == "title")
    found = {(t.part, t.font) for t in page.texts}
    assert {part for part, _ in found} >= {"title", "letters", "add_footnote"}
    return found, title.y < page.height / 2


def names(found: set[tuple[Any, ...]]) -> set[str]:
    return {font.names[0] for _, font in found}


@pytest.mark.parametrize(
    "own",
    [
        lambda f: f.theme("journal"),
        lambda f: f.font("Courier New"),
        lambda f: f.font(fontsize=11),
        lambda f: f.font(color="red"),
        lambda f: f.add_footnote(color="red", fontsize=14),
        lambda f: f.title("Own", color="red"),
    ],
    ids=["theme", "font", "size", "color", "note", "title"],
)
@pytest.mark.parametrize("look", [None, "clinical", "journal"])
def test_no_part_gives_its_look_to_the_whole(ages: Any, own: Any, look: Any) -> None:
    """The same title and notes, whichever part has a look of its own."""
    usual = ages._looks().base().names[0]
    found = []
    for parts in ([own(ages), ages], [ages, own(ages)], [ages, ages]):
        whole = ts.plot.combine(parts, letters=True)
        found.append(around(whole if look is None else whole.theme(look)))
    assert found[0] == found[1] == found[2]
    assert names(found[0][0]) == {SERIF if look == "journal" else usual}
    assert found[0][1] is (look == "journal")


def test_the_look_of_the_study_is_that_of_the_whole() -> None:
    plot = STUDY.plot_theme("journal").plot.boxplot("age")
    usual = STUDY.plot.boxplot("age")._looks().base().names[0]
    for parts in ([plot.theme("clinical"), plot], [plot, plot.theme("clinical")]):
        whole = ts.plot.combine(parts, letters=True)
        found, below = around(whole)
        assert (names(found), below) == ({SERIF}, True)
        found, below = around(whole.theme("clinical"))
        assert (names(found), below) == ({usual}, False)


def test_the_legend_of_all_has_the_colors_of_the_groups_and_the_font_of_all() -> None:
    weeks = pd.concat([PEOPLE.assign(week=w, value=R.normal(0, 1, N)) for w in (0, 4)])
    plot = STUDY.plot.means(weeks, "value", x="week").font("Courier New")
    one = plot.group("Drug", color="red").legend("bottom")
    whole = ts.plot.combine([one, one])
    page, _ = whole._sheet()
    looks = whole._looks()
    drawn = {k.entry.group: looks.look("lines", k.entry.group, own=k.entry.own)
             for k in page.keys}  # fmt: skip
    assert drawn["Drug"]["color"] == "red" != drawn["Placebo"]["color"]
    legend = {t.font.names[0] for t in page.texts if t.part == "legend"}
    assert legend == {STUDY.plot.boxplot("age")._looks().base().names[0]}


def test_a_comparison_keeps_the_theme_of_the_study_and_the_own_one() -> None:
    study = STUDY.theme(tr.Theme("journal"))
    plot = study.plot.boxplot("age")
    compared = plot.add_comparison("p-value", reference="Placebo")
    assert [s[2] for s in compared.__tabreport__()["steps"]] == [
        s[2] for s in plot.__tabreport__()["steps"]
    ]
    found, below = around(ts.plot.combine([compared, compared], letters=True))
    assert (names(found), below) == ({SERIF}, True)
    own = plot.theme("clinical").add_comparison("p-value", reference="Placebo")
    usual = STUDY.plot.boxplot("age")._looks().base().names[0]
    assert fonts(ts.plot.combine([own, plot]).theme("journal"))[0][0] == usual
