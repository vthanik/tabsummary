"""Swimmer plot: lanes, symbols and arrows against a direct count in the data."""

from __future__ import annotations

import re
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
from tabsummary.plot import swimmer
from tabsummary.plot._colors import CHOICE, MARKS, brightness
from tabsummary.plot._layout import Page
from tabsummary.plot._spec import Mark

REASONS = ["Progression", "Ongoing", "Own wish"]
DAYS = pd.DataFrame(
    {
        "id": [f"P{i:02d}" for i in range(1, 31)],
        "arm": ["Drug A", "Drug B"] * 15,
        "days": np.random.default_rng(4).integers(40, 600, 30),
        "why": [*np.random.default_rng(5).choice(REASONS, 30)],
    }
)  # fmt: skip
DAYS["died"] = (DAYS["days"] + 12.0).where(DAYS["why"] == "Progression")
CUT = DAYS["days"] // 3
DOSES = pd.concat(
    [
        pd.DataFrame({"id": DAYS["id"], "start": 1, "end": CUT, "mg": 81}),
        pd.DataFrame({"id": DAYS["id"], "start": CUT + 1,
                      "end": DAYS["days"], "mg": 54}),
    ],
    ignore_index=True,
)  # fmt: skip
EVENTS = pd.DataFrame(
    {
        "id": ["P01", "P01", "P02", "P03", "P03", "P04"],
        "day": [20, 5, 30, 12, np.nan, np.nan],
        "bad": ["N", "Y", "Y", "N", "Y", "N"],
        "term": ["Rash", "Cough", "Pain", "Fever", "Itch", "Fall"],
    }
)
TREATED = pd.DataFrame(
    {
        "id": ["A", "B", "C"],
        "first": pd.to_datetime(["2023-10-02", "2023-11-20", "2024-01-15"]),
        "last": pd.to_datetime(["2024-03-17", "2024-03-10", "2024-04-21"]),
        "seen": pd.to_datetime(["2023-12-01", None, "2024-03-11"]),
        "day": [1, 2, 3],
        "text": ["2024-01-01", "2024-02-01", "2024-03-01"],
    }
)
SPAN = {"start": "start", "end": "end"}
DATED = {"start": "first", "end": "last"}


def draw(bars: Any = "days", data: Any = DAYS, **more: Any) -> Any:
    return swimmer(data, bars, **{"id": "id", "by": "arm", "time_unit": "days", **more})


def dated(bars: Any = DATED, **more: Any) -> Any:
    return swimmer(TREATED, bars, **{"id": "id", **more})


def marks(page: Page, part: str) -> list[Mark]:
    return [m for p in page.plots for m in p.marks if m.part == part]


def lanes(plot: Any, part: str = "bars") -> list[tuple[str, float, float]]:
    """Subject, start and end of every bar, from the top to the bottom."""
    out = []
    for picture in plot._pages():
        for panel in picture._layout_of().plots:
            own = [
                (round((y + y2) / 2), float(x), float(x2))
                for m in panel.marks
                if m.part == part
                for x, x2, y, y2 in zip(m.x, m.x2, m.y, m.y2, strict=True)
            ]
            names = panel.panel.y.names
            out += [(names[row], a, b) for row, a, b in sorted(own)]
    return out


def rows(plot: Any, part: str = "mark") -> pd.DataFrame:
    table = plot.numbers
    return table[table["part"] == part]


# ---- the lanes


@pytest.mark.parametrize("engine", [pd.DataFrame, pl.from_pandas])
def test_lanes_are_the_days_the_longest_first(engine: Any) -> None:
    plot = draw(data=engine(DAYS))
    order = DAYS.sort_values("days", ascending=False, kind="stable")
    assert lanes(plot) == [
        (i, 0.0, float(d)) for i, d in zip(order["id"], order["days"], strict=True)
    ]
    assert list(plot.numbers["subject"]) == list(order["id"])
    assert type(plot.numbers) is type(engine(DAYS))
    for page in plot._pages():
        names = texts(page._layout_of(), "text_columns")[1:]
        assert names == [*page._spec.panels[0].y.names]
        assert faults(page._layout_of()) == []


