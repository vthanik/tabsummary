"""One subject in several panels: its numbers, its marks, and that it can be read."""

from __future__ import annotations

import re
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from matplotlib.colors import to_hex, to_rgb

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot import profile
from tabsummary.plot._layout import Page, Plot
from tabsummary.plot._paint import drawn
from tabsummary.plot._spec import Mark

DATA = Path(__file__).parents[2] / "docs" / "examples" / "data"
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
    [
        ("S1", "Rash", 3, 5, "Mild"), ("S1", "Cough", 9, None, "Severe"),
        ("S1", "Old", -40, -30, "Mild"), ("S1", "Fever", None, 30, "Mild"),
    ],
    columns=["id", "what", "from", "to", "grade"],
)  # fmt: skip
PEOPLE = pd.DataFrame({"id": ["S1", "S2"], "arm": ["Drug", "Placebo"]})
SPAN = {"start": "from", "end": "to"}
ALT: dict[str, Any] = {
    "data": LABS, "value": "value", "day": "day", "where": {"test": "ALT"},
    "lln": 10, "uln": "limit",
}  # fmt: skip
PANELS: dict[str, Any] = {
    "Dose (mg)": {"data": DOSES, **SPAN, "value": "mg"},
    "ALT (U/L)": ALT,
    "Side effects": {"data": EFFECTS, **SPAN, "text": "what", "color": "grade"},
    "Response": {"data": RESPONSE, "day": "day", "color": "is"},
}


def draw(subject: Any = "S1", data: Any = PEOPLE, **more: Any) -> Any:
    return profile(data, subject, **{"id": "id", "by": "arm", "panels": PANELS, **more})


def alone(**more: Any) -> Any:
    return draw(panels={"P": {**ALT, **more}})


def panel(page: Page, name: str) -> Plot:
    return next(p for p in page.plots if p.panel.name == name)


def marks(plot: Plot, part: str) -> list[Mark]:
    return [m for m in plot.marks if m.part == part]


# ---- the numbers


def test_the_numbers_are_those_of_the_data() -> None:
    table = draw().numbers.fillna({"start": -999, "end": 999})
    has = {n: own.reset_index(drop=True) for n, own in table.groupby("panel")}
    dose, side, tumor = has["Dose (mg)"], has["Side effects"], has["Response"]
    # Day 1 begins at 0, and a bar includes its last day.
    assert list(dose["start"]) == [0, 20, 39, 49]
    assert list(dose["end"]) == [20, 30, 999, 999]
    assert list(dose["value"]) == [10, 25, 0, 5]
    assert list(side["text"]) == ["Rash", "Cough", "Fever"]
    assert list(side["start"]) == [2, 8, -999] and list(side["end"]) == [5, 999, 30]
    assert list(tumor["group"]) == ["SD", "PR", "Unclear"]
    assert list(tumor["start"]) == list(tumor["end"]) == [29, 57, 57]
    assert list(has["ALT (U/L)"]["start"]) == [-14, 1, 8, 29, 57]
    assert list(has["ALT (U/L)"]["value"]) == [22, 30, 150, 5, 45]
    alt = table[table["panel"] == "ALT (U/L)"]
    # 45 is not above 45. 5 is below 10.
    assert list(alt["range"]) == ["", "", "above", "below", ""]
    assert set(alt["lln"]) == {10} and set(alt["uln"]) == {45}


def test_results_count_each_panel() -> None:
    found = draw().results.set_index(["panel", "statistic"])["value"]
    assert found["ALT (U/L)", "values"] == 5
    assert (found["ALT (U/L)", "lowest"], found["ALT (U/L)", "highest"]) == (5, 150)
    assert found["ALT (U/L)", "above the range"] == 1
    assert found["Side effects", "periods"] == 3
    assert found["Side effects", "without a start"] == 1
    assert found["Side effects", "without an end"] == 1
    assert found["Response", "events"] == 3


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_values_stand_at_their_day_and_height(engine: str) -> None:
    said = ALT if engine == "pandas" else {**ALT, "data": pl.from_pandas(LABS)}
    plot = panel(draw(panels={"P": said})._layout_of(), "P")
    (line,) = marks(plot, "lines")
    assert list(zip(line.x, line.y, strict=True)) == [
        (-14, 22), (1, 30), (8, 150), (29, 5), (57, 45),
    ]  # fmt: skip
    signs = {m.own["marker"]: list(m.y) for m in marks(plot, "points")}
    assert signs == {"o": [22, 30, 45], "^": [150], "v": [5]}


