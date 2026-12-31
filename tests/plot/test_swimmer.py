"""Swimmer plot and marks: bars and symbols against a direct count in the data."""

from __future__ import annotations

from io import BytesIO

import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.colors import to_hex
from patients import doses, people
from pilot import pilot
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary._old_plot._colors import CHOICE, MARKS, brightness

SUBJECTS = people()
DOSES = doses(SUBJECTS)
EVENTS = pd.DataFrame(
    {
        "id": ["P01", "P01", "P02", "P03", "P03", "P04"],
        "day": [20, 5, 30, 12, np.nan, np.nan],
        "bad": ["N", "Y", "Y", "N", "Y", "N"],
    }
)


def draw(bars="days", subjects=SUBJECTS, **more):
    more = {"time_unit": "days", **more}
    return ts.subject_data(subjects, id="id", by="arm").plot.swimmer(bars, **more)


def bars(plot):
    """Subject, start and end of every bar, from the text beside its lane."""
    out = []
    for number, page in enumerate(plot.pages):
        page.canvas.draw()
        (ax,) = page.axes
        names = {
            round(t.xy[1], 3): t.get_text()
            for t in ax.texts
            if t.get_text() in set(SUBJECTS["id"])
        }
        for p in ax.patches:
            y = round(p.get_y() + p.get_height() / 2, 3)
            top = ax.transData.transform((0, y))[1]
            place = (number, -top)
            out.append((place, names[y], p.get_x(), p.get_x() + p.get_width()))
    return [one[1:] for one in sorted(out)]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_lanes_are_the_days_the_longest_first(engine):
    subjects = SUBJECTS if engine == "pandas" else pl.from_pandas(SUBJECTS)
    plot = draw(subjects=subjects)
    order = SUBJECTS.sort_values("days", ascending=False, kind="stable")
    want = [(i, 0.0, float(d)) for i, d in zip(order["id"], order["days"], strict=True)]
    assert bars(plot) == want
    assert list(plot.numbers["subject"]) == list(order["id"])
    # Two pages of the same length, not 25 and 5.
    assert [len(p.axes[0].patches) for p in plot.pages] == [15, 15]
    check_readable(plot)


def test_doses_are_bars_from_the_first_to_the_last_day():
    box = {"data": DOSES, "start": "start", "end": "end", "color": "dose"}
    plot = draw(box, show_in="weeks")
    want = [(i, (a - 1) / 7, b / 7) for i, a, b, _ in DOSES.itertuples(index=False)]
    found = bars(plot)
    assert len(found) == len(want) == 60
    for (i, a, b), (j, c, d) in zip(sorted(found), sorted(want), strict=True):
        assert i == j
        assert (a, b) == pytest.approx((c, d))
    assert {"54", "81"} <= set(words(plot.pages[0]))
    # Together they are as long as the time in the subject table.
    total = pd.DataFrame(found).groupby(0)[2].max() * 7
    assert np.allclose(total, SUBJECTS.set_index("id")["days"])


def test_inner_bars_lie_inside():
    inner = {"data": DOSES.assign(r="PR"), "start": "start", "end": "end", "color": "r"}
    plot = draw(inner_bars=inner)
    kinds = plot.numbers["part"].value_counts()
    assert kinds["bar"] == 30
    assert kinds["inner bar"] == 60
    assert "PR" in words(plot.pages[0]) and "SD" not in words(plot.pages[0])
    every = draw(inner_bars=inner, levels={"r": ["PR", "SD"]})
    assert "SD" in words(every.pages[0])


def test_plain_inner_bars_stand_out_and_are_in_the_legend():
    subjects = SUBJECTS.assign(half=SUBJECTS["days"] / 2)
    plot = ts.plot.swimmer(
        subjects, "days", id="id", inner_bars="half", labels={"half": "On the drug"}
    )
    assert "On the drug" in words(plot.pages[0])
    (section,) = plot.pages[0].sections
    (entry,) = section.entries
    lanes, inner = {}, {}
    for p in plot.pages[0].axes[0].patches:
        (lanes if p.get_height() > 0.5 else inner)[to_hex(p.get_facecolor())] = 1
    assert len(lanes) == len(inner) == 1
    assert [*inner] == [entry.look["facecolor"].lower()]
    a, b = (brightness(next(iter(c))) + 0.05 for c in (lanes, inner))
    assert a / b > 3
    said = ts.plot.swimmer(
        subjects, "days", id="id", inner_bars="half", colors={"half": "#C2410C"}
    )
    assert to_hex(said.pages[0].axes[0].patches[-1].get_facecolor()) == "#c2410c"