def test_doses_are_bars_from_the_first_to_the_last_day() -> None:
    plot = draw({"data": DOSES, **SPAN, "color": "mg"}, display_unit="weeks")
    found = sorted(lanes(plot))
    want = sorted((i, (a - 1) / 7, b / 7) for i, a, b, _ in DOSES.to_numpy())
    assert len(found) == len(want) == 60
    for (i, a, b), (j, c, d) in zip(found, want, strict=True):
        assert i == j and (a, b) == pytest.approx((c, d))
    page = plot._layout_of()
    assert {"54", "81"} <= set(texts(page, "legend"))
    assert texts(page, "axis_labels") == ["Time (weeks)"]


def test_a_day_before_the_first_has_no_day_zero() -> None:
    data = pd.DataFrame({"id": [1, 1], "start": [-14, 1], "end": [-1, 28]})
    plot = swimmer(data, SPAN, id="id", time_unit="days")
    assert lanes(plot) == [("1", -14.0, 0.0), ("1", 0.0, 28.0)]


def test_a_dose_drawn_over_another_is_counted() -> None:
    data = pd.DataFrame({"id": [1, 1, 2, 2], "drug": ["A", "B", "A", "B"],
                         "start": [1, 1, 1, 11], "end": [10, 10, 10, 20]})  # fmt: skip
    notes = swimmer(data, {**SPAN, "color": "drug"}, id="id").notes
    assert "Not visible: 1 bar behind another bar (bars=)." in notes


def test_inner_bars_lie_inside() -> None:
    inner = {"data": DOSES.assign(r="PR"), **SPAN, "color": "r"}
    plot = draw(inner_bars=inner)
    assert dict(plot.numbers["part"].value_counts()) == {"bar": 30, "inner bar": 60}
    page = plot._layout_of()
    assert "PR" in texts(page, "legend") and "SD" not in texts(page, "legend")
    every = draw(inner_bars=inner, levels={"r": ["PR", "SD"]})._layout_of()
    assert "SD" in texts(every, "legend")
    (wide, *_), (thin, *_) = marks(page, "bars"), marks(page, "inner_bars")
    assert wide.y[0] < thin.y[0] < thin.y2[0] < wide.y2[0]  # type: ignore[index]


def test_plain_inner_bars_stand_out_and_are_in_the_legend() -> None:
    data = DAYS.assign(half=DAYS["days"] / 2)
    plot = draw(data=data, by=None, inner_bars="half", labels={"half": "On the drug"})
    page = plot._layout_of()
    assert texts(page, "legend") == ["On the drug"]
    inner, lane = marks(page, "inner_bars")[0].own, marks(page, "bars")[0].own
    a, b = (brightness(to_hex(m["color"])) + 0.05 for m in (lane, inner))
    assert a / b > 3
    changed = plot.inner_bars(color="#C2410C").inner_bars(visible=False)
    assert marks(changed._layout_of(), "inner_bars") == []
    assert texts(changed._layout_of(), "legend") == []


def test_missing_and_negative_lengths() -> None:
    lost = DAYS.assign(days=DAYS["days"].where(~DAYS.index.isin([2, 5])))
    assert "2 of 30 subjects are not shown: 2 with no bar." in draw(data=lost).notes
    with pytest.raises(InputError, match="below 0"):
        draw(data=DAYS.assign(days=-1))
    open_ = DOSES.assign(end=DOSES["end"].where(DOSES.index != 3))
    notes = draw({"data": open_, **SPAN}).notes
    assert "Not shown: 1 bar with missing start or end (bars=)." in notes


def test_a_missing_color_is_named() -> None:
    data = DAYS.assign(why=DAYS["why"].where(DAYS.index > 1))
    found = texts(draw(data=data, color="why")._layout_of(), "legend")
    assert "Not recorded (2)" in found