def test_bars_begin_and_end_at_their_days() -> None:
    page = draw()._layout_of()
    side = panel(page, "Side effects")
    assert side.panel.y.names == ("Fever", "Rash", "Cough")
    low, high = side.x.scale.low, side.x.scale.high
    bars = {
        round((y + y2) / 2): (x, x2)
        for m in marks(side, "bars")
        for x, x2, y, y2 in zip(m.x, m.x2, m.y, m.y2, strict=True)  # type: ignore[arg-type]
    }
    assert bars[1] == (2, 5)  # day 3 to the end of day 5
    assert low < bars[0][0] and bars[0][1] == 30  # an arrow at the left of Fever
    assert bars[2][0] == 8 and bars[2][1] < high  # and at the right of Cough
    arrows = [
        (a, b)
        for m in marks(side, "arrows")
        for a, b in zip(m.x, m.x2, strict=True)  # type: ignore[arg-type]
    ]
    assert sorted(b for _, b in arrows) == [low, high]
    dose = panel(page, "Dose (mg)")
    heights = {
        float(x): (float(y), float(y2))
        for m in marks(dose, "bars")
        for x, y, y2 in zip(m.x, m.y, m.y2, strict=True)  # type: ignore[arg-type]
    }
    # No dose from day 40 on: a bar without a height.
    assert heights == {0: (0, 10), 20: (0, 25), 39: (0, 0), 49: (0, 5)}
    assert dose.y.scale.low == 0


def test_all_panels_have_one_axis_at_the_bottom() -> None:
    page = draw()._layout_of()
    ends = {(p.left, p.wide, p.x.scale.low, p.x.scale.high) for p in page.plots}
    assert len(ends) == 1
    assert [p.x_shown for p in page.plots] == [False, False, False, True]
    assert texts(page, "axis_labels") == ["Days since the start"]


def test_a_long_time_has_a_mark_every_four_weeks() -> None:
    data = pd.DataFrame({"id": "S1", "day": [-14, 57, 113, 169], "v": [64, 71, 35, 43]})
    page = draw(panels={"P": {"data": data, "value": "v", "day": "day"}})._layout_of()
    assert page.plots[0].x.places == [0, 28, 56, 84, 112, 140, 168]


def test_the_normal_range_follows_its_limits() -> None:
    data = LABS.assign(limit=[45, 45, 60, 60, 60, 45, 35, 35, 35, 45])
    (area,) = marks(
        draw(panels={"P": {**ALT, "data": data}})._spec.panels[0], "shading"
    )
    assert area.y2 is not None and area.x2 is not None
    assert list(area.y2) == [45, 60]
    assert list(area.x) == [-np.inf, 4.5] and list(area.x2) == [4.5, np.inf]


def test_a_normal_range_with_one_limit_or_none() -> None:
    def signs(plot: Any) -> dict[str, list[float]]:
        points = marks(plot._layout_of().plots[0], "points")
        return {m.own["marker"]: list(m.x) for m in points}

    one, none = alone(lln=None), alone(lln=None, uln=None)
    (area,) = marks(one._spec.panels[0], "shading")
    assert area.y2 is not None and (area.y[0], area.y2[0]) == (-np.inf, 45)
    assert signs(one) == {"o": [-14, 1, 29, 57], "^": [8]}
    assert marks(none._spec.panels[0], "shading") == []
    assert signs(none) == {"o": [-14, 1, 8, 29, 57]}


def test_ranges_that_differ_between_groups_are_not_drawn() -> None:
    plot = alone(where=None, color="test")
    # The symbols can show the limits of each test, one area cannot.
    points = marks(plot._layout_of().plots[0], "points")
    high = {
        (x, y)
        for m in points
        if m.own["marker"] == "^"
        for x, y in zip(m.x, m.y, strict=True)
    }
    assert high == {(1, 36), (8, 150)}
    assert "P: normal ranges not shown because they differ." in plot.notes
    assert "Normal range" not in texts(plot._layout_of(), "legend")


# ---- what is told


