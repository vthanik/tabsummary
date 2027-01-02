"""One subject over time: the bars and symbols against the days in the data."""

from __future__ import annotations

import datetime as dt
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from matplotlib.colors import to_hex
from pilot import pilot

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot import _dates, timeline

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
DAYS = ["2024-01-05", "2024-02-10", "2024-03-01", "2024-05-20", "2024-08-30",
        "2025-01-15"]  # fmt: skip
ENDS = ["2024-02-05", "2024-03-10", "2024-03-01", "2024-07-02", "2024-09-30",
        "2025-02-15"]  # fmt: skip
DATED = pd.DataFrame(
    {
        "id": range(6),
        "date": pd.to_datetime(DAYS),
        "end": pd.to_datetime(ENDS),
        "text": DAYS,
        "day": range(1, 7),
    }
)
CALENDAR = {"start": "date", "end": "end"}


def draw(subject: Any = "A1", data: Any = PEOPLE, **more: Any) -> Any:
    return timeline(data, subject, **{"id": "id", "by": "arm", "bars": BARS, **more})


def dated(subject: Any = 3, data: Any = DATED, **more: Any) -> Any:
    return timeline(data, subject, **{"id": "id", "bars": CALENDAR, **more})


def drawn(page: Any, part: str) -> list[Any]:
    (plot,) = page._layout_of().plots
    return [m for m in plot.marks if m.part == part]


def bars(page: Any) -> list[tuple[str, str, float, float]]:
    """Each bar as a reader finds it: name in its row, color, start and end."""
    (plot,) = page._layout_of().plots
    names, out = plot.panel.y.names, []
    for m in drawn(page, "bars"):
        for y, y2, a, b in zip(m.y, m.y2, m.x, m.x2, strict=True):
            row = round((y + y2) / 2)
            # A second row of the same name has no name.
            name = next((names[i] for i in range(row, -1, -1) if names[i]), "")
            out.append((name, m.group, round(float(a), 6), round(float(b), 6)))
    return sorted(out)


def arrows(page: Any) -> list[tuple[str, str]]:
    """The names of the rows with an arrow, and the side of it."""
    (plot,) = page._layout_of().plots
    names = plot.panel.y.names
    return sorted(
        (names[round(y)], "end" if b > a else "start")
        for m in drawn(page, "arrows")
        for y, a, b in zip(m.y, m.x, m.x2, strict=True)
    )


# ---- the bars


@pytest.mark.parametrize("engine", [lambda x: x, pl.from_pandas], ids=["pandas", "pl"])
def test_bars_are_the_days_of_the_data(engine: Any) -> None:
    said = {k: {**v, "data": engine(v["data"])} for k, v in BARS.items()}
    plot = draw(data=engine(PEOPLE), bars=said)
    found = [(n, g, a, b) for n, g, a, b in bars(plot)]
    closed = [f for f in found if f[0] not in ("Cough", "Aspirin", "Fever")]
    # Day 3 to day 5 are three days: from 2 to 5.
    assert closed == sorted(
        [
            ("Rash", "Mild", 2, 5), ("Rash", "Severe", 8, 9),
            ("Headache", "Mild", 3, 20), ("Headache", "Severe", 9, 12),
            ("Cream", "Medicines", 3, 30),
        ]
    )  # fmt: skip
    begins = {n: (a, b) for n, _, a, b in found}
    assert begins["Cough"][0] == 24 and begins["Fever"][1] == 8
    assert type(plot.numbers) is type(engine(PEOPLE))


def test_the_numbers_are_the_rows_of_the_data() -> None:
    data = pilot("ADAE")
    data = data[data["TRTEMFL"] == "Y"]
    who = data["USUBJID"].value_counts().index[0]
    said = {"start": "ASTDY", "end": "AENDY", "text": "AEDECOD", "color": "AESEV"}
    plot = timeline(data, who, id="USUBJID", bars=said)
    own = data[(data["USUBJID"] == who) & data[["ASTDY", "AENDY"]].notna().any(axis=1)]
    want = own.drop_duplicates(["AEDECOD", "AESEV", "ASTDY", "AENDY"])
    numbers = plot.numbers
    assert len(numbers) == len(want) > 5
    a = sorted(zip(numbers["text"], numbers["start"].fillna(-1), strict=True))
    b = sorted(zip(want["AEDECOD"], want["ASTDY"].fillna(0) - 1, strict=True))
    assert a == b
    found = plot.results.set_index("statistic")["value"]
    assert found["without an end"] == want["AENDY"].isna().sum()
    assert faults(plot._layout_of()) == []


