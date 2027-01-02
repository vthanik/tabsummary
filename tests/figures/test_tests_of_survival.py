"""The p-values of ``survival()`` against those that SAS printed.

The expected numbers are in ``validation/expected/survival.csv``, each with its source.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts
from scipy.stats import chi2

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
EXPECTED = pd.read_csv(ROOT / "expected/survival.csv").set_index(["test", "element"])
METHADONE = pd.read_csv(ROOT / "data/methadone.csv").assign(
    dosage=lambda d: np.digitize(d["dose"], [50, 70.5]).astype(str)
)
VETERAN = pd.read_csv(ROOT / "data/veteran.csv")
TESTS = {"log-rank": "log-rank test", "wilcoxon": "Gehan-Breslow-Wilcoxon test",
         "tarone-ware": "Tarone-Ware test", "peto": "Peto-Peto test"}  # fmt: skip
ALL = "p-value, all groups"


def p_of(test, element, df):
    """The source prints chi-square with 4 decimals."""
    found = EXPECTED["value"][test, element]
    return pytest.approx(chi2.sf(float(found), df), rel=2e-3)


def curves(data, by, time="time", event="event", **more):
    return ts.plot.survival(data, time=time, event={event: 1}, by=by, **more)


def p_values(plot):
    return plot.results.query("statistic == 'p-value'")


@pytest.mark.parametrize("tests", [*TESTS])
def test_two_groups(tests):
    plot = curves(METHADONE, "clinic").add_comparison("p-value", tests=tests)
    assert [*p_values(plot)["value"]] == [p_of("methadone by clinic", tests, 1)]
    assert [n for n in plot.notes if n.startswith("p-value")] == [
        f"p-value: {TESTS[tests]}."
    ]


@pytest.mark.parametrize("tests", [*TESTS])
def test_all_groups_at_once_in_strata(tests):
    plot = curves(METHADONE, "dosage")
    plot = plot.add_comparison("p-value", tests=tests, strata="clinic")
    found = p_values(plot)
    want = p_of("methadone by dose, strata clinic", tests, 2)
    assert [*found["value"]] == [want] and [*found["group"]] == ["All"]
    assert f"p-value: {TESTS[tests]}, stratified by clinic." in plot.notes


@pytest.mark.parametrize("tests", ["log-rank", "wilcoxon"])
def test_four_groups_without_strata(tests):
    plot = curves(VETERAN, "cell").add_comparison("p-value", tests=tests)
    (p,) = p_values(plot)["value"]
    assert p == p_of("VALung", tests, 3)


# ---- one p-value of all groups in the figure


def test_the_p_value_of_all_groups_has_a_line_of_its_own():
    """As in a table: without ``reference=`` the test is of all groups at once."""
    plot = curves(METHADONE, "dosage").add_comparison("p-value")
    page = plot._layout_of()
    (text,) = p_values(plot)["text"]
    assert f"{ALL}: {text}" in texts(page) and faults(page) == []
    assert "p-value: log-rank test." in plot.notes
    hidden = plot.add_stats("median")._layout_of()
    assert any(t.startswith(ALL) for t in texts(hidden))
    table = (
        ts.table(METHADONE.assign(id=range(len(METHADONE))), id="id", columns="dosage")
        .add_survival(time="time", time_unit="days", event={"event": 1})
        .add_comparison("p-value")
    )
    printed = dict(table.pages[0].rows)[ALL]
    assert "".join(printed).strip() == text


def test_a_test_of_all_groups_for_each_panel_and_without_the_added_groups():
    plain = curves(METHADONE, "dosage", panels="clinic").add_comparison("p-value")
    assert len(p_values(plain)) == 2
    for clinic, p in p_values(plain).set_index("panel")["value"].items():
        own = METHADONE[METHADONE["clinic"].astype(str) == clinic]
        alone = p_values(curves(own, "dosage").add_comparison("p-value"))
        assert [*alone["value"]] == pytest.approx([p])
    more = curves(METHADONE, "dosage", panels="clinic", total=True)
    more = more.add_comparison("p-value")
    assert [*p_values(more)["value"]] == pytest.approx([*p_values(plain)["value"]])


def test_a_panel_with_one_group_has_no_test():
    data = METHADONE[(METHADONE["clinic"] == 1) | (METHADONE["dosage"] == "0")]
    plot = curves(data, "dosage", panels="clinic").add_comparison("p-value")
    assert [*p_values(plot)["text"]][1] == "NE"


def test_a_hazard_ratio_needs_a_group_to_compare_with():
    plot = curves(METHADONE, "dosage")
    for words in (["hazard ratio (ci)"], ["hazard ratio (ci)", "p-value"]):
        with pytest.raises(InputError, match="write reference="):
            plot.add_comparison(*words)
    first = plot.add_comparison("p-value")
    with pytest.raises(
        InputError, match=r'"hazard ratio \(ci\)", "p-value", reference='
    ):
        first.add_comparison("hazard ratio (ci)", reference="0")
    again = plot.add_comparison("hazard ratio (ci)", reference="0").add_comparison(
        "p-value"
    )
    assert {*p_values(again)["versus"]} == {"0"}


# ---- strata


def test_the_groups_are_no_strata():
    """Inside a group nothing can be compared. The figure printed NE."""
    plot = curves(METHADONE, "dosage")
    for strata in ("dosage", ["clinic", "dosage"]):
        with pytest.raises(InputError, match=r"dosage.*Leave it out of strata="):
            plot.add_comparison("p-value", reference="0", strata=strata)


def missing(plot):
    return [n for n in plot.notes if n.startswith("Excluded")]


def test_the_note_on_a_missing_stratum_names_the_pair_if_the_numbers_differ():
    data = METHADONE.copy()
    where = {g: [*own.index] for g, own in data.groupby("dosage")}
    data["site"] = data["clinic"].map({1: "A", 2: "B"})
    data.loc[where["0"][:2] + where["1"][:3], "site"] = None
    plot = curves(data, "dosage").add_comparison(
        "p-value", reference="0", strata="site"
    )
    assert missing(plot) == [
        "Excluded from the comparison of 1 and 0: 5 subjects with a missing stratum.",
        "Excluded from the comparison of 2 and 0: 2 subjects with a missing stratum.",
    ]
    data.loc[where["2"][:3], "site"] = None
    plot = curves(data, "dosage").add_comparison(
        "p-value", reference="0", strata="site"
    )
    assert missing(plot) == [
        "Excluded from the comparison: 5 subjects with a missing stratum."
    ]
    every = curves(data, "dosage").add_comparison("p-value", strata="site")
    assert missing(every) == [
        "Excluded from the comparison: 8 subjects with a missing stratum."
    ]


def test_the_note_on_a_missing_stratum_names_the_panel_if_the_numbers_differ():
    data = METHADONE[METHADONE["dosage"] != "2"].reset_index(drop=True)
    data["site"] = ["A", "B"] * (len(data) // 2) + ["A"] * (len(data) % 2)
    data.loc[data.index[data["prison"] == 1][:4], "site"] = None
    plot = curves(data, "dosage", panels="prison")
    plot = plot.add_comparison("p-value", reference="0", strata="site")
    assert missing(plot) == [
        "Excluded from the comparison of 1 and 0 (1): "
        "4 subjects with a missing stratum."
    ]
