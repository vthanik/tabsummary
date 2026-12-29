"""One subject over time: the drawn bars against the days in the data."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.patches import Rectangle
from reading import check_readable, texts, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot.timeline import timeline

EFFECTS = pd.DataFrame(
    [
        ("A1", "Rash", 3, 5, "Mild"),
        ("A1", "Rash", 9, 9, "Severe"),
        ("A1", "Headache", 4, 20, "Mild"),
        ("A1", "Headache", 10, 12, "Severe"),
        ("A1", "Cough", 25, None, "Mild"),
        ("A1", "Old cough", -20, -4, "Mild"),
        ("A1", "Unknown", None, None, "Mild"),
        ("A1", "Fever", None, 8, None),
        ("B2", "Fall", 40, 41, "Severe"),
    ],
    columns=["id", "what", "from", "to", "grade"],
)
MEDICINES = pd.DataFrame(
    [("A1", "Aspirin", -300, None), ("A1", "Aspirin", -300, None),
     ("A1", "Cream", 4, 30), ("C3", "Tea", 1, 2)],
    columns=["id", "drug", "from", "to"],
)  # fmt: skip
PEOPLE = pd.DataFrame(
    {
        "id": ["A1", "B2", "C3"],
        "arm": ["Drug", "Placebo", "Drug"],
        "died": [31, None, 3],
    }
)
SPAN = {"start": "from", "end": "to"}
BARS: dict[str, Any] = {
    "Side effects": {"data": EFFECTS, **SPAN, "text": "what", "color": "grade"},
    "Medicines": {"data": MEDICINES, **SPAN, "text": "drug"},
}


def draw(subject: Any = "A1", data: Any = PEOPLE, **more: Any) -> Any:
    return timeline(data, subject, **{"id": "id", "by": "arm", "bars": BARS, **more})


def seen(ax: Any) -> list[tuple[str, float, float]]:
    """Each bar as a reader finds it: the name left of it, where it starts and ends."""
    names = {round(t.xy[1]): t.get_text() for t in ax.texts if t.get_text().strip()}
    out = []
    for p in ax.patches:
        if not isinstance(p, Rectangle):
            continue
        y = round(p.get_y() + p.get_height() / 2)
        while y not in names:  # a second lane of the same thing has no name
            y += 1
        x = round(p.get_x(), 6)
        out.append((names[y], x, round(x + p.get_width(), 6)))
    return out


def tips(ax: Any, sign: str) -> set[int]:
    return {round(x.get_ydata()[0]) for x in ax.lines if x.get_marker() == sign}


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_bars_stand_where_the_data_say(engine: str) -> None:
    turn = pl.from_pandas if engine == "polars" else (lambda x: x)
    bars = {k: {**v, "data": turn(v["data"])} for k, v in BARS.items()}
    ax = draw(data=turn(PEOPLE), bars=bars).axes
    end = ax.get_xlim()[1]
    assert end > 30
    # Day 3 to day 5 are three days: from 2 to 5.
    assert sorted(seen(ax)) == sorted(
        [
            ("Rash", 2, 5), ("Rash", 8, 9), ("Headache", 3, 20), ("Headache", 9, 12),
            ("Cough", 24, round(end, 6)), ("Fever", 0, 8),
            ("Aspirin", 0, round(end, 6)), ("Cream", 3, 30),
        ]
    )  # fmt: skip


def test_open_ends_are_arrows_and_the_notes_say_why() -> None:
    plot = draw()
    ax = plot.axes
    where = {t.get_text(): round(t.xy[1]) for t in ax.texts}
    assert tips(ax, ">") == {where["Cough"], where["Aspirin"]}
    assert tips(ax, "<") == {where["Fever"], where["Aspirin"]}
    notes = " ".join(plot.notes)
    assert "Side effects: 1 row without a start and an end cannot be drawn." in notes
    assert "Side effects: 1 ended before day 1 and is not shown." in notes
    assert "Arrow to the left: started before day 1." in notes
    assert "Arrow to the left without a start in the data: not known." in notes
    assert "Arrow to the right: no end is recorded." in notes
    alone = draw("B2", bars={"Side effects": BARS["Side effects"]})
    assert "Arrow" not in " ".join(alone.notes)


def test_notes_of_bars_without_a_name() -> None:
    notes = draw(bars=BARS["Side effects"]).notes
    assert "1 row without a start and an end cannot be drawn." in notes
    assert "1 ended before day 1 and is not shown." in notes


def test_bars_of_the_same_thing_never_cover_each_other() -> None:
    ax = draw().axes
    lanes: dict[float, list[tuple[float, float]]] = {}
    for p in ax.patches:
        lanes.setdefault(p.get_y(), []).append((p.get_x(), p.get_x() + p.get_width()))
    for own in lanes.values():
        own.sort()
        assert all(a[1] <= b[0] for a, b in pairwise(own))
    assert len(lanes) == 7  # two for the headache, one for both rashes


def test_the_time_before_day_1_on_request() -> None:
    plot = draw(x_axis={"min": -30})
    assert ("Old cough", -20, -3) in seen(plot.axes)
    assert "started before \N{MINUS SIGN}30" in " ".join(plot.notes)
    assert not any("ended before" in n for n in plot.notes)


def test_other_units() -> None:
    plot = draw(show_in="weeks")
    assert plot.axes.get_xlabel() == "Weeks since the start"
    rash = next(b for b in seen(plot.axes) if b[0] == "Rash")
    assert rash[1:] == pytest.approx((2 / 7, 5 / 7), abs=1e-5)
    # Weeks are not counted from 1, so nothing is moved.
    weeks = draw(time_unit="weeks")
    assert ("Rash", 3, 5) in seen(weeks.axes)


def test_marks_stand_on_their_day() -> None:
    marks = {"Death": {"day": "died", "symbol": "square"}}
    plot = draw(marks=marks)
    (dead,) = [x for x in plot.axes.lines if x.get_marker() == "s"]
    assert dead.get_xdata()[0] == 31
    assert "Death" in words(plot.figure) and "Events" in words(plot.figure)
    check_readable(plot)


def test_one_page_for_each_subject() -> None:
    plot = draw(["B2", "A1"])
    assert [p.axes[0].get_title("left") for p in plot.pages] == [
        "Subject B2, Placebo", "Subject A1, Drug",
    ]  # fmt: skip
    assert ("Fall", 39, 41) in seen(plot.pages[0].axes[0])
    assert "None" in [t.get_text() for t in texts(plot.pages[0])]  # no medicine
    check_readable(plot)


def test_colors_tell_the_levels_apart() -> None:
    plot = draw(colors={"Severe": "#123456"})
    by_name: dict[str, list[Any]] = {}
    for p, (name, *_rest) in zip(plot.axes.patches, seen(plot.axes), strict=True):
        by_name.setdefault(name, []).append(p.get_facecolor())
    assert len(set(by_name["Rash"])) == 2
    assert by_name["Rash"][1][:3] == pytest.approx((0x12 / 255, 0x34 / 255, 0x56 / 255))
    assert {"Mild", "Severe", "Not recorded"} <= set(words(plot.figure))


def test_the_legend_has_only_the_levels_that_are_drawn() -> None:
    bars = {
        "S": {"data": EFFECTS, **SPAN, "text": "what", "color": "grade"},
        "R": {
            "data": MEDICINES.assign(best="PR"), **SPAN, "text": "drug",
            "color": "best",
        },
    }  # fmt: skip
    early = EFFECTS.assign(grade=EFFECTS["grade"].where(EFFECTS["from"] > 0, "Fatal"))
    seen_ = set(words(draw(bars=bars).figure))
    assert "PR" in seen_ and not seen_ & {"CR", "SD", "PD", "NE"}
    bars = {"S": {**bars["S"], "data": early[early["what"] != "Fever"]}}
    # The cough of before day 1 is not drawn, so its color is not in the legend.
    assert "Fatal" not in words(draw(bars=bars).figure)
    assert "Fatal" in words(draw(bars=bars, x_axis={"min": -30}).figure)
    more = {"grade": ["Mild", "Severe", "Fatal", "None"]}
    assert "Fatal" in words(draw(bars=bars, levels=more).figure)


def test_levels_of_a_table_in_the_bars() -> None:
    said = {"grade": {"Bad": "Severe", "Fine": "Mild"}}
    subjects = ts.subject_data(PEOPLE, id="id", by="arm")
    plot = subjects.plot.timeline("A1", bars=BARS, levels=said)
    found = words(plot.figure)
    assert found.index("Bad") < found.index("Fine")


def test_from_subject_data_and_one_table() -> None:
    subjects = ts.subject_data(PEOPLE, id="id", by="arm")
    one = subjects.plot.timeline("A1", bars=BARS)
    assert seen(one.axes) == seen(draw().axes)
    own = {**SPAN, "text": "what"}
    alone = timeline(EFFECTS, "B2", id="id", bars=own)
    assert seen(alone.axes) == [("Fall", 39, 41)]


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"subject": "A11"}, "Did you mean 'A1'"),
        ({"subject": None}, "say which subject"),
        ({"subject": []}, "the list is empty"),
        (
            {"id": None, "bars": {**SPAN}, "data": EFFECTS, "by": None},
            "the subject, id=",
        ),
        ({"bars": None}, "say what to draw"),
        ({"bars": {"A": {"data": EFFECTS, "begin": "from"}}}, "'begin' is not known"),
        ({"bars": {"A": {"data": EFFECTS, "text": "what"}}}, 'with the "start"'),
        (
            {"bars": {"A": {"data": EFFECTS, "start": "to", "end": "from"}}},
            "ends before",
        ),
        ({"bars": {"A": {"data": EFFECTS, "start": "form"}}}, "Did you mean 'from'"),
        ({"colors": {"Mildd": "red"}}, "Did you mean 'Mild'"),
        ({"y_axis": {}}, "has no meaning"),
    ],
)
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_many_lanes_and_long_names_can_be_read() -> None:
    rng = np.random.default_rng(2)
    start = rng.integers(-40, 200, 45)
    data = pd.DataFrame(
        {
            "id": 1, "from": start, "to": start + rng.integers(0, 90, 45),
            "what": [f"{i} administration site conditions and disorders of it"
                     for i in range(45)],
            "kind": rng.choice(list("abcdefg"), 45),
        }
    )  # fmt: skip
    data.loc[:1, ["from", "to"]] = -9
    bars = {"start": "from", "end": "to", "text": "what", "color": "kind"}
    plot = timeline(data, 1, id="id", bars=bars)
    check_readable(plot)
    gone = int((data["to"] <= 0).sum())
    assert gone == 2
    assert len(plot.axes.patches) == 45 - gone
    assert f"{gone} ended before day 1" in " ".join(plot.notes)
    nothing = timeline(data, 1, id="id", bars={**bars, "where": {"from": ">=500"}})
    assert "None" in words(nothing.figure)