def test_what_is_missing_is_counted() -> None:
    notes = draw().notes
    assert "ALT (U/L): 1 record with a missing day or value not shown." in notes
    assert "Side effects: 1 ended before −14, not shown." in notes
    assert "Side effects: 1 bar without a recorded start." in notes
    assert "Arrow at the start of a bar = no start recorded." in notes
    assert "Arrow at the end of a bar = no end recorded." in notes


def test_missing_records_of_all_groups_are_counted() -> None:
    notes = alone(where=None, color="test").notes
    assert "P: 2 records with a missing day or value not shown." in notes


def test_an_arrow_says_why_it_is_there() -> None:
    notes = draw().x_axis(limits=(-7, 25)).notes
    end = (
        "Arrow at the end of a bar = no end recorded, or it continues beyond the "
        "axis range."
    )
    assert end in notes and any(n.startswith("Outside the range") for n in notes)
    rash = EFFECTS[EFFECTS["what"] == "Rash"]
    said = {"P": {"data": rash, **SPAN, "text": "what"}}
    plot = draw(panels=said)
    assert not [n for n in plot.notes if "Arrow" in n]
    plot = plot.x_axis(limits=(3, 10))
    assert "Arrow at the start of a bar = it began before the axis range." in plot.notes
    assert not [n for n in plot.arrows(visible=False).notes if "Arrow" in n]


def test_a_subject_without_data_has_empty_panels() -> None:
    page = draw("S2")._layout_of()
    assert texts(page).count("None") == 2 and "No data" in texts(page)
    assert faults(page) == []


# ---- each argument


def test_units_start_and_levels() -> None:
    weeks = draw(display_unit="weeks")
    assert texts(weeks._layout_of(), "axis_labels") == ["Weeks since the start"]
    alt = weeks.numbers[weeks.numbers["panel"] == "ALT (U/L)"]
    assert list(alt["start"]) == pytest.approx([d / 7 for d in (-14, 1, 8, 29, 57)])
    early = draw(start=-50)
    assert "Old" in early._spec.panels[2].y.names
    assert not [n for n in early.notes if "ended before" in n]
    said = {"is": {"Partial": "PR", "Stable": "SD", "Open": "Unclear"}}
    named = draw(levels=said)._spec.panels[3].y.names
    assert named == ("Partial", "Stable", "Open")
    with pytest.raises(InputError, match="no variable 'iss'"):
        draw(levels={"iss": ["PR"]})


def test_a_level_that_is_named_has_a_row_without_a_symbol() -> None:
    panels = {"Response": PANELS["Response"]}
    names = draw(panels=panels)._spec.panels[0].y.names
    assert set(names) == {"SD", "PR", "Unclear"}
    every = draw(panels=panels, levels={"is": ["CR", "PR", "SD", "Unclear"]})
    assert every._spec.panels[0].y.names == ("CR", "PR", "SD", "Unclear")


def test_each_event_has_the_row_of_its_name() -> None:
    names = list("abcdefghi")
    many = pd.DataFrame({"id": "S1", "day": range(9), "is": names})
    page = draw(panels={"V": {"data": many, "day": "day", "color": "is"}})._layout_of()
    found = {m.group: (list(m.x), list(m.y)) for m in marks(page.plots[0], "marks")}
    assert found == {name: ([i], [i]) for i, name in enumerate(names)}
    assert set(names) <= set(texts(page)) and faults(page) == []
    # Levels without a meaning have the color of the ink, not one of nine.
    colors = {m.own["color"] for m in marks(page.plots[0], "marks")}
    assert colors == {"#1A1A1A"}


def test_responses_keep_their_colors() -> None:
    known = RESPONSE[RESPONSE["is"] != "Unclear"]
    page = draw(panels={"R": {"data": known, "day": "day", "color": "is"}})._layout_of()
    colors = {m.group: m.own["color"] for m in marks(page.plots[0], "marks")}
    assert colors == {"SD": "#F2CB5C", "PR": "#58B28E"}


def test_severity_goes_from_light_to_dark() -> None:
    data = EFFECTS.assign(grade=["SEVERE", "MILD", "LIFE THREATENING", "MILD"])
    said = {"data": data, **SPAN, "text": "what", "color": "grade"}
    page = draw(panels={"E": said}, start=-50)._layout_of()
    order = ["MILD", "SEVERE", "LIFE THREATENING"]
    assert [k.entry.group for k in page.keys] == order
    colors = {m.group: m.own["color"] for m in marks(page.plots[0], "bars")}
    light = [sum(to_rgb(colors[name])) for name in order]
    assert light == sorted(light, reverse=True) and len(set(light)) == 3