def test_an_open_end_is_an_arrow_and_a_note_says_why() -> None:
    plot = draw()
    assert arrows(plot) == [
        ("Aspirin", "end"), ("Aspirin", "start"), ("Cough", "end"), ("Fever", "start"),
    ]  # fmt: skip
    assert {
        "Side effects: 1 record with missing start and end not shown.",
        "Side effects: 1 ended before day 1, not shown.",
        "Side effects: 1 bar without a recorded start.",
        "Arrow at the end of a bar = no end recorded.",
    } <= {*plot.notes}
    alone = draw("B2", bars={"Side effects": BARS["Side effects"]})
    assert arrows(alone) == [] and "Arrow" not in " ".join(alone.notes)


def test_notes_of_bars_without_a_name() -> None:
    notes = draw(bars=BARS["Side effects"]).notes
    assert "1 record with missing start and end not shown." in notes
    assert "1 ended before day 1, not shown." in notes


def test_an_open_bar_from_the_last_day_can_be_seen() -> None:
    data = pd.DataFrame(
        {"id": 1, "from": [1, 30], "to": [30, None], "what": ["A", "B"]}
    )
    plot = timeline(data, 1, id="id", bars={**SPAN, "text": "what"})
    (_, _, a, b) = bars(plot)[1]
    assert a == 29 and b > a
    assert arrows(plot) == [("B", "end")]


def test_bars_of_the_same_name_never_cover_each_other() -> None:
    rows: dict[float, list[tuple[float, float]]] = {}
    for m in drawn(draw(), "bars"):
        for y, a, b in zip(m.y, m.x, m.x2, strict=True):
            rows.setdefault(y, []).append((a, b))
    for own in rows.values():
        assert all(a[1] <= b[0] for a, b in pairwise(sorted(own)))
    assert len(rows) == 7  # two for the headache, one for both rashes


# ---- the time axis


def test_the_time_before_day_1_on_request() -> None:
    plot = draw(start=-30)
    assert ("Old cough", "Mild", -20, -3) in bars(plot)
    assert not any("ended before" in n for n in plot.notes)
    assert ("Aspirin", "start") in arrows(plot)


def test_other_units() -> None:
    plot = draw(display_unit="weeks")
    assert texts(plot._layout_of(), "axis_labels") == ["Weeks since the start"]
    (rash, _) = [b for b in bars(plot) if b[0] == "Rash"]
    assert rash[2:] == pytest.approx((2 / 7, 5 / 7), abs=1e-5)
    # Weeks are not counted from 1, so nothing is moved.
    assert ("Rash", "Mild", 3, 5) in bars(draw(time_unit="weeks"))


def test_a_calendar_starts_at_the_first_date() -> None:
    plot = dated([0, 5])
    lows = [p._layout_of().plots[0].panel.x.low for p in plot._pages()]
    assert [_dates.text_of(v) for v in lows] == [DAYS[0], DAYS[5]]
    assert texts(plot._layout_of(), "axis_labels") == ["Date"]
    ticks = texts(plot._layout_of(), "tick_labels")
    assert sum("2024" in t for t in ticks) == 1, "the year is written once"
    old = DATED.assign(date=DATED["date"] - dt.timedelta(days=30000))
    low = dated(0, old)._layout_of().plots[0].panel.x.low
    assert low == _dates.number_of(old["date"][0])


@pytest.mark.parametrize("engine", [lambda x: x, pl.from_pandas], ids=["pandas", "pl"])
def test_a_bar_includes_its_last_date(engine: Any) -> None:
    plot = dated(data=engine(DATED))
    ((_, _, a, b),) = bars(plot)
    assert b - a == (DATED["end"][3] - DATED["date"][3]).days + 1
    start, end = (next(iter(plot.numbers[c])) for c in ("start", "end"))
    assert (pd.Timestamp(start), pd.Timestamp(end)) == (
        DATED["date"][3], DATED["end"][3],
    )  # fmt: skip
    open_ = dated(data=engine(DATED), bars={"start": "date"}).numbers
    assert open_["end"].dtype == open_["start"].dtype