def test_colors_come_from_another_table() -> None:
    scans = pd.DataFrame({"id": DAYS["id"], "best": ["PD", "CR", "PR"] * 10})
    plot = draw(color={"data": scans, "value": "best"})
    page = plot._layout_of()
    assert texts(page, "legend") == ["best", "CR (10)", "PR (10)", "PD (10)"]
    want = dict(zip(scans["id"], scans["best"], strict=True))
    bars = rows(plot, "bar")
    assert dict(zip(bars["subject"], bars["group"], strict=True)) == want
    found = plot.results.query("statistic == 'subjects' and part == 'bar'")
    assert dict(zip(found["group"], found["value"], strict=True)) == {
        "": 30, "CR": 10, "PR": 10, "PD": 10
    }  # fmt: skip


def test_levels_name_the_values_of_every_table() -> None:
    said = {"bad": {"Mild": "N", "Strong": "Y"}}
    own = {"data": EVENTS.dropna(), "end": "day", "color": "bad"}
    color = {"data": EVENTS.drop_duplicates("id"), "value": "bad"}
    event = {"Event": {"data": EVENTS, "day": "day", "split": "bad"}}
    for plot in (
        draw(own, levels=said),
        draw(color=color, levels=said),
        draw(inner_bars=own, levels=said),
        draw(marks=event, levels={**said, "arm": ["Drug A", "Drug B"]}),
    ):
        found = " ".join(texts(plot._layout_of(), "legend"))
        assert "Mild" in found and "Strong" in found
    with pytest.raises(InputError, match="there is no variable 'bed'"):
        draw(marks=event, levels={"bed": ["N"]})


def test_side_effects_of_the_pilot_study() -> None:
    sl, ae = pilot("adsl"), pilot("adae")
    length = "TRTDUR" if "TRTDUR" in sl else "TRTDURD"
    serious = {"data": ae, "day": "ASTDY", "where": {"AESEV": "SEVERE"}}
    first = {"data": ae, "day": "ASTDY", "keep": "first"}
    plot = ts.subject_data(sl, id="USUBJID", by="TRT01A").plot.swimmer(
        length, time_unit="days", display_unit="months", per_page=40,
        marks={"Severe": serious, "First": first},
    )  # fmt: skip
    treated = set(sl.loc[sl[length].notna(), "USUBJID"])
    here = ae[ae["USUBJID"].isin(treated) & ae["ASTDY"].notna()]
    severe = here[here["AESEV"] == "SEVERE"].drop_duplicates(["USUBJID", "ASTDY"])
    drawn = rows(plot)
    assert len(rows(plot, "bar")) == len(treated)
    assert (drawn["group"] == "Severe").sum() == len(severe)
    found = drawn[drawn["group"] == "First"].set_index("subject")["start"] * 30.4375
    want = here.groupby("USUBJID")["ASTDY"].min()
    assert found.sort_index().to_dict() == pytest.approx(want.to_dict())


def test_no_subjects() -> None:
    page = draw(data=DAYS.head(0), by=None)._layout_of()
    assert "No values" in texts(page) and faults(page) == []


# ---- events


def test_marks_from_another_table() -> None:
    said = {"data": EVENTS, "day": "day"}
    plot = draw(
        marks={
            "Side effect": said,
            "First one": {**said, "keep": "first"},
            "Bad one": {**said, "where": {"bad": "Y"}},
        }
    )
    found = {
        name: sorted(zip(own["subject"], own["start"], strict=True))
        for name, own in rows(plot).groupby("group")
    }
    assert found == {
        "Side effect": [("P01", 5), ("P01", 20), ("P02", 30), ("P03", 12)],
        "First one": [("P01", 5), ("P02", 30), ("P03", 12)],
        "Bad one": [("P01", 5), ("P02", 30)],
    }
    # The legend counts subjects. Event rows without a day are counted in a note.
    assert {"Side effect (3)", "First one (3)", "Bad one (2)"} <= set(
        texts(plot._layout_of(), "legend")
    )
    assert "Side effect: 2 rows with a missing day not shown." in plot.notes
    assert "Bad one: 1 row with a missing day not shown." in plot.notes
    counts = plot.results.query("group == 'Side effect'").set_index("statistic")
    assert dict(counts["value"]) == {"subjects": 3, "events": 4}