def test_many_long_names_and_one_name_twice() -> None:
    long = [f"A side effect with quite a long name, number {i}" for i in range(12)]
    data = pd.DataFrame({"id": "S1", "what": long, "from": range(1, 121, 10)})
    twice = pd.DataFrame({"id": "S1", "what": "Twice", "from": [5, 9], "to": [50, 20]})
    data = pd.concat([data.assign(reference=data["from"] + 3), twice])
    page = draw(panels={"P": {"data": data, **SPAN, "text": "what"}})._layout_of()
    assert faults(page) == []
    names = page.plots[0].panel.y.names
    # The second bar would lie on the first: it has a row below it.
    assert len(names) == 14 and names[names.index("Twice") + 1] == ""
    begin = data.set_index("what")["from"] - 1
    for m in marks(page.plots[0], "bars"):
        for x, y, y2 in zip(m.x, m.y, m.y2, strict=True):  # type: ignore[arg-type]
            name = names[round((y + y2) / 2)] or "Twice"
            assert x in np.atleast_1d(begin[name])


def test_text_at_the_symbols_and_in_the_numbers() -> None:
    plot = draw(panels={"Response": {**PANELS["Response"], "text": "day"}})
    assert sorted(texts(plot._layout_of(), "data_labels")) == ["29", "57", "57"]
    assert [*plot.numbers["text"]] == ["29", "57", "57"]
    assert [*alone(text="value").numbers["text"]] == ["22", "30", "150", "5", "45"]


def test_labels_and_subject_data() -> None:
    subjects = ts.subject_data(PEOPLE, id="id", by="arm")
    plot = profile(subject_data=subjects, subject="S1", panels=PANELS,
                   labels={"grade": "Severity"})  # fmt: skip
    page = plot._layout_of()
    assert "Severity" in texts(page, "legend")
    assert plot.numbers.equals(draw().numbers)
    assert "Subject S1, Drug" in texts(page)


def test_text_at_the_points() -> None:
    page = alone(text="value")._layout_of()
    assert sorted(texts(page, "data_labels")) == ["150", "22", "30", "45", "5"]
    page = alone(text="value").add_refline(x=8, label="Scan")._layout_of()
    line = next(s for s in page.strokes if s.part == "reflines")
    for t in page.texts:
        if t.part == "data_labels":
            low, high = t.corners.min(axis=0)[0], t.corners.max(axis=0)[0]
            assert not low < line.x < high
    # Nor does a text lie on the line of the values.
    plot = page.plots[0]
    (line,) = marks(plot, "lines")
    day = np.linspace(-14, 57, 2000)
    at = np.interp(day, line.x, line.y)
    for t in page.texts:
        if t.part == "data_labels":
            (a, b), (c, d) = t.corners.min(axis=0) + 1, t.corners.max(axis=0) - 1
            x = plot.left + plot.wide * plot.x.scale(day)
            y = plot.bottom + plot.high * plot.y.scale(at)
            assert not ((a < x) & (x < c) & (b < y) & (y < d)).any()
    many = pd.DataFrame({"id": "S1", "day": np.arange(200) / 4 + 1, "v": 5.0})
    crowd = draw(panels={"P": {"data": many, "value": "v", "day": "day", "text": "v"}})
    assert any("not shown for lack of space" in n for n in crowd.notes)
    assert faults(crowd._layout_of()) == []


@pytest.mark.parametrize(
    ("said", "says"),
    [
        ({"value": "value"}, 'say when: "day" for a value'),
        ({"day": "day", "start": "day"}, "not both"),
        ({"value": "value", **SPAN, "text": "test"}, "'text' has no meaning in this"),
        ({"day": "day", "valeu": "value"}, "Did you mean 'value'"),
        ({"day": "dya", "value": "value"}, "Did you mean 'day'"),
        ({"day": "day", "value": "value", "y_axis": {}}, r".y_axis(panel='P')"),
        ({"day": "day", "value": "value", "y_lines": {}}, r".add_refline(y=..., "),
        ({"start": "day", "value": "value"}, "cannot be -5 high"),
    ],
)
def test_what_does_not_fit_stops_with_help(said: Any, says: str) -> None:
    data = LABS.assign(value=-5) if "high" in says else LABS
    with pytest.raises(InputError, match=re.escape(says)):
        draw(panels={"P": {"data": data, **said}})


