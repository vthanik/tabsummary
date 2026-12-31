"""Forest plots of tables: each square is a number of the table, in the row it names."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts
from pilot import pilot

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._report import Drawing

A: dict[str, Any] = {
    "time": "AVAL",
    "event": {"CNSR": 0},
    "by": "TRTA",
    "id": "USUBJID",
}
R = np.random.default_rng(3)
N = 200
DATA = pd.DataFrame(
    {
        "arm": R.choice(["Drug", "Placebo"], N),
        "x": R.normal(60, 9, N).round(1),
        "c": R.choice(["Yes", "No"], N),
        "time": R.exponential(10, N).round(1),
        "e": R.integers(0, 2, N),
    }
)
MODEL: dict[str, Any] = {
    "kind": "logistic", "event": {"e": 1}, "predictors": ["x", "c"],
}  # fmt: skip
POINT = re.compile(r"\d\.\d")


def seen(plot, number=0):
    """By row: the estimate and both limits, read back from their places in the plot."""
    page = plot._layout_of()
    box = page.plots[number]
    out: dict[str, dict[str, tuple[float, ...]]] = {}
    for m in box.marks:
        if m.part == "points":
            out.setdefault(m.group, {})["estimate"] = (float(m.x[0]),)
        if m.part == "intervals":
            out.setdefault(m.group, {})["limits"] = (float(m.x[0]), float(m.x2[0]))
    return out


# ---- the numbers of the table


def test_subgroups_draw_the_numbers_of_the_table():
    data = pilot("adtte")
    table = ts.survival(data, **A).compare("Placebo").subgroups(["SEX", "AGEGR1"])
    plot = table.plot()
    want = table.tables["subgroups"]
    assert "Subgroup" in texts(plot._layout_of())
    assert "The size of the symbols increases with the number of subjects." in (
        plot.notes
    )
    assert len(plot._layout_of().plots) == want["group"].nunique() == 2
    for i, (_, own) in enumerate(want.groupby("group", sort=False)):
        marks = seen(plot, i)
        rows = own[(own["column"] != "") & own["estimate"].notna()]
        assert len(rows) >= 5
        for _, r in rows.iterrows():
            assert marks[r["label"]] == {
                "estimate": (r["estimate"],),
                "limits": (r["conf_low"], r["conf_high"]),
            }
    # One of them again, from the subjects of this row alone.
    women = data[(data["SEX"] == "F") & data["TRTA"].isin(["Placebo",
                 "Xanomeline High Dose"])]  # fmt: skip
    alone = ts.stat.cox(
        women["AVAL"], women["CNSR"] == 0,
        {"drug": (women["TRTA"] != "Placebo").astype(float)},
    ).ratios[0]  # fmt: skip
    found = seen(plot, 1)["F"]
    assert [*found["estimate"], *found["limits"]] == pytest.approx(
        [alone.estimate, alone.conf_low, alone.conf_high], rel=1e-6
    )
    assert faults(plot._layout_of()) == []


def test_every_estimate_of_a_model_is_drawn():
    data = pilot("adsl").assign(old=lambda d: (d["AGE"] >= 75).astype(int))
    said: dict[str, Any] = {"kind": "logistic", "event": {"old": 1}}
    table = ts.model(data, **said, predictors=["SEX", "HEIGHTBL"], alone=True)
    drawn = table.plot().numbers
    assert [*drawn["panel"]] == ["Alone", "Alone", "Together", "Together"]
    for panel, name in [("Alone", "alone"), ("Together", "odds ratios")]:
        ours = drawn[drawn["panel"] == panel]["estimate"]
        assert [*ours] == pytest.approx([*table.tables[name]["estimate"]])
    crossed = ts.model(data, **said, predictors=["SEX*TRT01A"])
    assert len(crossed.plot().numbers) == len(crossed.tables["odds ratios"])


@pytest.mark.parametrize("kind", ["one comparison", "levels"])
def test_a_comparison_draws_its_table(kind):
    columns = {"one comparison": ["x", "time"], "levels": ["c"]}[kind]
    table = ts.summary(DATA, columns, by="arm").compare("Placebo", "difference")
    drawn, want = table.plot().numbers, table.tables["comparisons"]
    for word, name in [("estimate",) * 2, ("low", "conf_low"), ("high", "conf_high")]:
        np.testing.assert_allclose(drawn[word], want[name], rtol=1e-12)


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


# ---- the names of the rows


def test_the_parts_of_a_table_have_short_names():
    rng = np.random.default_rng(5)
    data = pd.DataFrame(
        {
            "id": np.repeat(range(40), 2), "arm": np.repeat(["A", "B"] * 20, 2),
            "visit": ["Week 8", "Week 16"] * 40, "score": rng.normal(20, 4, 80),
            "pain": rng.normal(5, 2, 80),
        }
    )  # fmt: skip
    said: dict[str, Any] = {
        "by": "arm", "within": "visit", "levels": {"visit": ["Week 8", "Week 16"]},
    }  # fmt: skip
    one = ts.summary(data, ["score"], **said).stats("mean (sd)").compare("A").plot()
    assert [*one.numbers["label"]] == ["Week 8", "Week 16"]
    assert [w for w in texts(one._layout_of(), "text_columns") if "=" in w] == []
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
        own = want[(want["column"] == column) & want["within"].str.endswith(visit)]
        assert both["estimate"][i] == own["estimate"].item()


def test_the_rows_are_named_as_in_a_table_over_time():
    people = pd.DataFrame(
        {"id": range(8), "arm": ["A", "B"] * 4, "x": [1.0, 3, 2, 5, 3, 4, 4, 8]}
    )
    visits = pd.concat([people.assign(hour=h, y=people.x + h) for h in (1, 2)])
    said: dict[str, Any] = {"id": "id", "by": "arm", "time": "hour"}
    table = ts.over_time(visits, "y", labels={"hour": "Time (h)"}, **said)
    plot = table.stats("mean").compare("A").plot()
    assert plot.numbers["label"].tolist() == ["1", "2"]
    assert "Time (h)" in texts(plot._layout_of(), "text_columns")

    both = pd.concat([visits.assign(test=t) for t in ("K, serum", "Na")])
    table = ts.over_time(both, "y", within={"test": "Test"}, **said)
    plot = table.stats("mean").compare("A").plot()
    want = ["K, serum, 1", "K, serum, 2", "Na, 1", "Na, 2"]
    assert plot.numbers["label"].tolist() == want
    assert "Test, hour" in texts(plot._layout_of(), "text_columns")


# ---- a decimal comma


def comma(table):
    return table.texts(decimal_mark=",")


def printed(figure):
    return texts(figure._layout_of())


def tables():
    subgroups = (
        ts.summary(DATA, ["x"], by="arm")
        .stats("mean (sd)")
        .precision(mean=".3f", sd=".3f")
        .compare("Placebo", "difference (ci)")
        .subgroups(["c"])
    )
    survival = ts.survival(DATA, time="time", event={"e": 1}, by="arm")
    return {
        "model": ts.model(DATA, **MODEL),
        "subgroups": subgroups,
        "comparison": ts.summary(DATA, "x", by="arm").compare("Placebo", "difference"),
        "survival": survival.compare("Placebo").p_values(),
        "survival in subgroups": survival.compare("Placebo").subgroups(["c"]),
    }


@pytest.mark.parametrize("name", [*tables()])
def test_a_figure_of_a_table_converts_its_numbers_once(name):
    table = tables()[name]
    plain, made = printed(table.plot()), printed(comma(table).plot())
    assert any(POINT.search(t) for t in plain)
    assert not [t for t in made if POINT.search(t)]
    assert made == printed(comma(table.plot()))


@pytest.mark.parametrize("name", [*tables()])
def test_the_mark_of_the_figure_wins(name):
    table = tables()[name]
    point = comma(table).plot().texts(decimal_mark=".")
    assert printed(point) == printed(table.plot())


def test_own_texts_of_a_table_stay_in_a_figure_with_a_point():
    table = ts.model(DATA, **MODEL).texts({"x": "Weight (v1.2)"}, decimal_mark=",")
    assert "Weight (v1.2)" in printed(table.plot())
    assert "Weight (v1.2)" in printed(table.plot().texts(decimal_mark="."))


def test_the_p_value_of_a_model_in_its_figure():
    table = comma(ts.model(DATA, **MODEL))
    assert table.cell("x", "p") in printed(table.plot())


# ---- on paper


@pytest.mark.parametrize("zoom", [0.9, 0.7])
def test_many_rows_can_be_read_in_a_report_that_is_smaller(zoom):
    """The page of a report is lower than the figure: letters do not get smaller."""
    rows = pd.DataFrame({"name": [f"Subgroup number {i}" for i in range(26)]})
    rows["hr"] = R.uniform(0.4, 1.6, 26)
    rows["low"], rows["high"] = rows["hr"] * 0.6, rows["hr"] * 1.7
    plot = ts.plot.forest(
        rows, label="name", estimate="hr", low="low", high="high",
        measure="Hazard ratio", favors=("Drug better", "Placebo better"),
    )  # fmt: skip
    drawing = Drawing(plot)
    wide, high = drawing.fit(7.2, 20)
    page = drawing._page(wide, max(zoom * high, drawing.least(wide)[1]))
    assert faults(page) == []
    assert min(t.font.size for t in page.texts) >= 6.5
    assert sum("Subgroup" in t for t in texts(page)) == 26


def test_little_data():
    data = pd.DataFrame({
        "label": ["All", "Women", "Unknown"], "estimate": [0.5, 0.48, None],
        "conf_low": [0.4, 0.3, None], "conf_high": [0.7, 0.8, None],
    })  # fmt: skip
    long = data.assign(label=[f"A very long name of a part of the study {i} " * 2
                              for i in range(3)])  # fmt: skip
    for one in (data.head(1), data.head(0), data.tail(1), long):
        assert faults(ts.plot.forest(one)._layout_of()) == []


def test_rows_of_two_panels_are_kept_with_their_heading():
    data = pd.DataFrame({
        "part": ["", "Sex", "Sex"], "label": ["All", "Women", "Men"],
        "estimate": [0.5, 0.48, 0.6], "conf_low": [0.4, 0.3, 0.5],
        "conf_high": [0.7, 0.8, 0.9],
    })  # fmt: skip
    two = pd.concat([data.assign(end="A"), data.assign(end="B")])
    plot = ts.plot.forest(two, heading="part", panels="end")
    assert len(plot.numbers) == 6 and len(plot._layout_of().plots) == 2
