"""``.add_comparison(..., strata=)``: against the formulas, and against the table."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import brentq
from scipy.stats import chi2

import tabsummary as ts
from tabsummary import InputError

RNG = np.random.default_rng(21)
SIZE = 150
STAGE = [("II", "III", "IV")[i % 3] for i in range(SIZE)]
PEOPLE = pd.DataFrame(
    {
        "id": range(SIZE),
        "arm": RNG.choice(["Placebo", "Drug"], SIZE),
        "stage": STAGE,
        "sex": RNG.choice(["F", "M"], SIZE),
        "months": RNG.exponential([{"II": 30, "III": 15, "IV": 6}[s] for s in STAGE]),
        "died": (RNG.random(SIZE) < 0.75).astype(int),
        "alt": RNG.normal(30, 5, SIZE),
        "answer": RNG.choice(["Yes", "No"], SIZE),
    }
)
TIMES = {"time": "months", "event": {"died": 1}}
BOTH = ("hazard ratio (ci)", "p-value")


def curves(data=PEOPLE, **more):
    return ts.plot.survival(data, by="arm", id="id", **TIMES, **more)


def found(plot, panel=""):
    rows = plot.results.query("group == 'Drug' and panel == @panel")
    return rows.set_index("statistic")["value"]


def sets_at_risk(data, strata, time="months"):
    """For each time with an event in a stratum: at risk, in the drug group, events."""
    for _, own in data.groupby(strata):
        for t in np.unique(own.loc[own["died"] == 1, time]):
            risk = own[own[time] >= t]
            drug = risk["arm"] == "Drug"
            now = (risk[time] == t) & (risk["died"] == 1)
            yield len(risk), drug.sum(), now.sum(), (now & drug).sum()


def cox_by_hand(data, strata):
    """Ratio and 95% limits. All times differ, so there are no ties."""
    sets = [*sets_at_risk(data, strata)]

    def score(b):
        r = np.exp(b)
        return sum(o - m * r / (m * r + n - m) for n, m, _, o in sets)

    b = brentq(score, -5, 5)
    r = np.exp(b)
    share = np.array([m * r / (m * r + n - m) for n, m, _, _ in sets])
    half = 1.959964 / np.sqrt((share * (1 - share)).sum())
    return np.exp([b, b - half, b + half])


def rank_test_by_hand(data, strata, weight, time="months"):
    """Mantel and Haenszel, summed over the strata. ``weight``: of an event time."""
    above = below = 0.0
    for n, m, d, o in sets_at_risk(data, strata, time):
        w = weight(n)
        above += w * (o - d * m / n)
        if n > 1:
            below += w**2 * d * m * (n - m) * (n - d) / (n**2 * (n - 1))
    return chi2.sf(above**2 / below, 1)


@pytest.mark.parametrize("strata", [["stage"], ["stage", "sex"]])
def test_the_hazard_ratio_in_strata_solves_the_equation_of_cox(strata):
    here = found(curves().add_comparison(*BOTH, reference="Placebo", strata=strata))
    got = [here[f"hazard ratio{k}"] for k in ("", " ci low", " ci high")]
    assert got == pytest.approx([*cox_by_hand(PEOPLE, strata)], rel=1e-5)
    without = found(curves().add_comparison(*BOTH, reference="Placebo"))
    assert abs(without["hazard ratio"] - got[0]) > 0.001


@pytest.mark.parametrize(
    ("test", "weight"), [(None, lambda n: 1.0), ("wilcoxon", lambda n: n),
                         ("tarone-ware", np.sqrt)],
)  # fmt: skip
@pytest.mark.parametrize("whole", [False, True])
def test_the_tests_in_strata_are_those_of_the_formula(test, weight, whole):
    data = PEOPLE.assign(months=np.ceil(PEOPLE["months"])) if whole else PEOPLE
    plot = curves(data).add_comparison(
        "p-value", reference="Placebo", strata="stage", tests=test
    )
    want = rank_test_by_hand(data, ["stage"], weight)
    assert found(plot)["p-value"] == pytest.approx(want)


def test_the_wilcoxon_test_without_strata():
    plot = curves().add_comparison("p-value", reference="Placebo", tests="wilcoxon")
    want = rank_test_by_hand(PEOPLE.assign(all="x"), ["all"], lambda n: n)
    assert found(plot)["p-value"] == pytest.approx(want)
    assert "p-value: Gehan-Breslow-Wilcoxon test." in plot.notes
    usual = curves().add_comparison("p-value", reference="Placebo")
    assert found(usual)["p-value"] != pytest.approx(want)


@pytest.mark.parametrize("tests", [None, "wilcoxon"])
def test_the_figure_prints_what_the_table_prints(tests):
    """The stage stands only in the data of the subjects."""
    study = ts.subject_data(PEOPLE, id="id", by="arm", labels={"stage": "Stage"})
    records = PEOPLE[["id", "months", "died"]]
    said = {"reference": "Placebo", "strata": ["stage", "sex"], "tests": tests}
    table = (
        study.table(records)
        .add_survival(time="months", time_unit="months", event={"died": 1})
        .add_comparison(*BOTH, **said)
    )
    plot = study.plot.survival(records, **TIMES).add_comparison(*BOTH, **said)
    cells = dict(table.pages[0].rows)
    shown = plot._spec.results.texts["", "Drug"]
    drug = [*study.table(records).add_count("died").pages[0].columns]
    at = next(i for i, c in enumerate(drug) if "Drug" in c[0])
    for word, row in (("hazard ratio", "Hazard ratio (95% CI)"), ("p-value",) * 2):
        assert shown[word] == " ".join(cells[row][at].split())
    how = [n for n in table.pages[0].notes if "stratified by Stage and sex" in n]
    assert len(how) == 2 and {*how} <= {*plot.notes}


def test_a_subject_without_a_stratum_is_in_no_comparison_and_a_note_says_so():
    data = PEOPLE.copy()
    gone = [0, 1, 2, 7]
    data.loc[gone, "stage"] = None
    plot = curves(data).add_comparison(*BOTH, reference="Placebo", strata=["stage"])
    note = "Excluded from the comparison: 4 subjects with a missing stratum."
    assert note in plot.notes
    rest = data.drop(index=gone)
    here = found(plot)
    assert here["hazard ratio"] == pytest.approx(
        cox_by_hand(rest, ["stage"])[0], rel=1e-5
    )
    assert here["p-value"] == pytest.approx(
        rank_test_by_hand(rest, ["stage"], lambda n: 1.0)
    )
    # They stay in the curves.
    assert sum(plot.numbers.groupby("group")["at_risk"].max()) == SIZE
    assert note not in curves().add_comparison(
        *BOTH, reference="Placebo", strata=["stage"]
    ).notes  # fmt: skip
    assert note not in plot.add_stats(visible=False).notes


def test_each_panel_and_each_page_has_its_own_comparison():
    beside = curves(panels="sex").add_comparison(
        *BOTH, reference="Placebo", strata="stage"
    )
    pages = curves(pages="sex").add_comparison(
        *BOTH, reference="Placebo", strata="stage"
    )
    for sex in ("F", "M"):
        want = cox_by_hand(PEOPLE[PEOPLE["sex"] == sex], ["stage"])[0]
        assert found(beside, sex)["hazard ratio"] == pytest.approx(want, rel=1e-5)
        rows = pages.results.query(
            "sex == @sex and group == 'Drug' and statistic == 'hazard ratio'"
        )
        assert [*rows["value"]] == pytest.approx([want], rel=1e-5)


def test_a_second_call_keeps_the_strata():
    first = curves().add_comparison(BOTH[0], reference="Placebo", strata=["stage"])
    both = curves().add_comparison(*BOTH, reference="Placebo", strata=["stage"])
    pd.testing.assert_frame_equal(first.add_comparison("p-value").results, both.results)


@pytest.mark.parametrize("figure", ["boxplot", "bars", "dots", "incidence"])
def test_other_figures_have_no_strata(figure):
    said = {"by": "arm", "id": "id"}
    plot, word = {
        "boxplot": lambda: (ts.plot.boxplot(PEOPLE, "alt", **said), "p-value"),
        "bars": lambda: (ts.plot.bars(PEOPLE, "answer", **said), "p-value"),
        "dots": lambda: (ts.plot.dots(PEOPLE, "answer", **said), "difference (ci)"),
        "incidence": lambda: (
            ts.plot.cumulative_incidence(
                PEOPLE, time="months", event={"died": 1}, competing={"died": 0}, **said
            ),
            "p-value",
        ),
    }[figure]()
    with pytest.raises(InputError, match=r"strata= is for survival\(\)"):
        plot.add_comparison(word, reference="Placebo", strata=["stage"])


@pytest.mark.parametrize(
    ("strata", "says"),
    [("stages", "Did you mean 'stage'"), ([], "a variable or a list"),
     ([1], "a variable or a list")],
)  # fmt: skip
def test_wrong_strata(strata, says):
    with pytest.raises(InputError, match=says):
        curves().add_comparison(*BOTH, reference="Placebo", strata=strata)
