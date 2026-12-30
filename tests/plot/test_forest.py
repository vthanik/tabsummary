"""Forest plot: squares and lines against the rows they stand in."""

from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl
import pytest
from pilot import pilot
from reading import check_readable, drawn, words

import tabsummary as ts
from tabsummary import InputError

ROWS = pd.DataFrame(
    {
        "part": ["", "Sex", "Sex", "Region", "Region", "Region"],
        "row": ["All subjects", "Women", "Men", "Americas", "Asia", "Europe"],
        "hr": [0.53, 0.48, 0.58, 0.44, 0.64, None],
        "low": [0.37, 0.29, 0.34, 0.21, 0.31, None],
        "high": [0.76, 0.79, 0.98, 0.93, 1.32, None],
        "n": [240, 128, 112, 57, 69, 114],
        "p": ["<0.001", "0.003", "0.04", "0.03", "0.22", None],
    }
)
NAMES = {"label": "row", "estimate": "hr", "low": "low", "high": "high"}


def draw(data=ROWS, **more):
    more = {"measure": "Hazard ratio", **NAMES, **more}
    return ts.plot.forest(data, **more)


def height(t):
    box = t.get_window_extent()
    return (box.y0 + box.y1) / 2


def found(plot, number=0):
    """By the name beside it: estimate, start and end of the line, from the artists."""
    page = plot.pages[0]
    drawn(page)
    ax = page.axes[number]
    names = {height(t): t.get_text() for t in page.axes[0].texts if t.get_text()}
    left = min(t.get_window_extent().x0 for t in page.axes[0].texts)
    names = {
        height(t): t.get_text()
        for t in page.axes[0].texts
        if t.get_text() and t.get_window_extent().x0 < left + 30
    }
    out: dict[str, list[float]] = {}
    for line in ax.lines:
        x, y = line.get_data()
        if line.get_transform() is not ax.transData and len(set(y)) != 1:
            continue
        at = ax.transData.transform((ax.get_xlim()[0], y[0]))[1]
        near = min(names, key=lambda v: abs(v - at))
        if abs(near - at) > 4:
            continue
        kind = "line" if len(x) == 2 else line.get_marker()
        out.setdefault(names[near], []).append((kind, *map(float, x)))
    return out


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_each_row_draws_its_own_numbers(engine):
    plot = draw(ROWS if engine == "pandas" else pl.from_pandas(ROWS))
    marks = found(plot)
    for _, r in ROWS.iterrows():
        if np.isnan(r["hr"]):
            assert r["row"] not in marks
        else:
            assert set(marks[r["row"]]) == {("line", r["low"], r["high"]),
                                            ("s", r["hr"])}  # fmt: skip
    check_readable(plot)


def test_texts_stand_in_the_row_of_the_square():
    plot = draw(heading="part", left_columns={"n": "Subjects"},
                right_columns={"p": "p-value"}, weight="n")  # fmt: skip
    drawn(plot.pages[0])
    texts = {t.get_text(): height(t) for t in plot.axes.texts}
    ax = plot.axes
    for _, r in ROWS.dropna().iterrows():
        text = f"{r['hr']:.2f} ({r['low']:.2f}, {r['high']:.2f})"
        assert texts[text] == pytest.approx(texts[r["row"]], abs=2)
        assert texts[r["p"]] == pytest.approx(texts[r["row"]], abs=2)
        assert texts[str(r["n"])] == pytest.approx(texts[r["row"]], abs=2)
        (y,) = {x.get_ydata()[0] for x in ax.lines if [*x.get_xdata()] == [r["hr"]]}
        assert ax.transData.transform((1, y))[1] == pytest.approx(
            texts[r["row"]], abs=2
        )
    assert texts["NE"] == pytest.approx(texts["Europe"], abs=2)
    assert {"Sex", "Region", "Subjects", "p-value"} <= set(texts)
    check_readable(plot)