def test_an_empty_day_of_a_subject_means_it_did_not_happen() -> None:
    plot = draw(marks={"Death": "died"})
    assert f"Death ({DAYS['died'].notna().sum()})" in texts(plot._layout_of(), "legend")
    assert not any("missing day" in n for n in plot.notes)


def test_symbols_stand_at_their_subject_and_day() -> None:
    page = draw(marks={"Death": "died"}, per_page=30)._layout_of()
    names = page.plots[0].panel.y.names
    found = {
        names[round(y)]: float(x)
        for m in marks(page, "marks")
        for x, y in zip(m.x, m.y, strict=True)
    }
    assert found == dict(DAYS.dropna(subset="died")[["id", "died"]].to_numpy())


def test_split_makes_one_mark_for_each_reason() -> None:
    plot = draw(marks={"Stopped": {"split": "why"}})
    want = {f"Stopped: {k} ({n})" for k, n in DAYS["why"].value_counts().items()}
    assert want <= set(texts(plot._layout_of(), "legend"))
    # Without a day, a mark stands at the end of the lane.
    ends = dict(zip(rows(plot)["subject"], rows(plot)["start"], strict=True))
    assert ends == dict(zip(DAYS["id"], DAYS["days"] * 1.0, strict=True))


def test_no_two_marks_look_alike() -> None:
    full = len(CHOICE) * len(MARKS)
    many = {f"Event {i}": "days" for i in range(full + 2)}
    page = draw(data=DAYS.head(2), marks=many)._layout_of()
    looks = {(m.own["marker"], m.own["color"]) for m in marks(page, "marks")}
    assert len(looks) == full + 2
    assert sum(sign.startswith("open") for sign, _ in looks) == 2


def test_the_look_of_a_mark_is_a_method() -> None:
    plot = draw(marks={"Death": "died"})
    plot = plot.marks(group="Death", marker="square", color="black")
    look = plot._looks().look("marks", "Death")
    assert look["marker"] == "s" and to_hex(look["color"]) == "#000000"
    with pytest.raises(InputError, match=r"\.marks\(group='Death', marker="):
        draw(marks={"Death": {"day": "died", "symbol": "square"}})


@pytest.mark.parametrize("count", [2, 3, 8])
def test_symbols_of_one_day_stand_above_each_other(count: int) -> None:
    """Eight symbols in a lane of the usual height were two points small."""
    said = {k: "days" for k in "ABCDEFGH"[:count]}
    plot = draw(data=DAYS.head(6), marks=said)
    page = plot._layout_of()
    (panel,) = page.plots
    places: dict[int, list[float]] = {}
    usual, sizes = plot._looks().look("marks")["markersize"], set()
    for m in marks(page, "marks"):
        scale = (1.0,) * len(m.x) if m.sizes is None else m.sizes
        for x, y, size in zip(m.x, m.y, scale, strict=True):
            assert DAYS["days"].eq(x).any()  # never beside its day
            places.setdefault(round(y), []).append(float(panel.at(x, y)[1]))
            sizes.add(round(float(size) * usual, 3))
    assert len(places) == 6 and len(sizes) == 1  # a size has no meaning
    (size,) = sizes
    assert size > 3.5
    for own in places.values():
        assert len(own) == count and min(np.diff(sorted(own))) >= 0.9 * size


