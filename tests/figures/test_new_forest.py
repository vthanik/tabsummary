"""Forest plot: its rows, columns, arrows, words and errors."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from random_figures import SIZES, WIDTHS
from random_two import faults_of, random_forest

import tabsummary as ts
from tabsummary import InputError

NE = float("nan")
ROWS = pd.DataFrame(
    {
        "part": ["", "Sex", "Sex", "Region", "Region"],
        "name": ["All patients", "Women", "Men", "Europe", "Asia"],
        "hr": [0.71, 0.65, 0.78, 0.7, NE],
        "from": [0.55, 0.45, 0.55, 0.5, NE],
        "to": [0.92, 0.94, 1.1, 0.98, NE],
        "n": [400, 190, 210, 330, 70],
        "p": [0.009, 0.02, 0.16, 0.0004, NE],
    }
)
FAVORS = ("Drug better", "Placebo better")
rng = np.random.default_rng(5)
PEOPLE = pd.DataFrame(
    {
        "id": range(200),
        "arm": ["Placebo", "Drug"] * 100,
        "sex": rng.choice(["Women", "Men"], 200),
        "stage": rng.choice(["III", "IV"], 200),
        "days": rng.exponential(300, 200).round() + 1,
        "died": rng.integers(0, 2, 200),
        "x": rng.normal(60, 9, 200).round(1),
    }
)


def draw(data=ROWS, **more):
    said = {
        "label": "name", "estimate": "hr", "low": "from", "high": "to",
        "heading": "part", "measure": "Hazard ratio",
    }  # fmt: skip
    return ts.plot.forest(data, **{**said, **more})


def survival(**more):
    table = ts.survival(PEOPLE, time="days", event={"died": 1}, by="arm")
    return table.compare("Placebo").subgroups(["sex", "stage"], **more)


def marks(plot, part, panel=0, **page):
    return [m for m in plot._layout_of(**page).plots[panel].marks if m.part == part]


def rows(page, part="text_columns", panel=None):
    """The texts beside the plot by row, from the top."""
    found: dict[float, list] = {}
    for t in page.texts:
        if t.part == part and panel in (None, t.panel):
            found.setdefault(round(t.y), []).append(
                (t.x, "".join(r.text for r in t.line))
            )
    return [[v for _, v in sorted(found[y])] for y in sorted(found, reverse=True)]


def same(new, old):
    for word in ("estimate", "low", "high"):
        np.testing.assert_allclose(new[word], old[word], rtol=1e-12)


# ---- numbers


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_the_estimates_of_a_frame_are_drawn_as_they_are(engine):
    data = ROWS if engine == "pandas" else pl.from_pandas(ROWS)
    plot = draw(data, weight="n")
    same(plot.numbers, ROWS.set_axis(["part", "label", "estimate", "low", "high", "n",
                                      "p"], axis=1))  # fmt: skip
    assert [*plot.numbers["label"]] == [*ROWS["name"]]
    assert [*plot.numbers["heading"]] == ["", "Sex", "Sex", "Region", "Region"]
    lines, points = marks(plot, "intervals"), marks(plot, "points")
    assert [float(m.x[0]) for m in points] == [0.71, 0.65, 0.78, 0.7]
    assert [(float(m.x[0]), float(m.x2[0])) for m in lines] == [
        (0.55, 0.92), (0.45, 0.94), (0.55, 1.1), (0.5, 0.98)
    ]  # fmt: skip


@pytest.mark.parametrize("kind", ["subgroups", "model", "comparison", "levels"])
def test_the_results_of_a_table_are_its_numbers(kind):
    table, name = {
        "subgroups": lambda: (survival(interaction=True), "subgroups"),
        "model": lambda: (ts.model(PEOPLE, kind="logistic", event={"died": 1},
                                   predictors=["x", "sex"]), "odds ratios"),
        "comparison": lambda: (ts.summary(PEOPLE, ["x", "days"], by="arm")
                               .compare("Placebo", "difference"), "comparisons"),
        "levels": lambda: (ts.summary(PEOPLE, ["sex", "stage"], by="arm")
                           .compare("Placebo", "difference"), "comparisons"),
    }[kind]()  # fmt: skip
    plot, want = ts.plot.forest(table), table.tables[name]
    want = want.rename(columns={"conf_low": "low", "conf_high": "high"})
    same(plot.numbers, want)
    found = plot.results
    values = found[~found["statistic"].str.contains(" ci |^p$", regex=True)]["value"]
    np.testing.assert_allclose(values, want["estimate"])
    assert faults(plot._layout_of(7.2)) == []


def test_results_name_the_measure_the_method_and_the_reference():
    found = ts.plot.forest(survival()).results
    first = found[found["label"] == "All subjects"].set_index("statistic")
    assert [*first.index] == ["hazard ratio", "hazard ratio ci low",
                              "hazard ratio ci high", "p"]  # fmt: skip
    assert {*first["versus"]} == {"Placebo"} and {*first["group"]} == {"Drug"}
    assert "Wald" in first.loc["hazard ratio", "method"]
    assert first.loc["hazard ratio", "text"].count("(") == 1


# ---- rows and columns


def test_every_row_has_its_line_and_headings_are_bold():
    page = draw(overall="All patients", p="p", columns={"n": "Patients"})._layout_of(
        7.2
    )
    said = rows(page)
    assert ["All patients", "400", "0.71 (0.55, 0.92)", "0.009"] in said
    assert ["Women", "190", "0.65 (0.45, 0.94)", "0.020"] in said
    assert ["Europe", "330", "0.70 (0.50, 0.98)", "<0.001"] in said
    assert ["Asia", "70", "NE"] in said, "a row without an estimate keeps its place"
    assert ["Sex"] in said and ["Region"] in said
    by_text = {"".join(r.text for r in t.line): t for t in page.texts}
    assert by_text["Sex"].line[0] is not None and by_text["Sex"].font.bold
    assert by_text["All patients"].font.bold and not by_text["Women"].font.bold
    assert by_text["Women"].x > by_text["Sex"].x
    assert "Abbreviation: NE, not estimable." in texts(page, "footnote")


def test_a_mark_stands_beside_its_row():
    page = draw()._layout_of(7.2)
    (plot,) = page.plots
    middle = {"".join(r.text for r in t.line): t.y for t in page.texts}
    for m in (m for m in plot.marks if m.part == "points"):
        (y,) = plot.at(m.x, m.y)[1]
        assert y == pytest.approx(middle[m.group] + 2.9, abs=1.0), m.group


def test_text_columns_choose_order_rename_move_and_hide():
    plot = draw(p="p", columns="n")
    assert "p-value" in texts(plot._layout_of(7.2))
    head = " ".join(
        w for r in rows(plot.text_columns("estimate")._layout_of(7.2)) for w in r
    )
    assert "p-value" not in head and "190" not in head and "0.65 (0.45" in head
    women = rows(plot.text_columns("p", "estimate", "n")._layout_of(7.2))
    assert ["Women", "190", "0.020", "0.65 (0.45, 0.94)"] in women
    named = plot.text_columns({"estimate": "HR", "p": "P"})._layout_of(7.2)
    assert ["HR", "P"] in rows(named)

    def places(p):
        page = p._layout_of(7.2)
        at = {"".join(r.text for r in t.line): t.x for t in page.texts}
        return at["190"], at["0.65 (0.45, 0.94)"], page.plots[0]

    n, estimate, box = places(plot)
    assert n < box.left and estimate > box.left + box.wide
    n, estimate, box = places(plot.text_columns("n", loc="right"))
    assert n > box.left + box.wide
    assert plot.text_columns(visible=False)._layout_of(7.2).plots[0].wide > box.wide
    with pytest.raises(InputError, match=r"text_columns\(\): .*'nn'"):
        plot.text_columns("nn")


def test_columns_between_two_plots():
    two = pd.concat([ROWS.assign(end="Death"), ROWS.assign(end="Relapse", hr=NE)])
    two.loc[two["end"] == "Relapse", ["from", "to"]] = NE
    plot = draw(two, panels="end", columns="n").layout(columns=2)
    page = plot.text_columns("estimate", loc="center")._layout_of(7.2)
    one, other = page.plots
    at = [t.x for t in page.texts if "".join(r.text for r in t.line).startswith("0.65")]
    assert all(one.left + one.wide < x < other.left for x in at) and at
    assert faults(page) == []


def test_a_column_that_differs_between_panels_stands_at_each():
    """The old figure printed the first panel's values for all panels."""
    two = pd.concat([ROWS.assign(end="Death"), ROWS.assign(end="Relapse")])
    two["n"] = range(100, 110)
    page = draw(two, panels="end", columns="n")._layout_of(7.2)
    assert {"101", "106"} <= {*texts(page, "text_columns")}
    two["n"] = [*ROWS["n"], *ROWS["n"]]
    side = draw(two, panels="end", columns="n").layout(columns=2)
    assert texts(side._layout_of(7.2), "text_columns").count("190") == 1