def test_area_follows_the_weight():
    plot = draw(weight="n")
    size = {x.get_xdata()[0]: x.get_markersize() for x in plot.axes.lines
            if x.get_marker() == "s"}  # fmt: skip
    order = ROWS.dropna().sort_values("n")["hr"]
    assert list(size[v] for v in order) == sorted(size.values())
    assert len(set(size.values())) == 5
    assert "The size of the squares increases with the value of n." in plot.notes


def test_overall_is_a_small_diamond_on_a_line_like_the_other_rows():
    """A diamond as wide as the interval looked stretched beside the squares."""
    plot = draw(overall="All subjects", weight="n")
    assert not [p for p in plot.axes.patches if len(p.get_xy()) in (4, 5)]
    marks = found(plot)
    assert set(marks["All subjects"]) == {("line", 0.37, 0.76), ("D", 0.53)}
    size = {x.get_marker(): x.get_markersize() for x in plot.axes.lines}
    assert size["D"] < 8  # Its corners stand out, so it is a little smaller.
    with pytest.raises(InputError, match="no row has the name 'All'"):
        draw(overall="All")


def test_arrows_where_the_axis_ends():
    plot = draw(x_axis={"min": 0.25, "max": 1})
    marks = found(plot)
    assert set(marks["Asia"]) == {("line", 0.31, 1.0), (">", 1.0), ("s", 0.64)}
    assert set(marks["Americas"]) == {("line", 0.25, 0.93), ("<", 0.25), ("s", 0.44)}
    assert "Arrow = interval extends beyond the axis range." in plot.notes
    assert "0.64 (0.31, 1.32)" in words(plot.pages[0])
    gone = draw(x_axis={"min": 0.5, "max": 1})
    assert "Not shown: 2 estimates outside the axis range." in gone.notes


def test_infinite_limit():
    plot = draw(ROWS.assign(high=[0.76, np.inf, 0.98, 0.93, 1.32, None]))
    kinds = {m[0] for m in found(plot)["Women"]}
    assert kinds == {"line", ">", "s"}
    assert "0.48 (0.29, \N{INFINITY})" in words(plot.pages[0])


def test_ratios_on_a_log_axis_and_differences_not():
    ratio = draw()
    assert ratio.axes.get_xscale() == "log"
    change = ROWS.assign(hr=-ROWS["hr"], low=-ROWS["high"], high=-ROWS["low"])
    plot = draw(change, measure="Difference")
    assert plot.axes.get_xscale() == "linear"
    assert plot.axes.get_xlim()[1] >= 0
    with pytest.raises(InputError, match="write line=0"):
        draw(change)


def test_favors_stand_left_and_right_of_the_line():
    plot = draw(favors=("Drug", "Placebo"))
    drawn(plot.pages[0])
    at = plot.axes.transData.transform((1, 0))[0]
    box = {t.get_text(): t.get_window_extent() for t in plot.axes.texts}
    assert box["\N{LEFTWARDS ARROW} Favors Drug"].x1 < at
    assert box["Favors Placebo \N{RIGHTWARDS ARROW}"].x0 > at
    check_readable(plot)


def test_panels_of_a_table():
    two = pd.concat([ROWS.assign(who="A"), ROWS.assign(who="B", hr=ROWS["hr"] + 0.05)])
    plot = draw(two, panels="who")
    assert len(plot.pages[0].axes) == 2
    assert ("s", pytest.approx(0.63)) in found(plot, 1)["Men"]
    assert ("s", 0.58) in found(plot, 0)["Men"]
    check_readable(plot)
    with pytest.raises(InputError, match="two rows"):
        draw(two)


def test_wrong_numbers():
    with pytest.raises(InputError, match="does not lie between"):
        draw(ROWS.assign(low=0.9, high=1.0))
    with pytest.raises(InputError, match="name the column with label="):
        ts.plot.forest(ROWS[["hr"]])
    with pytest.raises(InputError, match="is negative"):
        draw(ROWS.assign(n=-1), weight="n")


def test_little_data():
    check_readable(draw(ROWS.head(1)))
    check_readable(draw(ROWS.head(0)))
    check_readable(draw(ROWS.tail(1)))
    long = ROWS.assign(row=[f"A very long name of a part of the study {i} " * 2
                            for i in range(6)])  # fmt: skip
    check_readable(draw(long))