def test_a_text_stands_at_its_symbol() -> None:
    near = EVENTS.assign(day=[20, 21, 30, 12, np.nan, np.nan])
    plot = draw(marks={"Event": {"data": near, "day": "day", "text": "term"}})
    page = plot._layout_of()
    assert set(rows(plot)["text"]) == {"Rash", "Cough", "Pain", "Fever"}
    texts_, dots = marks(page, "data_labels"), marks(page, "marks")
    assert texts_ and faults(page) == []
    for a, b in zip(texts_, dots, strict=True):  # moved together
        assert list(a.y) == list(b.y) and list(a.x) == list(b.x)
    with pytest.raises(InputError, match="'trm'"):
        draw(marks={"E": {"data": EVENTS, "day": "day", "text": "trm"}})


def test_ongoing_is_an_arrow_at_the_end_of_the_lane() -> None:
    plot = draw(ongoing={"why": "Ongoing"})
    on = DAYS[DAYS["why"] == "Ongoing"]
    assert set(rows(plot, "ongoing")["subject"]) == set(on["id"])
    for picture in plot._pages():
        page = picture._layout_of()
        names, scale = page.plots[0].panel.y.names, page.plots[0].x.scale
        for m in marks(page, "arrows"):
            for x, x2, y in zip(m.x, m.x2, m.y, strict=True):  # type: ignore[arg-type]
                assert x == on.set_index("id")["days"][names[round(y)]]
                assert x < x2 <= scale.high
    assert f"Ongoing ({len(on)})" in texts(plot._layout_of(), "legend")
    with pytest.raises(InputError, match="ongoing=: say which subjects"):
        draw(ongoing="why")


# ---- the axis


def test_an_axis_that_cuts_lanes_says_so() -> None:
    """Before, the bars were cut without a word."""
    plot = draw(marks={"Death": "died"}, per_page=30).x_axis(limits=(100, 200))
    page = plot._layout_of()
    assert (
        "Arrow at the end of a bar = it continues beyond the axis range." in plot.notes
    )
    assert "Arrow at the start of a bar = it began before the axis range." in plot.notes
    assert any(n.startswith("Outside the range of the axes: ") for n in plot.notes)
    right = [x2 for m in marks(page, "arrows") for x2 in m.x2 if x2 == 200]  # type: ignore[union-attr]
    assert len(right) == (DAYS["days"] > 200).sum()
    assert not any("axis" in n for n in draw().notes)


def test_a_bar_of_dates_holds_its_last_day() -> None:
    plot = dated(marks={"Seen": "seen"})
    found = {i: b - a for i, a, b in lanes(plot)}
    want = (TREATED["last"] - TREATED["first"]).dt.days + 1
    assert found == dict(zip(TREATED["id"], want, strict=True))
    # The longest lane is on top, not the one that ends last.
    assert [i for i, *_ in lanes(plot)] == ["A", "B", "C"]
    bars = rows(plot, "bar")
    assert [*bars["start"]] == [*TREATED["first"]]
    assert [*bars["end"]] == [*TREATED["last"]]
    assert [*rows(plot)["start"]] == [*TREATED["seen"].dropna()]
    assert texts(plot._layout_of(), "axis_labels") == ["Date"]
    going = rows(dated(ongoing={"id": "A"}), "ongoing")
    assert [*going["end"]] == [TREATED["last"][0]]


def test_dates_on_the_axis_and_for_a_line() -> None:
    plot = dated().add_refline(x="2024-02-01", label="Amendment")
    assert faults(plot._layout_of()) == []
    page = plot.x_axis(limits=("2023-11-01", "2024-04-01"))._layout_of()
    assert len(marks(page, "arrows")) == 2
    with pytest.raises(InputError):
        dated().x_axis(limits=(0, 100)).notes  # noqa: B018