# ---- the axis


def test_wide_ratios_have_ticks_that_double():
    wide = ROWS.assign(**{"from": 0.2, "to": 4.5})
    assert texts(draw(wide)._layout_of(7.2), "tick_labels") == [
        "0.25",
        "0.5",
        "1",
        "2",
        "4",
    ]


def test_ratios_have_a_log_axis_and_a_line_at_one():
    page = draw(favors=FAVORS)._layout_of(7.2)
    (plot,) = page.plots
    assert plot.x.scale(np.array([0.5, 1, 2])) == pytest.approx(
        2 * plot.x.scale(1) - plot.x.scale(np.array([2, 1, 0.5]))
    )
    assert {"0.6", "1"} <= {*texts(page, "tick_labels")}
    x = plot.left + float(plot.x.scale(1)) * plot.wide
    lines = [s for s in page.strokes if s.part == "reflines"]
    assert [(s.x, s.x2) for s in lines] == [(pytest.approx(x), pytest.approx(x))]
    said = {t.x: "".join(r.text for r in t.line) for t in page.texts}
    (left,) = [k for k, v in said.items() if "Drug better" in v]
    (right,) = [k for k, v in said.items() if "Placebo better" in v]
    assert left < x < right


def test_differences_have_a_line_at_zero():
    data = ROWS.assign(
        hr=ROWS["hr"] - 1, **{"from": ROWS["from"] - 1, "to": ROWS["to"] - 1}
    )
    page = draw(data, measure="Mean difference")._layout_of(7.2)
    assert "0.0" in texts(page, "tick_labels")
    (plot,) = page.plots
    assert plot.x.scale(-0.2) + plot.x.scale(0.2) == pytest.approx(2 * plot.x.scale(0))
    with pytest.raises(InputError, match="line=0"):
        draw(data)
    assert draw(data, line=0).numbers["estimate"].min() < 0