# ---- from tables

A = {"time": "AVAL", "event": {"CNSR": 0}, "by": "TRTA", "id": "USUBJID"}


def test_subgroups_draw_the_numbers_of_the_table():
    data = pilot("adtte")
    table = ts.survival(data, **A).compare("Placebo").subgroups(["SEX", "AGEGR1"])
    plot = table.plot()
    want = pd.DataFrame(table._board.tables["subgroups"]["rows"])
    assert "Subgroup" in words(plot.pages[0])
    assert (
        "The size of the squares increases with the number of subjects." in plot.notes
    )
    assert len(plot.pages[0].axes) == want["group"].nunique() == 2
    for i, (_, own) in enumerate(want.groupby("group", sort=False)):
        marks = found(plot, i)
        for _, r in own.iterrows():
            shapes = marks.get(r["label"], [])
            if r["column"] and r["estimate"] == r["estimate"]:
                assert ("s", r["estimate"]) in shapes
                inside = [m for m in shapes if m[0] == "line"]
                assert inside == [("line", r["conf_low"], r["conf_high"])]
    # One of them again, from the subjects of this row alone.
    women = data[(data["SEX"] == "F") & data["TRTA"].isin(["Placebo",
                 "Xanomeline High Dose"])]  # fmt: skip
    alone = ts.stat.cox(
        women["AVAL"], women["CNSR"] == 0,
        {"drug": (women["TRTA"] != "Placebo").astype(float)},
    ).ratios[0]  # fmt: skip
    ((_, estimate),) = [m for m in found(plot, 1)["F"] if m[0] == "s"]
    ((_, low, high),) = [m for m in found(plot, 1)["F"] if m[0] == "line"]
    assert [estimate, low, high] == pytest.approx(
        [alone.estimate, alone.conf_low, alone.conf_high], rel=1e-6
    )
    check_readable(plot)


def test_model_with_a_decimal_comma():
    data = pilot("adtte")
    table = ts.model(
        data, kind="cox", time="AVAL", event={"CNSR": 0}, predictors=["SEX", "AGE"]
    )
    plot = table.plot(decimal_mark=",")
    assert (plot.numbers["low"] < plot.numbers["estimate"]).sum() >= 2
    shown = [
        w for w in words(plot.pages[0]) if "(" in w and any(c.isdigit() for c in w)
    ]
    assert any("," in w for w in shown)
    assert not any("." in w for w in shown if "CI" not in w and w[0].isdigit())
    check_readable(plot)


def test_every_estimate_of_a_model_is_drawn():
    data = pilot("adsl").assign(old=lambda d: (d["AGE"] >= 75).astype(int))
    said = {"kind": "logistic", "event": {"old": 1}}
    table = ts.model(data, **said, predictors=["SEX", "HEIGHTBL"], alone=True)
    drawn = table.plot().numbers
    assert [*drawn["panel"]] == ["Alone", "Alone", "Together", "Together"]
    for panel, name in [("Alone", "alone"), ("Together", "odds ratios")]:
        ours = drawn[drawn["panel"] == panel]["estimate"]
        assert [*ours] == pytest.approx([*table.tables[name]["estimate"]])
    crossed = ts.model(data, **said, predictors=["SEX*TRT01A"])
    assert len(crossed.plot().numbers) == len(crossed.tables["odds ratios"])


def test_risk_ratios_of_counts():
    people, events = pilot("adsl"), pilot("adae")
    people = people[people["TRT01A"] != "Xanomeline Low Dose"]
    events = events[events["USUBJID"].isin(people["USUBJID"])]
    study = ts.subject_data(people, id="USUBJID", by="TRT01A")
    table = study.counts(events, {"AEBODSYS": "Class"}).compare(
        "Placebo", measure="risk ratio (ci)"
    )
    rows = table.plot().numbers.set_index("label")
    n = people["TRT01A"].value_counts()
    arm = events.merge(people[["USUBJID", "TRT01A"]], on="USUBJID")
    skin = next(v for v in events["AEBODSYS"].unique() if v.startswith("SKIN"))
    who = arm[arm["AEBODSYS"] == skin].groupby("TRT01A")["USUBJID"].nunique()
    share = who / n
    label = next(v for v in rows.index if v.casefold() == skin.casefold())
    assert rows.loc[label, "estimate"] == pytest.approx(
        share["Xanomeline High Dose"] / share["Placebo"]
    )