@pytest.mark.parametrize(
    "make, say",
    [
        (lambda: dated(marks={"X": "day"}), "Use dates every"),
        (lambda: dated(inner_bars="day"), "Use dates every"),
        (lambda: dated("day", marks={"X": "seen"}), "Use dates every"),
        (lambda: dated("last"), "needs its start too"),
        (lambda: dated({"end": "last"}), 'needs a "start"'),
        (lambda: dated({"start": "text", "end": "last"}), r"pd\.to_datetime\("),
        (lambda: dated(time_unit="days"), "time_unit=: the data hold"),
        (lambda: draw(None), 'bars="months"'),
        (lambda: draw(7), "write a variable, or"),
        (lambda: draw({**SPAN, "colour": "mg"}), "'colour' is not known"),
        (lambda: draw({"data": DOSES, "start": "start"}), 'variable with the "end"'),
        (lambda: draw({"data": DOSES, **SPAN}, color="why"), 'write "color" in it'),
        (lambda: draw({"data": DOSES, "start": "end", "end": "start"}),
         "ends before it starts"),
        (lambda: draw("dayz"), "Did you mean 'days'"),
        (lambda: draw(per_page=0), "per_page=: write a number"),
        (lambda: draw(marks=["Death"]), "marks=: write a name"),
        (lambda: draw(marks={"X": {"data": EVENTS, "dai": "day"}}), "'dai' is not"),
        (lambda: draw(color="why", marks={"Ongoing": "died"}), "Give the event an"),
        (lambda: draw(total=True), "total"),
    ],
)  # fmt: skip
def test_wrong_words_get_help(make: Any, say: str) -> None:
    with pytest.raises((InputError, TypeError), match=say):
        make()


# ---- texts beside the lanes, panels and pages


def test_columns_beside_the_lanes() -> None:
    plot = draw(columns={"arm": "Drug", "days": "Days"}, labels={"id": "Patient"})
    plot = plot.text_columns("days", loc="right")
    page = plot._layout_of()
    found = texts(page, "text_columns")
    assert {"Patient", "Drug", "Days", "Drug A"} <= set(found)
    (panel,) = page.plots
    at = {"".join(r.text for r in t.line): t.x for t in page.texts}
    assert (
        at["Patient"] < at["Drug"] < panel.left < panel.left + panel.wide < at["Days"]
    )
    row = DAYS.sort_values("days", ascending=False).iloc[0]
    lane = (row["id"], str(row["days"]))
    high = {t.y for t in page.texts if "".join(r.text for r in t.line) in lane}
    assert len(high) == 1  # the same lane
    gone = plot.text_columns(visible=False)._layout_of()
    assert "Patient" not in texts(gone)


def test_panels_have_lanes_of_the_same_height() -> None:
    data = DAYS.iloc[[*range(0, 30, 2), 1, 3]]  # 15 and 2 subjects
    page = draw(data=data, panels="arm")._layout_of()
    a, b = page.plots
    assert a.high == b.high and a.panel.y.high == b.panel.y.high
    assert texts(page, "panel_labels") == ["Drug A", "Drug B"]


def test_pages_of_the_same_length(tmp_path: Path) -> None:
    plot = draw(marks={"Death": "died"})
    pages = plot._pages()
    # 15 and 15, not 20 and 10.
    assert [len(p._spec.panels[0].y.names) for p in pages] == [15, 15]
    first, second = (p._layout_of() for p in pages)
    assert first.plots[0].x.scale == second.plots[0].x.scale
    assert texts(first, "legend") == texts(second, "legend")
    plot.save(tmp_path / "lanes-{page}.png", dpi=60)
    assert {p.name for p in tmp_path.iterdir()} == {"lanes-1.png", "lanes-2.png"}
    assert len(draw(per_page=30)._pages()) == 1
    assert [len(p._spec.panels[0].y.names) for p in draw(per_page=12)._pages()] == [
        12, 12, 6
    ]  # fmt: skip


def test_a_report_gets_every_page() -> None:
    from tabsummary.plot._report import told

    pages = told(draw())["data"]
    assert isinstance(pages, list) and len(pages) == 2
    assert all(told(p)["add_footnote"] == [*draw().notes] for p in pages)


