"""Forest plots of tables: each square is where the data say, and all fits the paper."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary.plot._report import Drawing

R = np.random.default_rng(3)
N = 200
DATA = pd.DataFrame(
    {
        "id": range(N),
        "arm": R.choice(["Drug", "Placebo"], N),
        "x": R.normal(60, 9, N).round(1),
        "c": R.choice(["Yes", "No"], N),
        "time": R.exponential(10, N).round(1) + 0.1,
        "e": R.integers(0, 2, N),
    }
)
STUDY = ts.subject_data(DATA, id="id", by="arm")


def seen(plot):
    """By row: the estimate and both limits, read back from their places in the plot."""
    out: dict[str, list[float]] = {}
    for m in plot._layout_of().plots[0].marks:
        if m.part == "points":
            out.setdefault(m.group, [0, 0, 0])[0] = float(m.x[0])
        if m.part == "error_bars":
            out.setdefault(m.group, [0, 0, 0])[1:] = float(m.x[0]), float(m.x2[0])
    return out


# ---- the numbers of the data


def test_hazard_ratios_in_subgroups_are_those_of_their_subjects():
    table = STUDY.table(subgroups="c").add_survival(
        time="time", time_unit="months", event={"e": 1}
    )
    plot = ts.plot.forest(
        table.add_comparison("hazard ratio (ci)", reference="Placebo")
    )
    note = "The size of the symbols increases with the number of subjects."
    assert note in plot.notes
    marks = seen(plot)
    for name, own in {"All subjects": DATA, **dict([*DATA.groupby("c")])}.items():
        alone = ts.stat.cox(
            own["time"], own["e"] == 1, {"drug": (own["arm"] == "Drug").astype(float)}
        ).ratios[0]
        want = [alone.estimate, alone.conf_low, alone.conf_high]
        assert marks[name] == pytest.approx(want, rel=1e-6)
    assert faults(plot._layout_of()) == []


def test_risk_ratios_of_events_are_those_of_the_subjects_with_them():
    subject = R.integers(0, N, 300)
    events = pd.DataFrame({"id": subject, "term": R.choice(["Rash", "Ache"], 300)})
    table = STUDY.table(events).add_count("term")
    plot = ts.plot.forest(table.add_comparison("risk ratio (ci)", reference="Placebo"))
    size = DATA["arm"].value_counts()
    arms = events.merge(DATA[["id", "arm"]], on="id")
    for term, own in arms.groupby("term"):
        share = own.groupby("arm")["id"].nunique() / size
        assert seen(plot)[term][0] == pytest.approx(share["Drug"] / share["Placebo"])


def test_every_odds_ratio_of_a_model_with_an_interaction_is_drawn():
    said: dict[str, Any] = {"event": {"e": 1}, "classes": ["c", "arm"]}
    said["reference"] = {"c": "No", "arm": "Placebo"}
    table = ts.table(DATA, id="id").add_model("logistic", predictors="c*arm", **said)
    n = table.numbers
    want = n[n["statistic"] == "odds ratio"]["value"]
    assert len(want) >= 2
    assert [*ts.plot.forest(table).numbers["estimate"]] == [*want]


def test_own_texts_of_a_table_keep_their_points():
    table = ts.table(DATA, id="id").add_model(
        "logistic", event={"e": 1}, predictors=["x"]
    )
    plot = ts.plot.forest(table.replace_text({"x": "Weight (v1.2)"}))
    for one in (plot, plot.formats(decimal_mark=",")):
        assert "Weight (v1.2)" in texts(one._layout_of())


# ---- on paper


@pytest.mark.parametrize("zoom", [0.9, 0.7])
def test_many_rows_can_be_read_in_a_report_that_is_smaller(zoom):
    """The page of a report is lower than the figure: letters do not get smaller."""
    rows = pd.DataFrame({"name": [f"Subgroup number {i}" for i in range(26)]})
    rows["hr"] = R.uniform(0.4, 1.6, 26)
    rows["conf_low"], rows["conf_high"] = rows["hr"] * 0.6, rows["hr"] * 1.7
    plot = ts.plot.forest(
        rows, label="name", estimate="hr", conf_low="conf_low", conf_high="conf_high",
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
    plot = ts.plot.forest(two, row_groups="part", panels="end")
    assert len(plot.numbers) == 6 and len(plot._layout_of().plots) == 2