def test_an_interval_beyond_the_axis_ends_in_an_arrow_and_is_never_lost():
    plot = draw(ROWS).x_axis(limits=(0.6, 0.9))
    page = plot._layout_of(7.2)
    (box,) = page.plots
    ways = sorted((m.group, way) for m, _, _, way in box.arrows)
    assert ways == [
        ("All patients", -1), ("All patients", 1), ("Europe", -1), ("Europe", 1),
        ("Men", -1), ("Men", 1), ("Women", -1), ("Women", 1),
    ]  # fmt: skip
    assert any("Arrow = " in v for v in page.notes)
    far = ROWS.assign(hr=[0.71, 5, 0.78, 0.7, NE], **{
        "from": [0.55, 4, 0.55, 0.5, NE], "to": [0.92, 6, 1.1, 0.98, NE]})  # fmt: skip
    box = draw(far).x_axis(limits=(0.4, 2))._layout_of(7.2).plots[0]
    assert [(m.group, way) for m, _, _, way in box.arrows] == [("Women", 1)]
    assert not draw()._layout_of(7.2).plots[0].arrows


def test_an_infinite_limit_is_an_arrow_too():
    data = ROWS.assign(to=[np.inf, 0.94, 1.1, 0.98, NE])
    page = draw(data)._layout_of(7.2)
    assert [m.group for m, *_ in page.plots[0].arrows] == ["All patients"]
    assert "0.71 (0.55, \N{INFINITY})" in texts(page)


def test_a_weight_makes_the_squares_larger_and_says_so():
    plot = draw(weight="n", overall="All patients")
    size = {m.group: m.own["markersize"] for m in marks(plot, "points")}
    assert size["Women"] < size["Men"] < size["Europe"]
    shape = {m.group: m.own["marker"] for m in marks(plot, "points")}
    assert shape["All patients"] == "D" and shape["Men"] == "s"
    note = "The size of the symbols increases with the value of n."
    assert note in plot._layout_of().notes
    assert note not in plot.points(markersize=5)._layout_of().notes
    # Without a row for all patients there are only squares.
    plain = draw(weight="n")
    squares = note.replace("symbols", "squares")
    assert squares in plain._layout_of().notes
    round_ = plain.points(marker="circle")._layout_of().notes
    assert note.replace("symbols", "circles") in round_
    assert note not in draw()._layout_of().notes


# ---- words


def test_words_of_a_frame():
    plot = draw(decimals=1, confidence=0.9, columns=["n"], labels={"n": "Patients"})
    page = plot._layout_of(7.2)
    said = texts(page)
    assert {"(90% CI)", "Patients", "0.7 (0.5, 0.9)"} <= {*said}
    alone = draw(where={"part": "Sex"})
    assert [*alone.numbers["label"]] == ["Women", "Men"]
    short = ROWS.rename(columns={"name": "label", "hr": "estimate", "from": "conf_low",
                                 "to": "conf_high"})  # fmt: skip
    assert len(ts.plot.forest(short).numbers) == 5