def test_a_text_on_the_lane_of_another_page() -> None:
    plot = draw()
    last = plot._pages()[1]._spec.panels[0].y.names[3]
    said = plot.add_text(x=50, y=last, label="Look here")
    found = ["Look here" in texts(p._layout_of()) for p in said._pages()]
    assert found == [False, True]
    with pytest.raises(InputError, match="P99"):
        plot.add_text(x=50, y="P99", label="Look here")


def test_the_names_of_many_lanes_are_left_out_with_a_note() -> None:
    many = pd.DataFrame({"id": range(160), "days": np.arange(160) + 20.0, "seen": 9.0})
    plot = swimmer(many, "days", id="id", marks={"Seen": "seen"}, per_page=160)
    page = plot._layout_of()
    assert "The names of the subjects are not shown beside 160 lanes." in plot.notes
    assert texts(page, "text_columns") == [] and page.height < 560
    assert len(lanes(plot)) == 160 and faults(page) == []
    assert len({float(s) for m in marks(page, "marks") for s in m.sizes}) == 1  # type: ignore[union-attr]
    with pytest.raises(InputError, match="per_page=50"):
        plot.text_columns(visible=True).notes  # noqa: B018
    fifty = swimmer(many, "days", id="id", per_page=50)._layout_of()
    assert len(texts(fifty, "text_columns")) == 51 and faults(fifty) == []


# ---- the picture


@pytest.mark.parametrize("wide", [3.5, 7.2])
@pytest.mark.parametrize("letters", [5, 8, 12])
def test_all_of_it_can_be_read(wide: float, letters: float) -> None:
    data = DAYS.assign(
        arm=DAYS["arm"].replace("Drug B", "Drug B twice a day with food"),
        why=[None, *DAYS["why"][1:]],
    )
    plot = draw(
        data=data, color="why", columns={"arm": "Treatment group"},
        marks={
            "Death": "died",
            "Side effect": {"data": EVENTS, "day": "day", "text": "term"},
        },
        ongoing={"why": "Ongoing"},
    ).font(fontsize=letters).layout(width=wide)  # fmt: skip
    for one in (plot, plot.legend("right"), plot.x_axis(limits=(50, 300)),
                plot.stripes(), plot.add_refline(x=100, label="Scan")):  # fmt: skip
        try:
            page = one._layout_of()
        except InputError as error:  # it says which width is enough
            enough = re.search(r"\.layout\(width=([\d.]+)\)", str(error))
            assert enough and wide < float(enough[1]) < 6
            page = one.layout(width=float(enough[1]))._layout_of()
        assert faults(page) == []


def test_one_subject_and_one_day() -> None:
    data = pd.DataFrame({"id": ["A"], "days": [0.0]})
    page = swimmer(data, "days", id="id", marks={"End": {}})._layout_of()
    assert faults(page) == [] and texts(page, "text_columns") == ["id", "A"]


def test_from_the_subject_data() -> None:
    study = ts.subject_data(DAYS, id="id", by="arm")
    assert lanes(study.plot.swimmer("days")) == lanes(draw())
    # "where" keeps the subjects of the study out of the note about missing bars.
    small = study.plot.swimmer("days", where={"arm": "Drug A"})
    assert len(lanes(small)) == 15 and small.notes == ()


# ---- short bars


SHORT = pd.DataFrame(
    {
        "id": ["P01", "P02", "P02", "P03", "P03", "P04"],
        "start": [20, 10, 11, 5, 5, 1100],
        "end": [20, 10, 40, 5, 30, 1100],
        "level": ["Mild", "Mild", "Severe", "Mild", "Severe", "Mild"],
    }
)
LONG = pd.DataFrame(
    {"id": ["P01", "P02", "P03", "P04"], "days": [900, 1000, 800, 1100]}
)