def test_dates_have_no_place_on_the_axis() -> None:
    data = LABS.assign(day=pd.Timestamp("2024-03-04"))
    with pytest.raises(InputError, match=r"it holds dates\. Calculate the days first"):
        draw(panels={"P": {**ALT, "data": data}})


def test_panels_and_subject_are_needed() -> None:
    with pytest.raises(InputError, match="say what to draw"):
        draw(panels={})
    with pytest.raises(InputError, match="S3"):
        draw("S3")


# ---- the methods


def test_a_panel_has_its_own_axis_and_lines() -> None:
    plot = draw().y_axis(panel="ALT (U/L)", scale="log", limits=(1, 1000))
    plot = plot.add_refline(y=135, label="3 x limit", panel="ALT (U/L)")
    page = plot._layout_of()
    alt = panel(page, "ALT (U/L)")
    assert alt.y.scale.log and (alt.y.scale.low, alt.y.scale.high) == (1, 1000)
    lines = [s for s in page.strokes if s.part == "reflines"]
    assert len(lines) == 1 and alt.bottom < lines[0].y < alt.bottom + alt.high
    assert faults(page) == []
    for say in (
        lambda: plot.add_refline(y=3), lambda: plot.add_text("a", x=1, y=1),
        lambda: plot.add_line(x=[1, 2], y=[1, 2]),
    ):  # fmt: skip
        with pytest.raises(InputError, match="each panel has its own y axis"):
            say()


def test_a_panel_has_its_own_label_and_colors() -> None:
    plot = draw().y_axis(panel="ALT (U/L)", label="U/L")
    plot = plot.lines(panel="ALT (U/L)", color="#7B3FA0")
    plot = plot.bars(panel="Dose (mg)", color="#58B28E")
    page = plot._layout_of()
    assert "U/L" in texts(page, "axis_labels")
    dose, alt, *_ = drawn(page, plot._looks()).axes
    assert "#7b3fa0" in {to_hex(m.get_color()) for m in alt.lines}
    faces = [to_hex(c) for m in dose.collections for c in m.get_facecolor()]
    faces += [to_hex(m.get_facecolor()) for m in dose.patches]
    assert "#58b28e" in faces
    assert faults(page) == []


def test_a_row_without_a_name_puts_no_text_beside_the_page() -> None:
    plot = draw(panels={"Visit": {"data": LABS, "day": "day"}})
    assert "" not in texts(plot._layout_of())
    assert not faults(plot.font(fontsize=12).layout(width=3.5)._layout_of())


def test_a_line_through_all_panels_has_one_text() -> None:
    page = draw().add_refline(x=28, label="Scan")._layout_of()
    lines = [s for s in page.strokes if s.part == "reflines"]
    assert len(lines) == len(PANELS) and len({s.x for s in lines}) == 1
    assert texts(page).count("Scan") == 1


def test_a_group_can_be_colored_and_hidden() -> None:
    plot = draw().group("Severe", color="black")
    page = plot._layout_of()
    looks = {k.entry.group: k for k in page.keys if k.entry.group}
    assert set(looks) == {"Mild", "Severe"}
    hidden = plot.group("Severe", visible=False)._layout_of()
    assert "Severe" not in texts(hidden, "legend")
    with pytest.raises(InputError, match="no group 'Sever'"):
        draw().group("Sever", color="red")


def test_the_legend_has_only_what_is_seen() -> None:
    assert texts(draw("S2")._layout_of(), "legend") == [
        "Normal range", "Above the normal range"
    ]  # fmt: skip
    found = texts(draw()._layout_of(), "legend")
    assert {"Mild", "Severe", "Normal range", "Below the normal range"} <= set(found)
    assert "SD" not in found  # it is the name of a row


def test_a_file_for_each_subject(tmp_path: Path) -> None:
    both = draw(["S1", "S2"])
    both.save(tmp_path / "profile-{id}.png", dpi=60)
    paths = [*tmp_path.iterdir()]
    assert {p.name for p in paths} == {"profile-S1.png", "profile-S2.png"}
    assert all(p.stat().st_size > 1000 for p in paths)
    assert set(both.numbers["subject"]) == {"S1", "S2"}
    with pytest.raises(InputError, match="this figure has 2 pictures"):
        both.save(tmp_path / "x.png")
    with pytest.raises(InputError, match="Did you mean 'id'"):
        both.save(tmp_path / "{idd}.png")
    draw("S1").save(tmp_path / "{id}.pdf")
    assert (tmp_path / "S1.pdf").exists()
    # What is said of the figure holds for each picture.
    for one in both.x_axis(limits=(0, 28)).title("Study 1")._pages():
        page = one._layout_of()
        assert "Study 1" in texts(page) and page.plots[0].x.scale.high == 28


