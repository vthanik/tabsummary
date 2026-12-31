"""Spider plot: every line is compared with the rows of the data."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary._old_plot._colors import RESPONSES

DATA = Path(__file__).parents[2] / "docs" / "examples" / "data"
ADSL = pd.read_csv(DATA / "cancer_adsl.csv")
ADTR = pd.read_csv(DATA / "cancer_adtr.csv")
ADRS = pd.read_csv(DATA / "cancer_adrs.csv")
SHOWN = ADSL[(ADSL["STAGE"] == "III") & (ADSL["TRT01P"] == "New drug")]
SCANS = ADTR[ADTR["USUBJID"].isin(SHOWN["USUBJID"])].dropna(subset=["PCHG"])
LAST = SCANS.groupby("USUBJID")["MONTH"].max()
FOUR = pd.DataFrame(
    {"id": list("aabb"), "day": [10, 30, 20, 90], "change": [-20.0, 40, 9, 60],
     "r": ["NE", "NE", None, None]}
)  # fmt: skip


def trial(data=ADTR, **more):
    people = ts.subject_data(
        ADSL, id="USUBJID", where={"STAGE": "III", "TRT01P": "New drug"}
    )
    return people.plot.spider(data, "PCHG", x="MONTH", **more)


def draw(data=FOUR, **more):
    return ts.plot.spider(data, "change", **{"x": "day", "id": "id", **more})


def marks(plot, part="lines", panel=0, shape=None):
    found = plot._layout_of().plots[panel].marks
    return [m for m in found if m.part == part and shape in (None, m.shape)]


def lines(plot, panel=0):
    return sorted(
        [*zip(m.x.tolist(), m.y.tolist(), strict=True)]
        for m in marks(plot, "lines", panel, "line")
    )


def legend(plot):
    return texts(plot._layout_of(), "legend")


@pytest.mark.parametrize("engine", [pd.DataFrame, pl.from_pandas])
def test_lines_are_the_rows_of_the_data(engine):
    plot = trial(engine(ADTR.sample(frac=1, random_state=1)))
    want = [
        [*zip(own["MONTH"].astype(float), own["PCHG"], strict=True)]
        for _, own in SCANS.sort_values("MONTH").groupby("USUBJID")
    ]
    assert lines(plot) == sorted(want)
    assert len(plot.numbers) == len(SCANS)
    assert not faults(plot._layout_of())


def test_lines_start_at_0_and_the_added_start_has_no_symbol():
    plot = draw()
    assert lines(plot) == [
        [(0, 0), (10, -20), (30, 40)], [(0, 0), (20, 9), (90, 60)]
    ]  # fmt: skip
    assert "All lines start at time 0 with a change of 0." in plot.notes
    assert not any("time 0" in n for n in trial().notes)  # the data hold it
    assert all(0 not in m.x for m in marks(draw(), "points"))


def test_from_zero_can_be_left_out():
    plot = draw(from_zero=False)
    assert lines(plot) == [[(10, -20), (30, 40)], [(20, 9), (90, 60)]]
    assert not any("time 0" in n for n in plot.notes)
    start = FOUR.assign(day=[0, 30, 20, 90])
    assert [(0, -20), (30, 40)] in lines(draw(start))


def test_time_is_shown_in_another_unit():
    plot = draw(time_unit="days", show_in="weeks", marks={"End": {}})
    assert sorted(m[-1][0] for m in lines(plot)) == pytest.approx([30 / 7, 90 / 7])
    assert "Time (weeks)" in texts(plot._layout_of(), "axis_labels")
    named = draw(time_unit="days", show_in="weeks", labels={"day": "Survival"})
    assert "Survival (weeks)" in texts(named._layout_of(), "axis_labels")
    (m,) = marks(plot, "marks")
    assert sorted(m.x) == pytest.approx([30 / 7, 90 / 7])


def test_color_is_the_recorded_response():
    plot = trial(color="BOR")
    found = plot.numbers.drop_duplicates("subject").set_index("subject")["group"]
    assert (found == ADSL.set_index("USUBJID")["BOR"].loc[found.index]).all()
    for m in marks(plot):
        assert m.own["color"] == RESPONSES[m.group]
    many = found.value_counts()
    assert [t for t in legend(plot) if "(" in t] == [
        f"{r} ({many[r]})" for r in RESPONSES if r in many
    ]


def test_the_response_can_come_from_another_table():
    plot = trial(color={"data": ADRS, "value": "AVALC"})
    found = plot.numbers.drop_duplicates("subject").set_index("subject")["group"]
    want = ADRS.set_index("USUBJID")["AVALC"].reindex(found.index)
    assert (found == want.fillna("Not recorded")).all()


def test_unknown_looks_different_and_the_levels_of_the_user_are_all_listed():
    plot = draw(color="r")
    assert {"NE (1)", "Not recorded (1)"} <= {*legend(plot.legend("bottom"))}
    assert len({m.own["color"] for m in marks(plot)}) == 2
    every = draw(FOUR.assign(r="PR"), color="r", levels={"r": ["CR", "PR"]})
    assert "CR (0)" in legend(every)
    names = {"r": {"Not good": ["NE", "PD"], "Good": "PR"}}
    said = {"data": FOUR[["id", "r"]].dropna().drop_duplicates(), "value": "r"}
    assert "Not good (1)" in legend(draw(color=said, levels=names).legend("bottom"))
    said = {"data": said["data"], "split": "r"}
    plot = draw(FOUR.drop(columns="r"), marks={"Seen": said}, levels=names)
    assert "Seen: Not good (1)" in legend(plot)


def test_panels_have_the_same_axes_and_colors():
    people = ts.subject_data(ADSL, id="USUBJID", by="TRT01P")
    plot = people.plot.spider(ADTR, "PCHG", x="MONTH", panels="TRT01P", color="BOR")
    page = plot._layout_of()
    assert not faults(page) and len(page.plots) == 2
    ends = [(p.x.scale.low, p.x.scale.high, p.y.scale.low, p.y.scale.high)
            for p in page.plots]  # fmt: skip
    assert ends[0] == ends[1]
    for i, p in enumerate(page.plots):
        own = ADTR[(ADTR["TRT01P"] == p.panel.name) & ADTR["PCHG"].notna()]
        assert len(marks(plot, "lines", i, "line")) == own["USUBJID"].nunique()
        assert all(m.own["color"] == RESPONSES[m.group] for m in marks(plot, panel=i))


def test_a_total_of_the_study_does_not_draw_a_subject_twice():
    people = ts.subject_data(ADSL, id="USUBJID", by="TRT01P", total=True)
    plot = people.plot.spider(ADTR, "PCHG", x="MONTH")
    want = ADTR.dropna(subset=["PCHG"])["USUBJID"].nunique()
    assert len(marks(plot, "lines", shape="line")) == want
    assert not any("Total" in t for t in legend(plot))


def test_highlight_names_a_few_and_makes_the_rest_gray():
    plot = trial(highlight=["C-028", "C-114"])
    assert {"C-028", "C-114"} <= {*legend(plot)}
    gray = [m for m in marks(plot) if m.own["color"] == "#C3C8CF"]
    assert len(gray) == len(LAST) - 2
    strong = [m.own["color"] for m in marks(plot) if m.own["color"] != "#C3C8CF"]
    assert len({*strong}) == 2 and "Others" in legend(plot)
    with pytest.raises(InputError, match="'P99' is not in this figure"):
        trial(highlight="P99")
    every = draw(highlight=["a", "b"])
    assert "Others" not in legend(every)


def test_a_line_at_0_but_not_on_a_log_axis_or_across_no_values():
    def across(plot):
        return [s for s in plot._layout_of().strokes if s.part == "reflines"]

    assert len(across(draw())) == 1
    more = {"from_zero": False}
    data = FOUR.assign(change=[4.0, 30, 9, 60])
    plot = draw(data, **more).y_axis(scale="log").x_axis(scale="log")
    p = plot._layout_of().plots[0]
    assert not across(plot)
    assert 0 < p.y.scale.low <= 4 and 0 < p.x.scale.low <= 10
    p = draw(data, **more)._layout_of().plots[0]
    assert p.y.scale.low <= 0 and p.x.scale.low <= 0
    empty = draw(FOUR.assign(change=np.nan))
    assert "No values" in texts(empty._layout_of()) and not across(empty)


def test_a_shorter_axis_cuts_and_says_so():
    plot = trial().x_axis(limits=(0, 6))
    assert any("Outside the range of the axes" in n for n in plot.notes)


def test_the_number_still_followed():
    plot = trial().axis_table("n").x_axis(ticks="every 6")
    page = plot._layout_of()
    ticks = range(0, int(LAST.max()) + 1, 6)
    want = [str(int((t <= LAST).sum())) for t in ticks]
    found = texts(page, "axis_table")
    assert "Number still followed" in found
    assert [t for t in found if t.isdigit()][: len(want)] == want
    assert "axis_table" not in {t.part for t in trial()._layout_of().texts}
    with pytest.raises(InputError, match="'mean' is not known here"):
        trial().axis_table("mean")._layout_of()


def test_marks_without_a_day_stand_at_the_end():
    plot = trial(marks={"Ongoing": {"where": {"EOTSTT": "ONGOING"}}})
    plot = plot.marks(group="Ongoing", marker="arrow")
    assert not faults(plot._layout_of())
    rows = plot.numbers[plot.numbers["mark"] == "Ongoing"].set_index("subject")["x"]
    going = SHOWN.loc[SHOWN["EOTSTT"] == "ONGOING", "USUBJID"]
    assert rows.to_dict() == {i: LAST[i] for i in going if i in LAST.index}
    assert f"Ongoing ({len(rows)})" in legend(plot)


def test_a_mark_between_two_visits_lies_on_the_line():
    seen = pd.DataFrame({"id": ["a", "a"], "day": [20, 50], "what": ["Liver", "Lung"]})
    said = {"data": seen, "day": "day", "text": "what"}
    plot = draw(marks={"New lesion": said})
    (m,) = marks(plot, "marks")
    assert [*zip(m.x, m.y, strict=True)] == [(20, 10), (50, 40)]
    assert {"Liver", "Lung"} <= {*texts(plot._layout_of(), "data_labels")}


def test_few_rows_and_missing_values():
    for n in (0, 1):
        plot = draw(FOUR.head(n))
        assert not faults(plot._layout_of()) and len(lines(plot)) == n
    lost = pd.DataFrame({"id": ["a"], "day": [np.nan], "change": [5.0]})
    assert any(
        "1 " in n and "missing" in n for n in draw(pd.concat([FOUR, lost])).notes
    )
    with pytest.raises(InputError, match=r"has 2 values of change"):
        draw(pd.concat([FOUR, FOUR.head(1)]))


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"x": None}, "name the column with the time"),
        ({"id": None}, "name the column with the subject"),
        ({"x": "r"}, "must hold numbers"),
        ({"x": "date"}, "Calculate the days first"),
        ({"marks": {"M": {"day": "date"}}}, "Use dates everywhere"),
        ({"marks": {"M": {"symbol": "star"}}}, "'symbol' is a method"),
        ({"marks": {"NE": {}}, "color": "r"}, "also a value of r"),
        ({"show_in": "weeks"}, "needs time_unit="),
    ],
)
def test_errors_say_what_to_write(more, says):
    with pytest.raises(InputError, match=says):
        draw(FOUR.assign(date=pd.Timestamp("2024-01-31")), **more)


@pytest.mark.parametrize("word", ["total", "pool"])
def test_a_subject_has_one_line_so_there_are_no_added_groups(word):
    with pytest.raises(TypeError, match=word):
        draw(**{word: True})


@pytest.mark.parametrize("size", [5, 12])
def test_many_groups_and_small_figures_stay_readable(size):
    data = pd.concat(
        [
            FOUR.assign(id=FOUR["id"] + str(i), arm=f"{'Long ' * 5}{i}")
            for i in range(12)
        ]
    )
    plot = draw(data, by="arm").font(fontsize=size)
    assert not faults(plot._layout_of())
    assert not faults(trial(color="BOR").layout(width=3.5, height=4)._layout_of())


def test_names_at_the_lines_do_not_hide_what_a_symbol_means():
    plot = draw(color="r", marks={"Died": {}}).legend("lines")
    assert "NE" in legend(plot) and "Died (2)" in legend(plot)


def test_a_highlighted_line_with_a_color_has_its_name_at_its_end():
    plot = trial(highlight="C-028", color="BOR")
    assert "C-028" in texts(plot._layout_of(), "data_labels")