def in_color(plot: Any, color: str, lanes: int) -> list[bool]:
    """Is there this color in each lane of the picture, from top to bottom?"""
    from io import BytesIO

    from PIL import Image

    picture = Image.open(BytesIO(plot._bytes("png"))).convert("RGB")
    seen = np.abs(np.asarray(picture).astype(int) - to_rgb_255(color)).max(axis=2) < 12
    box: list[Any] = []
    plot.customize(lambda figure, ax: box.append(ax.get_position()))._bytes("png")
    top, bottom = ((1 - v) * seen.shape[0] for v in (box[0].y1, box[0].y0))
    edges = np.linspace(top, bottom, lanes + 1).round().astype(int)
    return [bool(seen[a:b].sum() > 3) for a, b in pairwise(edges)]


def to_rgb_255(color: str) -> Any:
    from matplotlib.colors import to_rgb

    return np.round(255 * np.array(to_rgb(color))).astype(int)


def short(**more: Any) -> Any:
    inner = {"data": SHORT, **SPAN, "color": "level"}
    words = {"data": LONG, "by": None, "sort": "alphabetical", "inner_bars": inner,
             "levels": {"level": ["Mild", "Severe"]}}  # fmt: skip
    return (
        draw(**{**words, **more})
        .group("Mild", color="#00A000").group("Severe", color="#D00000")
        .legend(visible=False)
    )  # fmt: skip


@pytest.mark.parametrize("width", [3.0, 6.0, 10.0])
def test_an_event_of_one_day_is_seen_at_every_size(width: float) -> None:
    """Its white outline covered it. P03: a later bar lies on it, as the note says."""
    plot = short().layout(width=width)
    assert in_color(plot, "#00A000", 4) == [True, True, False, True]
    assert "Not visible: 1 bar behind another bar (inner_bars=)." in plot.notes


def test_a_bar_is_seen_within_a_wide_outline() -> None:
    plot = short().inner_bars(linewidth=3).layout(width=5)
    assert in_color(plot, "#00A000", 4) == [True, True, False, True]


def test_a_short_bar_starts_where_it_started_and_long_ones_keep_their_length() -> None:
    def ends(plot: Any) -> list[tuple[float, float]]:
        seen: list[Any] = []
        plot.customize(lambda figure, ax: seen.extend(ax.patches))._bytes("png")
        inner = [p for p in seen if to_hex(p.get_edgecolor()) == "#ffffff"]
        return sorted((p.get_x(), p.get_x() + p.get_width()) for p in inner)

    found = ends(short(inner_bars={"data": SHORT[:1], **SPAN, "color": "level"}))
    assert found[0][0] == pytest.approx(19) and found[0][1] > 20
    both = SHORT.assign(end=SHORT["end"] + 300)
    found = ends(short(inner_bars={"data": both[:3], **SPAN, "color": "level"}))
    assert found == [pytest.approx(v) for v in [(9, 310), (10, 340), (19, 320)]]


def test_short_bars_keep_their_numbers() -> None:
    rows = short().numbers
    rows = rows[(rows["part"] == "inner bar") & (rows["subject"] == "P01")]
    assert list(zip(rows["start"], rows["end"], strict=True)) == [(19, 20)]


def test_a_short_lane_has_its_color_and_does_not_hide_its_inner_bar() -> None:
    people = LONG.assign(days=[1, 1000, 800, 1100])
    inner = {"data": SHORT.assign(start=1, end=1)[:1], **SPAN, "color": "level"}
    plot = short(data=people, inner_bars=inner).bars(color="#0000FF").layout(width=5)
    assert in_color(plot, "#0000FF", 4)[0] and in_color(plot, "#00A000", 4)[0]


def test_a_length_of_0_stays_without_a_bar_and_a_period_of_no_length_is_seen() -> None:
    people = LONG.assign(half=[0, 1, 400, 500])
    plot = draw(data=people, by=None, sort="alphabetical", inner_bars="half")
    plot = plot.inner_bars(color="#00A000").legend(visible=False)
    assert in_color(plot, "#00A000", 4) == [False, True, True, True]
    months = {"data": SHORT, **SPAN, "color": "level"}
    plot = short(inner_bars=months, time_unit="months")
    assert in_color(plot, "#00A000", 4) == [True, True, False, True]