def test_a_decimal_comma_is_put_in_once():
    table = survival(interaction=True)  # "0,985" would be read as 985
    plain = texts(ts.plot.forest(table)._layout_of(7.2))
    comma = texts(ts.plot.forest(table.texts(decimal_mark=","))._layout_of(7.2))
    asked = texts(ts.plot.forest(table).texts(decimal_mark=",")._layout_of(7.2))
    assert comma == asked != plain
    assert not [t for t in comma if re.search(r"\d\.\d", t)]
    data = ROWS.assign(dose=["v1.2", "2.5 mg", "1.5", "", ""])
    said = texts(draw(data, columns="dose", p="p", confidence=0.975)
                 .texts(decimal_mark=",")._layout_of(7.2))  # fmt: skip
    assert {"v1.2", "2.5 mg", "1,5", "0,020", "<0,001", "(97,5% CI)",
            "0,65 (0,45; 0,94)"} <= {*said}  # fmt: skip


def test_the_words_that_a_table_passes_on():
    plot = ts.plot.forest(survival(), favors=FAVORS, measure="HR", line=1)
    assert {"HR"} <= {t.split(" (")[0] for t in texts(plot._layout_of(7.2))}
    for word in ({"label": "sex"}, {"where": {"sex": "Men"}}, {"panels": "sex"}):
        with pytest.raises(InputError, match="knows its rows and columns already"):
            ts.plot.forest(survival(), **word)
    with pytest.raises(InputError, match=r"\.compare\(\.\.\., confidence=0\.9\)"):
        ts.plot.forest(survival(), confidence=0.9)
    with pytest.raises(InputError, match=r"\.precision\(ratio="):
        ts.plot.forest(survival(), decimals=3)
    with pytest.raises(InputError, match="no estimate with an interval"):
        ts.plot.forest(ts.summary(PEOPLE, "x", by="arm"))


@pytest.mark.parametrize(
    ("more", "message"),
    [
        ({"label": None}, "name the column with label="),
        ({"estimate": "hrr"}, "'hr'"),
        ({"favors": "Drug"}, "favors=: write two texts"),
        ({"overall": "All"}, "overall=: no row has the name 'All'"),
        ({"heading": None, "data": pd.concat([ROWS, ROWS])}, "two rows 'All patients'"),
        ({"data": ROWS.iloc[[1, 3, 2]]}, "Sort the data by part first"),
        ({"data": ROWS.assign(hr=2)}, "does not lie between its limits"),
        ({"weight": "n", "data": ROWS.assign(n=-1)}, "an amount is negative"),
        ({"data": 3}, "one row for each estimate"),
    ],
)
def test_errors_say_what_to_write(more, message):
    with pytest.raises(InputError, match=message):
        draw(**more)


# ---- room


@pytest.mark.parametrize("fontsize", SIZES)
@pytest.mark.parametrize("width", WIDTHS)
def test_the_usual_figure_fits(width, fontsize):
    plot = draw(overall="All patients", p="p", columns={"n": "Patients"}, favors=FAVORS)
    plot = plot.font(fontsize=fontsize).layout(width=width)
    if (width == 3.5 and fontsize > 5) or (width, fontsize) == (4.7, 12):
        try:
            page = plot._layout_of()
        except InputError as error:
            assert "layout(width=" in str(error)
            return
    else:
        page = plot._layout_of()
    assert faults(page) == [] and len(marks(plot, "points")) == 4


def test_the_size_in_an_error_is_the_least_that_does():
    many = pd.concat([ROWS.assign(part=f"Part {i}") for i in range(8)])
    plot = draw(many).layout(width=7.2, height=3)
    with pytest.raises(InputError) as error:
        plot._layout_of()
    said = float(re.search(r"height=([\d.]+)", str(error.value))[1])
    assert faults(plot.layout(height=said)._layout_of()) == []
    with pytest.raises(InputError):
        plot.layout(height=said - 0.2)._layout_of()


def test_a_given_height_must_hold_all_rows():
    many = pd.concat([ROWS.assign(part=f"Part {i}") for i in range(8)])
    with pytest.raises(InputError, match=r"height="):
        draw(many).layout(width=7.2, height=3)._layout_of()


@pytest.mark.parametrize("part", range(4))
def test_random_forest_plots_have_whole_texts(part):
    found = [faults_of(random_forest, s) for s in range(1000 * part, 1000 * part + 20)]
    assert [f for _, bad in found for f in bad] == []
    assert sum(whole for whole, _ in found) >= 8