def test_a_bar_that_ends_before_it_starts_is_an_error():
    wrong = DOSES.assign(end=DOSES["start"] - 3)
    with pytest.raises(InputError, match="ends before it starts"):
        draw({"data": wrong, "start": "start", "end": "end"})


# ---- marks


def test_marks_from_another_table():
    plot = draw(
        marks={
            "Side effect": {"data": EVENTS, "day": "day"},
            "First one": {"data": EVENTS, "day": "day", "keep": "first"},
            "Bad one": {"data": EVENTS, "day": "day", "where": {"bad": "Y"}},
        }
    )
    rows = plot.numbers[plot.numbers["part"] == "mark"]
    found = {
        name: sorted(zip(own["subject"], own["start"], strict=True))
        for name, own in rows.groupby("mark")
    }
    assert found == {
        "Side effect": [("P01", 5), ("P01", 20), ("P02", 30), ("P03", 12)],
        "First one": [("P01", 5), ("P02", 30), ("P03", 12)],
        "Bad one": [("P01", 5), ("P02", 30)],
    }
    # The legend counts subjects. Event rows without a day are counted in a note.
    assert {"Side effect (3)", "First one (3)", "Bad one (2)"} <= set(
        words(plot.pages[0])
    )
    assert "Side effect: 2 rows with a missing day not shown." in plot.notes
    assert "Bad one: 1 row with a missing day not shown." in plot.notes


def test_an_empty_day_of_a_subject_means_it_did_not_happen():
    plot = draw(marks={"Death": {"day": "died"}})
    died = SUBJECTS["died"].notna().sum()
    assert f"Death ({died})" in words(plot.pages[0])
    assert not any("missing day" in n for n in plot.notes)


def test_split_makes_one_mark_for_each_reason():
    plot = draw(marks={"Stopped": {"split": "why"}})
    counts = SUBJECTS["why"].value_counts()
    want = {f"Stopped: {k} ({n})" for k, n in counts.items()}
    assert want <= set(words(plot.pages[0]))
    rows = plot.numbers[plot.numbers["part"] == "mark"].set_index("subject")
    assert dict(rows["start"]) == dict(zip(SUBJECTS["id"], SUBJECTS["days"] * 1.0,
                                           strict=True))  # fmt: skip


def test_no_two_marks_look_alike():
    full = len(CHOICE) * len(MARKS)
    many = {f"Event {i}": {"day": "days"} for i in range(full + 2)}
    plot = draw(marks=many, subjects=SUBJECTS.head(2))
    looks = set()
    for line in plot.pages[0].axes[0].lines:
        if line.get_marker() not in (None, "None"):
            shape = line.get_marker()
            filled = line.get_markerfacecolor() != "white"
            looks.add((str(shape), line.get_color(), filled))
    assert len(looks) == full + 2
    assert sum(not filled for _, _, filled in looks) == 2
    same = {"symbol": "cross", "color": "red", "fill": True}
    with pytest.raises(InputError, match="looks the same"):
        draw(marks={"A": same, "B": same})


def test_same_day_stands_above_never_beside():
    plot = draw(marks={k: {"day": "days"} for k in ("A", "B", "C")})
    check_readable(plot)
    ax = plot.pages[0].axes[0]
    places: dict[float, list[float]] = {}
    for line in ax.lines:
        if line.get_marker() not in (None, "None"):
            ((x, y),) = line.get_xydata()
            places.setdefault(x, []).append(y)
    assert set(places) == set(np.sort(SUBJECTS["days"])[::-1][:15].astype(float))
    for ys in places.values():
        assert len(ys) == 3
        assert min(np.diff(sorted(ys))) > 0.2
        assert max(ys) - min(ys) < 1


def test_arrow_starts_at_the_end_of_the_bar():
    plot = draw(marks={"Goes on": {"where": {"why": "Ongoing"}, "symbol": "arrow"}})
    rows = plot.numbers[plot.numbers["part"] == "mark"]
    assert len(rows) == (SUBJECTS["why"] == "Ongoing").sum()
    page = plot.pages[0]
    page.canvas.draw()
    arrows = [x for x in page.axes[0].lines if x.get_markersize() > 12]
    ax = page.axes[0]
    for one in arrows:
        start = ax.transData.transform(one.get_xydata()[0])[0]
        box = one.get_window_extent()
        assert box.x1 > start + 8
    assert arrows


def test_texts_at_the_end_and_beside():
    plot = draw(
        end_text="why", left_columns={"id": "Patient", "arm": "Drug"},
        marks={"Death": {"day": "died"}},
    )  # fmt: skip
    found = words(plot.pages[0])
    assert {"Patient", "Drug", "Drug A"} <= set(found)
    assert sum(found.count(w) for w in SUBJECTS["why"].unique()) == 15
    check_readable(plot)