@pytest.mark.parametrize(
    "at", ["2024-06-01", dt.date(2024, 6, 1), pd.Timestamp("2024-06-01")]
)
def test_dates_in_a_line_and_in_the_start(at: Any) -> None:
    lined = dated().add_refline(x=at, label="Amendment")
    assert "Amendment" in texts(lined._layout_of())
    late = dated(start=at)
    assert arrows(late) == [("", "start")]
    note = "Arrow at the start of a bar = it began before the axis range."
    assert note in late.notes
    low = late._layout_of().plots[0].panel.x.low
    assert low == _dates.number_of(dt.date(2024, 6, 1))


# ---- the events of one day


def test_marks_are_at_their_day_in_a_row_of_their_own() -> None:
    plot = draw(marks={"Death": {"day": "died"}, "Fall": "died"})
    plot = plot.marks(group="Death", marker="square")
    page = plot._layout_of()
    dead, fall = drawn(plot, "marks")
    assert list(dead.x) == [31]
    look = plot._looks().look("marks", "Death", own=dead.own)
    assert look["marker"] == "s"
    assert dead.y[0] != fall.y[0]
    assert {"Events", "Death", "Fall"} <= {*texts(page, "text_columns")} | {
        *texts(page, "panel_labels")
    }
    assert "Death" not in texts(page, "legend")
    row = plot.numbers.query("part == 'mark' and group == 'Death'")
    assert list(row["start"]) == [31]
    assert faults(page) == []


def test_marks_on_a_calendar_are_dates() -> None:
    died = DATED["end"].where(DATED["day"] == 5)
    data = DATED.assign(died=died, nobody=pd.Series([None] * 6, dtype=object))
    plot = dated(4, data, marks={"Death": "died", "Other": "nobody"})
    rows = plot.numbers.query("part == 'mark'")
    assert list(rows["group"]) == ["Death"]
    assert list(rows["start"]) == list(rows["end"]) == [died[4]]


def test_marks_can_have_texts_and_levels() -> None:
    events = pd.DataFrame(
        {
            "id": ["A1", "A1", "A1", "A1"],
            "day": [10, 25, 25, 28],
            "term": ["Rash", "Itch", "Fever", "Fall"],
            "sev": ["mild", "bad", "worse", "mild"],
        }
    )
    said = {"data": events, "day": "day"}
    text = draw(marks={"Event": {**said, "text": "term"}})
    assert {"Rash", "Fever, Itch"} <= {*texts(text._layout_of(), "data_labels")}
    levels = {"sev": {"Not strong": "mild", "Strong": ["bad", "worse"]}}
    split = draw(marks={"Event": {**said, "split": "sev"}}, levels=levels)
    found = texts(split._layout_of())
    assert {"Event: Not strong", "Event: Strong"} <= {*found}
    assert not any("mild" in t or "bad" in t for t in found)
    with pytest.raises(InputError, match="'trm'"):
        draw(marks={"Event": {**said, "text": "trm"}})


# ---- several subjects, colors and the legend


def test_a_picture_for_each_subject(tmp_path: Path) -> None:
    plot = draw(["B2", "A1"])
    first, second = plot._pages()
    assert [p._spec.heading for p in (first, second)] == [
        "Subject B2, Placebo", "Subject A1, Drug",
    ]  # fmt: skip
    assert bars(first) == [("Fall", "Severe", 39, 41)]
    assert "None" in texts(first._layout_of(), "text_columns")  # no medicine
    assert {*plot.numbers["subject"]} == {"A1", "B2"}
    plot.save(tmp_path / "events-{id}.png")
    assert {p.name for p in tmp_path.iterdir()} == {"events-A1.png", "events-B2.png"}
    for page in (first, second):
        assert faults(page._layout_of()) == []


def test_a_color_belongs_to_a_level_on_every_picture() -> None:
    plot = draw(["B2", "A1"]).group("Severe", color="#123456")
    for page in plot._pages():
        (severe,) = [m for m in drawn(page, "bars") if m.group == "Severe"]
        look = page._looks().look("bars", "Severe", own=severe.own)
        assert to_hex(look["color"]) == "#123456"
    shown = texts(plot._pages()[1]._layout_of(), "legend")
    assert {"Mild", "Severe", "Not recorded"} <= {*shown}


