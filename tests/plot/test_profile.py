"""One subject in several panels: the drawn values against the tables."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.colors import to_hex
from matplotlib.patches import Rectangle
from reading import check_readable, drawn, texts, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot.profile import profile

LABS = pd.DataFrame(
    [
        ("S1", -14, "ALT", 22, 45), ("S1", 1, "ALT", 30, 45), ("S1", 8, "ALT", 150, 45),
        ("S1", 29, "ALT", 5, 45), ("S1", 57, "ALT", 45, 45), ("S1", None, "ALT", 9, 45),
        ("S1", 1, "AST", 36, 35), ("S1", 8, "AST", 20, 35), ("S1", 29, "AST", None, 35),
        ("S2", 1, "ALT", 900, 45),
    ],
    columns=["id", "day", "test", "value", "limit"],
)  # fmt: skip
DOSES = pd.DataFrame(
    [("S1", 1, 20, 10), ("S1", 21, 30, 25), ("S1", 40, None, 0), ("S1", 50, None, 5)],
    columns=["id", "from", "to", "mg"],
)
RESPONSE = pd.DataFrame(
    {"id": "S1", "day": [29, 57, 57], "is": ["SD", "PR", "Unclear"]}
)
EFFECTS = pd.DataFrame(
    [("S1", "Rash", 3, 5), ("S1", "Cough", 9, None), ("S1", "Old", -40, -30)],
    columns=["id", "what", "from", "to"],
)
PEOPLE = pd.DataFrame({"id": ["S1", "S2"], "arm": ["Drug", "Placebo"]})
SPAN = {"start": "from", "end": "to"}
ALT: dict[str, Any] = {
    "data": LABS, "value": "value", "day": "day", "where": {"test": "ALT"},
    "low": 10, "high": "limit",
}  # fmt: skip
PANELS: dict[str, Any] = {
    "Dose (mg)": {"data": DOSES, **SPAN, "value": "mg"},
    "ALT (U/L)": ALT,
    "Side effects": {"data": EFFECTS, **SPAN, "text": "what"},
    "Response": {"data": RESPONSE, "day": "day", "color": "is"},
}


def draw(subject: Any = "S1", data: Any = PEOPLE, **more: Any) -> Any:
    words = {"id": "id", "by": "arm", "panels": PANELS, **more}
    return profile(data, subject, **words)


def alone(**more: Any) -> Any:
    return draw(panels={"P": {**ALT, **more}})


def places(ax: Any, sign: str | None = None) -> list[tuple[float, float]]:
    """The symbols in this panel."""
    return sorted(
        (float(x), float(y))
        for line in ax.lines
        if line.get_linestyle() == "None" and line.get_marker() not in "<>"
        if sign is None or line.get_marker() == sign
        for x, y in line.get_xydata()
    )


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_values_stand_at_their_day_and_height(engine: str) -> None:
    turn = pl.from_pandas if engine == "polars" else (lambda x: x)
    panels = {k: {**v, "data": turn(v["data"])} for k, v in PANELS.items()}
    ax = draw(data=turn(PEOPLE), panels=panels).axes[1]
    # 45 is not above 45. 5 is below 10.
    assert places(ax, "o") == [(-14, 22), (1, 30), (57, 45)]
    assert places(ax, "^") == [(8, 150)]
    assert places(ax, "v") == [(29, 5)]
    (line,) = [
        x for x in ax.lines if x.get_linestyle() == "-" and len(x.get_xdata()) > 2
    ]
    assert list(line.get_xdata()) == [-14, 1, 8, 29, 57]


def test_doses_are_as_high_as_the_amount() -> None:
    ax = draw().axes[0]
    end = ax.get_xlim()[1]
    bars = [
        (p.get_x(), p.get_x() + p.get_width(), p.get_y(), p.get_height())
        for p in ax.patches
    ]
    assert sorted(bars) == [
        (0, 20, 0, 10), (20, 30, 0, 25), (39, end, 0, 0), (49, end, 0, 5),
    ]  # fmt: skip
    assert ax.get_ylim()[0] == 0


def test_all_panels_have_the_same_days() -> None:
    plot = draw()
    assert len({ax.get_xlim() for ax in plot.axes}) == 1
    drawn(plot.figure)
    assert len({round(ax.get_position().x0, 6) for ax in plot.axes}) == 1
    assert [bool(ax.get_xlabel()) for ax in plot.axes] == [False, False, False, True]
    assert plot.axes[0].get_title("left") == "Subject S1, Drug"
    assert "Side effects: 1 ended before \N{MINUS SIGN}14" in " ".join(plot.notes)


def test_the_band_is_the_normal_range() -> None:
    def edges(ax: Any) -> set[tuple[float, float]]:
        found = [c.get_paths()[0].vertices[:, 1] for c in ax.collections]
        return {(float(min(v)), float(max(v))) for v in found}

    assert edges(draw().axes[1]) == {(10, 45)}
    assert edges(alone(low=None).axes) == {(0, 45)}
    assert edges(alone(low=None, high=None).axes) == set()
    # Two tests with their own limits: symbols can show them, a band cannot.
    both = alone(where=None, color="test")
    assert edges(both.axes) == set()
    assert "P: normal ranges not shown because they differ." in both.notes
    assert places(both.axes, "^") == [(1, 36), (8, 150)]


def test_symbols_of_a_response() -> None:
    plot = draw()
    ax = plot.axes[3]
    assert [round(x) for x, _ in places(ax)] == [29, 57, 57]
    drawn(plot.figure)  # two on one day stand above each other
    assert len(set(places(ax))) == 3
    many = pd.DataFrame({"id": "S1", "day": range(9), "is": list("abcdefghi")})
    lanes = draw(panels={"Visit": {"data": many, "day": "day", "color": "is"}})
    assert [(x, round(y)) for x, y in places(lanes.axes)] == [
        (d, 8 - d) for d in range(9)
    ]
    assert {*"abcdefghi"} <= set(words(lanes.figure))
    check_readable(lanes)


def test_responses_keep_their_colors() -> None:
    only = RESPONSE[RESPONSE["is"] != "Unclear"]
    panels = {
        "Side effects": {"data": EFFECTS, **SPAN, "color": "what"},
        "Response": {"data": only, "day": "day", "color": "is"},
    }
    ax = draw(panels=panels).axes[1]
    colors = {x.get_xdata()[0]: x.get_markerfacecolor() for x in ax.lines[1:]}
    assert colors == {29: "#F2CB5C", 57: "#58B28E"}


def test_a_panel_without_levels_takes_the_color_of_the_user() -> None:
    panels = {
        "ALT": ALT,
        "Scans": {"data": RESPONSE, "day": "day"},
        "Doses": {"data": DOSES, **SPAN, "value": "mg"},
    }
    mine = {"ALT": "#7B3FA0", "Scans": "#C2410C", "Doses": "#58B28E"}
    values, scans, doses = draw(panels=panels, colors=mine).axes
    (line,) = [x for x in values.lines if len(x.get_xdata()) == 5]
    assert line.get_color() == "#7B3FA0"
    (scan, *_) = [x for x in scans.lines if x.get_marker() != "None"]
    assert scan.get_markerfacecolor() == "#C2410C"
    assert to_hex(doses.patches[0].get_facecolor()) == "#58b28e"


def test_the_legend_has_only_the_levels_that_occur() -> None:
    only = RESPONSE[RESPONSE["is"] != "Unclear"]
    panels = {"Response": {"data": only, "day": "day", "color": "is"}}
    assert not {"CR", "PD", "NE"} & set(words(draw(panels=panels).figure))
    every = draw(panels=panels, levels={"is": ["CR", "PR", "SD"]})
    assert {"CR", "PR", "SD"} <= set(words(every.figure))


def test_each_bar_has_its_name_above_it() -> None:
    long = [f"A side effect with quite a long name, number {i}" for i in range(12)]
    data = pd.DataFrame({"id": "S1", "what": long, "from": range(1, 121, 10)})
    twice = pd.DataFrame({"id": "S1", "what": "Twice", "from": [5, 9], "to": [50, 20]})
    data = pd.concat([data.assign(to=data["from"] + 3), twice])
    plot = draw(panels={"P": {"data": data, **SPAN, "text": "what"}})
    ax = plot.axes
    check_readable(plot)
    # The axis has nearly the whole width of the page.
    assert ax.get_position().width > 0.9
    named = [t for t in ax.texts if t.get_text() != "P"]
    assert len(named) == len(ax.patches) == 14
    for text in named:
        x, y = text.xy
        (bar,) = [p for p in ax.patches if round(p.get_y() + 0.45) == round(y)]
        ends = (bar.get_x(), bar.get_x() + bar.get_width())
        assert x == pytest.approx(ends[text.get_ha() == "right"])
        row = data[data["what"] == text.get_text()]
        assert ends[0] + 1 in set(row["from"])


def test_severity_has_the_same_colors_as_in_the_timeline() -> None:
    data = EFFECTS.assign(grade=["SEVERE", "MILD", "LIFE THREATENING"])
    part = {"data": data, **SPAN, "text": "what", "color": "grade"}
    axis = {"x_axis": {"min": -50}}
    doses = {"data": DOSES, **SPAN, "color": "mg"}
    one = draw(panels={"E": part}, **axis)
    two = ts.plot.timeline(PEOPLE, "S1", id="id", bars={"D": doses, "E": part}, **axis)

    def colors(ax: Any) -> dict[float, Any]:
        return {round(p.get_x(), 6): p.get_facecolor() for p in ax.patches}

    first, second = colors(one.axes), colors(two.axes)
    assert len(first) == 3 and first.items() <= second.items()
    # Light to dark: mild (day 9), severe (day 3), life threatening (day -40).
    light = [sum(first[x][:3]) for x in (8, 2, -40)]
    assert light == sorted(light, reverse=True)
    legend = [w for w in words(one.figure) if w.isupper() and len(w) > 2]
    assert legend[-3:] == ["MILD", "SEVERE", "LIFE THREATENING"]


def test_levels_of_a_table_in_the_panels() -> None:
    said = {"is": {"Partial": "PR", "Stable": "SD", "Open": "Unclear"}}
    subjects = ts.subject_data(PEOPLE, id="id", by="arm")
    panels = {"Response": PANELS["Response"]}
    for plot in (
        draw(panels=panels, levels=said),
        subjects.plot.profile("S1", panels=panels, levels=said),
    ):
        assert {"Partial", "Stable", "Open"} <= set(words(plot.figure))
    with pytest.raises(InputError, match="no column 'iss'"):
        draw(panels=panels, levels={"iss": ["PR"]})


def test_a_smaller_page_in_a_report_shows_the_same_picture() -> None:
    from io import BytesIO

    from matplotlib.image import imread

    plot = draw()
    page = plot.figure
    size = page.get_size_inches().copy()

    def picture(dpi: float) -> Any:
        out = BytesIO()
        page.savefig(out, format="png", dpi=dpi)
        out.seek(0)
        return imread(out)

    page.set_size_inches(size * 0.85, forward=False)  # as tabular_report does it
    small = picture(100 / 0.85)
    assert list(page.get_size_inches()) == list(size * 0.85)
    page.set_size_inches(size, forward=False)
    whole = picture(100)
    assert small.shape == whole.shape and np.array_equal(small, whole)


def test_what_is_missing_is_counted() -> None:
    plot = alone(where=None, color="test")
    assert "P: 2 rows with a missing day or value not shown." in plot.notes
    two = draw(["S1", "S2"])
    assert len(two.pages) == 2
    assert {"No data", "None"} <= set(words(two.pages[1]))
    check_readable(two)


def test_own_axis_for_a_panel() -> None:
    said = {"scale": "log", "min": 1, "max": 1000, "label": "U/L"}
    ax = alone(y_axis=said, y_lines={135: "3 x limit"}).axes
    assert ax.get_yscale() == "log" and ax.get_ylim() == (1, 1000)
    assert ax.get_ylabel() == "U/L"
    assert "3 x limit" in [t.get_text() for t in ax.texts]


def test_the_frame_holds_what_is_drawn() -> None:
    frame = draw().frame
    alt = frame[frame["section"] == "ALT (U/L)"]
    assert list(alt["range"]) == ["", "", "above", "below", ""]
    assert list(alt["value"]) == [22, 30, 150, 5, 45]
    assert (frame["part"] == "bar").sum() == 4 + 2
    subjects = ts.subject_data(PEOPLE, id="id", by="arm")
    assert subjects.plot.profile("S1", panels=PANELS).frame.equals(frame)


def test_weeks_and_a_line_on_all_panels() -> None:
    plot = draw(show_in="weeks", x_lines={4: "Scan"})
    assert plot.axes[3].get_xlabel() == "Weeks since the start"
    assert places(plot.axes[1], "^") == [(pytest.approx(8 / 7), 150)]
    assert sum("Scan" in [t.get_text() for t in a.texts] for a in plot.axes) == 1
    check_readable(plot)


@pytest.mark.parametrize(
    ("panel", "says"),
    [
        ({"value": "value"}, 'say when: "day" for a value'),
        ({"day": "day", "start": "day"}, "not both"),
        (
            {"value": "value", **SPAN, "text": "test"},
            "'text' has no meaning in this panel",
        ),
        ({"day": "day", "valeu": "value"}, "Did you mean 'value'"),
        ({"day": "dya", "value": "value"}, "Did you mean 'day'"),
        ({"day": "day", "value": "value", "y_axis": {"mn": 1}}, r"'P'.*'mn'"),
        ({"start": "day", "value": "value"}, "cannot be -5 high"),
    ],
)
def test_what_does_not_fit_stops_with_help(panel: Any, says: str) -> None:
    data = LABS.assign(value=-5) if "high" in says else LABS
    with pytest.raises(InputError, match=says):
        draw(panels={"P": {"data": data, **panel}})
    with pytest.raises(InputError, match="say what to draw"):
        draw(panels=None)
    with pytest.raises(InputError, match="has no meaning in this figure"):
        draw(marks={})


def test_many_panels_and_long_names_can_be_read(tmp_path: Path) -> None:
    rng = np.random.default_rng(4)
    names = [
        f"Laboratory test number {i} with a very long name (mmol/L)" for i in range(8)
    ]
    data = pd.DataFrame(
        {
            "id": "S1", "day": np.tile(np.arange(1, 90, 4), 8),
            "test": np.repeat(names, 23), "value": rng.lognormal(3, 1, 184),
        }
    )  # fmt: skip
    own = {"data": data, "value": "value", "day": "day"}
    plot = draw(panels={n: {**own, "where": {"test": n}} for n in names})
    check_readable(plot)
    heads = [t for t in texts(plot.figure) if t.get_text() in names]
    assert len(heads) == 8
    one = draw(panels={"All tests": {**own, "color": "test"}})
    check_readable(one)
    assert len(places(one.axes)) == 184
    plot.save(tmp_path / "profile.svg")
    assert not [p for ax in plot.axes for p in ax.patches if isinstance(p, Rectangle)]


def test_text_at_the_points() -> None:
    plot = alone(text="value")
    drawn(plot.pages[0])
    shown = [t.get_text() for t in texts(plot.pages[0]) if t.get_visible()]
    values = [r["text"] for r in plot.numbers.to_dict("records")]
    assert values == ["22", "30", "150", "5", "45"]
    assert all(shown.count(v) for v in values)
    check_readable(plot)


def test_text_at_the_points_does_not_lie_on_the_line() -> None:
    plot = alone(text="value")
    page = plot.pages[0]
    renderer = drawn(page)
    ax = page.axes[0]
    (line,) = [m for m in ax.lines if len(m.get_xdata()) == 5]
    dense = line.get_path().interpolated(200).vertices
    at = ax.transData.transform(dense)
    beside = [t for t in texts(page) if t.get_text() in {"22", "30", "150", "5", "45"}]
    assert beside
    for text in beside:
        assert not text.get_window_extent(renderer).padded(-1).count_contains(at)


def test_text_at_the_symbols() -> None:
    plot = draw(panels={"Response": {**PANELS["Response"], "text": "day"}})
    shown = words(plot.pages[0])
    assert {"29", "57"} <= {*shown}
    assert [*plot.numbers["text"]] == ["29", "57", "57"]
    check_readable(plot)


def test_text_without_room_is_counted() -> None:
    many = pd.DataFrame({"id": "S1", "day": range(80), "value": range(80)})
    plot = draw(panels={"P": {"data": many, "value": "value", "day": "day",
                              "text": "value"}})  # fmt: skip
    assert any("P: " in n and "not labeled" in n for n in plot.notes)