def test_text_columns_start_below_their_heading():
    plot = draw(left_columns={"id": "Patient", "arm": "Drug", "days": "Days"})
    plot._repr_png_()
    edge = {}
    for t in plot.pages[0].axes[0].texts:
        edge.setdefault(t.get_text(), t.get_window_extent())
    assert edge["Drug A"].x0 == pytest.approx(edge["Drug"].x0, abs=2)
    number = str(SUBJECTS["days"].max())
    middle = [(b.x0 + b.x1) / 2 for b in (edge[number], edge["Days"])]
    assert middle[0] == pytest.approx(middle[1], abs=2)


@pytest.mark.parametrize("n", [0, 1, 3])
def test_few_subjects(n):
    plot = draw(subjects=SUBJECTS.head(max(n, 1)).iloc[: n or None], end_text="why")
    check_readable(plot)


def test_no_subjects():
    plot = ts.plot.swimmer(SUBJECTS.head(0), "days", id="id")
    check_readable(plot)
    assert not plot.axes.patches


def test_missing_and_negative_lengths():
    lost = SUBJECTS.assign(days=SUBJECTS["days"].astype(float))
    lost.loc[[2, 5], "days"] = np.nan
    plot = draw(subjects=lost)
    assert "2 of 30 subjects are not shown: 2 with no bar." in plot.notes
    with pytest.raises(InputError, match="below 0"):
        draw(subjects=SUBJECTS.assign(days=-1))


# ---- the public study


def test_side_effects_of_the_pilot_study():
    sl, ae = pilot("adsl"), pilot("adae")
    study = ts.subject_data(sl, id="USUBJID", by="TRT01A")
    plot = study.plot.swimmer(
        "TRTDUR" if "TRTDUR" in sl else "TRTDURD", time_unit="days",
        show_in="months",
        marks={
            "Severe": {"data": ae, "day": "ASTDY", "where": {"AESEV": "SEVERE"}},
            "First": {"data": ae, "day": "ASTDY", "keep": "first"},
        },
    )  # fmt: skip
    rows = plot.numbers
    length = "TRTDUR" if "TRTDUR" in sl else "TRTDURD"
    with_bar = set(sl.loc[sl[length].notna(), "USUBJID"])
    here = ae[ae["USUBJID"].isin(with_bar) & ae["ASTDY"].notna()]
    severe = here[here["AESEV"] == "SEVERE"].drop_duplicates(["USUBJID", "ASTDY"])
    assert (rows["part"] == "bar").sum() == len(with_bar)
    assert (rows["mark"] == "Severe").sum() == len(severe)
    first = rows[rows["mark"] == "First"].set_index("subject")["start"] * 30.4375
    want = here.groupby("USUBJID")["ASTDY"].min()
    assert set(first.index) == set(want.index)
    assert np.allclose(first.sort_index(), want.sort_index())


def test_a_bar_behind_another_bar_is_counted() -> None:
    doses = pd.DataFrame(
        {
            "id": [1, 1, 2, 2],
            "drug": ["A", "B", "A", "B"],
            "first": [1, 1, 1, 11],
            "last": [10, 10, 10, 20],
        }
    )
    people = ts.subject_data(pd.DataFrame({"id": [1, 2]}), id="id")
    bars = {"data": doses, "start": "first", "end": "last", "color": "drug"}
    figure = people.plot.swimmer(bars=bars)
    assert "Not visible: 1 bar behind another bar (bars=)." in str(figure.notes)


@pytest.mark.parametrize("word", ["total", "pool"])
def test_a_subject_has_one_lane_so_there_are_no_added_groups(word: str) -> None:
    with pytest.raises(InputError, match=f"{word}= has no meaning in this figure"):
        ts.plot.swimmer(SUBJECTS, "days", id="id", **{word: True})


def test_a_mark_has_the_same_size_in_a_lane_of_its_own() -> None:
    """With many lanes, it was large there, and small beside another mark."""
    many = pd.DataFrame({"id": range(120), "days": 50, "end": 60, "seen": 20.0})
    many.loc[60:, "seen"] = np.nan
    marks = {"Seen": {"day": "seen"}, "End": {"day": "end"}}
    plot = ts.subject_data(many, id="id").plot.swimmer(
        "days", marks=marks, per_page=120, size=(6, 4), left_columns=False,
        time_unit="days",
    )  # fmt: skip
    (page,) = plot.pages
    page.savefig(BytesIO(), format="png")  # the marks get their size now
    size = {
        round(line.get_markersize(), 2)
        for line in page.axes[0].lines
        if [*line.get_xdata()] == [60]
    }
    assert len(size) == 1
    assert max(size) < 4