def test_means_and_percentages_do_not_mix():
    data = pilot("adsl")
    table = ts.summary(data, ["AGE", "SEX"], by="TRT01A").compare("Placebo")
    with pytest.raises(InputError, match=r"\.compare\(of="):
        table.plot()
    with pytest.raises(InputError, match="no estimate"):
        ts.summary(data, ["AGE"], by="TRT01A").plot()


def test_the_note_on_the_weight_can_be_read():
    note = "The size of the squares increases with the value of Subjects."
    assert note in draw(weight="n", labels={"n": "Subjects"}).notes


def test_words_that_a_finished_table_does_not_need():
    data = pilot("adtte")
    table = ts.survival(data, **A).compare("Placebo").subgroups(["SEX"])
    for more, says in [
        ({"left_columns": {"nothing": "X"}}, "left_columns= is for a table of numbers"),
        ({"right_columns": ["p"]}, "right_columns= is for a table of numbers"),
        ({"overall": "Nobody"}, "overall= is for a table of numbers"),
        ({"labels": {"SEX": "Sex"}}, "labels= is for a table of numbers"),
        ({"confidence": 0.9}, r"confidence=.*\.compare\(\.\.\., confidence=0\.9\)"),
        ({"decimals": 3}, r"decimals=.*\.precision\("),
    ]:
        with pytest.raises(InputError, match=says):
            table.plot(**more)


def test_the_parts_of_a_table_have_short_names():
    rng = np.random.default_rng(5)
    data = pd.DataFrame(
        {
            "id": np.repeat(range(40), 2), "arm": np.repeat(["A", "B"] * 20, 2),
            "visit": ["Week 8", "Week 16"] * 40, "score": rng.normal(20, 4, 80),
            "pain": rng.normal(5, 2, 80),
        }
    )  # fmt: skip
    said = {"by": "arm", "within": "visit", "levels": {"visit": ["Week 8", "Week 16"]}}
    one = ts.summary(data, ["score"], **said).stats("mean (sd)").compare("A").plot()
    assert [*one.numbers["label"]] == ["Week 8", "Week 16"]
    assert not any("=" in w for w in words(one.pages[0]))
    names = {"score": "Score", "pain": "Pain"}
    table = ts.summary(data, names, **said).stats("mean (sd)").compare("A")
    both = table.plot().numbers
    assert [*zip(both["heading"], both["label"], strict=True)] == [
        ("Score", "Week 8"), ("Score", "Week 16"),
        ("Pain", "Week 8"), ("Pain", "Week 16"),
    ]  # fmt: skip
    want = table.tables["comparisons"]
    for i, (column, visit) in enumerate(
        (c, v) for c in names for v in ("Week 8", "Week 16")
    ):
        own = want[(want["column"] == column) & want["within"].str.contains(visit)]
        own = own[own["within"].str.endswith(visit)]
        assert both["estimate"][i] == own["estimate"].item()


def test_rows_of_a_heading_stand_together():
    apart = ROWS.iloc[[0, 1, 3, 2, 4, 5]]
    with pytest.raises(InputError, match=r"'Sex' are not .* Sort the data by part"):
        draw(apart, heading="part")
    plot = draw(apart.sort_values("part", kind="stable"), heading="part")
    assert plot.numbers["heading"].to_list() == ["", *["Region"] * 3, *["Sex"] * 2]
    # The rows of a second panel come after all rows of the first one.
    two = pd.concat([ROWS.assign(who="A"), ROWS.assign(who="B")])
    assert len(draw(two, heading="part", panels="who").numbers) == 2 * len(ROWS)