def test_a_text_of_one_subject_can_be_changed_among_several() -> None:
    both = draw(["S1", "S2"])
    named = both.replace_text({"Subject S1, Drug": "Patient 1", "Response": "Tumor"})
    first, second = (texts(p._layout_of()) for p in named._pages())
    assert "Patient 1" in first and "Subject S2, Placebo" in second
    assert "Tumor" in first and "Tumor" in second
    assert named.notes == both.notes
    with pytest.raises(InputError, match="Did you mean 'Subject S1, Drug'"):
        both.replace_text({"Subject S1, Drugs": "Patient 1"}).notes  # noqa: B018


def test_a_report_gets_a_page_for_each_subject() -> None:
    from tabsummary.plot._report import told

    assert told(draw())["add_footnote"] == [*draw().notes]
    pages = told(draw(["S1", "S2"]))["data"]
    assert [p._spec.file for p in pages] == [{"id": "S1"}, {"id": "S2"}]
    assert "S1" in told(pages[0])["alt"] and "S2" in told(pages[1])["alt"]


def test_the_names_of_its_parts() -> None:
    names = draw().show(names=True)
    assert {"bars", "lines", "points", "marks", "shading"} <= {
        i.key for i in names._items
    }


# ---- the picture


@pytest.mark.parametrize("wide", [3.5, 4.7, 7.2])
@pytest.mark.parametrize("letters", [5, 8, 12])
def test_all_of_it_can_be_read(wide: float, letters: float) -> None:
    long = EFFECTS.replace("Cough", "Application site dermatitis with itching")
    said = {
        **PANELS, "ALT (U/L)": {**ALT, "text": "value"},
        "Side effects": {**PANELS["Side effects"], "data": long},
    }  # fmt: skip
    plot = draw(panels=said).font(fontsize=letters).layout(width=wide)
    for one in (plot, plot.add_refline(x=28, label="Scan"), plot.legend("top"),
                plot.x_axis(limits=(0, 40)), plot.stripes()):  # fmt: skip
        assert faults(one._layout_of()) == []


def test_eight_panels_and_eight_lines() -> None:
    names = [f"Laboratory test {i} with a very long name (mmol/L)" for i in range(8)]
    values = np.random.default_rng(4).lognormal(3, 1, 184)
    data = pd.DataFrame({"id": "S1", "day": np.tile(np.arange(1, 90, 4), 8),
                         "test": np.repeat(names, 23), "value": values})  # fmt: skip
    own = {"data": data, "value": "value", "day": "day"}
    page = draw(panels={n: {**own, "where": {"test": n}} for n in names})._layout_of()
    assert texts(page, "panel_labels")[1:] == names and faults(page) == []
    one = draw(panels={"All tests": {**own, "color": "test"}})._layout_of()
    assert faults(one) == []
    assert sum(len(m.x) for m in marks(one.plots[0], "points")) == 184


def test_a_real_subject() -> None:
    subjects, labs, effects = (
        pd.read_csv(DATA / f"{n}.csv") for n in ("adsl", "adlb", "adae")
    )
    lab = {"data": labs, "value": "AVAL", "day": "ADY", "uln": "ANRHI"}
    plot = profile(
        subjects, "01-714-1195", id="USUBJID", by="TRT01A",
        panels={
            "ALT (U/L)": {**lab, "where": {"PARAMCD": "ALT"}, "text": "AVAL"},
            "Bilirubin (umol/L)": {**lab, "where": {"PARAMCD": "BILI"}},
            "Adverse events": {"data": effects, "start": "ASTDY", "end": "AENDY",
                               "text": "AEDECOD", "color": "AESEV"},
        },
    )  # fmt: skip
    for wide, letters in product((4.7, 7.2), (8, 9)):
        page = plot.layout(width=wide).font(fontsize=letters)._layout_of()
        assert faults(page) == []