def test_the_legend_has_only_the_levels_that_are_drawn() -> None:
    early = EFFECTS.assign(grade=EFFECTS["grade"].where(EFFECTS["from"] > 0, "Fatal"))
    said = {**BARS["Side effects"], "data": early[early["what"] != "Fever"]}

    def legend(**more: Any) -> list[str]:
        return texts(draw(bars=said, **more)._layout_of(), "legend")

    # The cough that ended before day 1 is not drawn, so its color is not in the legend.
    assert "Fatal" not in legend()
    assert "Fatal" in legend(start=-30)
    assert "Fatal" in legend(levels={"grade": ["Mild", "Severe", "Fatal", "None"]})
    assert "Severity" in legend(labels={"grade": "Severity"})


def test_levels_and_subject_data() -> None:
    subjects = ts.subject_data(PEOPLE, id="id", by="arm")
    assert bars(subjects.plot.timeline("A1", bars=BARS)) == bars(draw())
    said = {"grade": {"Bad": "Severe", "Fine": "Mild"}}
    plot = subjects.plot.timeline("A1", bars=BARS, levels=said)
    found = texts(plot._layout_of(), "legend")
    assert found.index("Bad") < found.index("Fine")
    alone = timeline(EFFECTS, "B2", id="id", bars={**SPAN, "text": "what"})
    assert [b[0] for b in bars(alone)] == ["Fall"]
    one = EFFECTS[EFFECTS["id"] == "B2"]
    assert bars(timeline(one, id="id", bars={**SPAN, "text": "what"})) == bars(alone)


# ---- the words that stop, with help


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"subject": "A11"}, "Did you mean 'A1'"),
        ({"subject": None}, "say which subject"),
        ({"subject": []}, "the list is empty"),
        ({"id": None, "bars": SPAN, "data": EFFECTS, "by": None}, "the subject, id="),
        ({"bars": None}, "say what to draw"),
        ({"bars": {"A": {"data": EFFECTS, "begin": "from"}}}, "'begin' is not known"),
        ({"bars": {"A": {"data": EFFECTS, "text": "what"}}}, 'with the "start"'),
        ({"bars": {"A": {"data": EFFECTS, "start": "to", "end": "from"}}},
         "ends before"),
        ({"bars": {"A": {"data": EFFECTS, "start": "form"}}}, "Did you mean 'from'"),
        ({"start": "2024-01-01"}, "write a number such as -28"),
        ({"start": True}, "write a number"),
    ],
)  # fmt: skip
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"bars": {"start": "text"}}, r"pd\.to_datetime\(.*str\.to_date\(\)"),
        ({"marks": {"X": {"day": "day"}}}, "Use dates every"),
        ({"display_unit": "months"}, "display_unit=: the data hold"),
        ({"start": 5}, "the axis shows dates"),
    ],
)
def test_dates_and_numbers_do_not_mix(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        dated(**more)


def test_an_unknown_level_in_a_method_stops_with_help() -> None:
    with pytest.raises(InputError, match="Mild"):
        draw().group("Mildd", color="red")


# ---- it can be read


def _long(rows: int) -> pd.DataFrame:
    rng = np.random.default_rng(2)
    start = rng.integers(-40, 200, rows)
    data = pd.DataFrame(
        {
            "id": 1, "from": start, "to": start + rng.integers(0, 90, rows),
            "what": [f"{i} administration site conditions and disorders of it"
                     for i in range(rows)],
            "kind": rng.choice(list("abcdefg"), rows),
        }
    )  # fmt: skip
    data.loc[:1, ["from", "to"]] = -9
    return data


def test_many_rows_and_long_names_can_be_read() -> None:
    data = _long(45)
    said = {**SPAN, "text": "what", "color": "kind"}
    plot = timeline(data, 1, id="id", bars=said)
    assert faults(plot._layout_of()) == []
    gone = int((data["to"] <= 0).sum())
    assert gone == 2 and len(bars(plot)) == 45 - gone
    assert f"{gone} ended before day 1, not shown." in plot.notes
    nothing = timeline(data, 1, id="id", bars={**said, "where": {"from": ">=500"}})
    assert "None" in texts(nothing._layout_of(), "text_columns")


@pytest.mark.parametrize("letters", [5, 8, 12])
@pytest.mark.parametrize("width", ["3.5in", "183mm"])
def test_small_figures_and_large_letters_can_be_read(width: str, letters: int) -> None:
    said = {"Long names": {"data": _long(8), **SPAN, "text": "what", "color": "kind"}}
    plot = timeline(_long(8), 1, id="id", bars=said, marks={"Death": "to"})
    assert faults(plot.font(fontsize=letters).layout(width=width)._layout_of()) == []
