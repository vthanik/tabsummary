"""Every measure of ``.compare()`` and every test of ``.p_values()``, against R.

The numbers are those of ``validation/derive/tables.R``. Where a definition of SAS and
R differs, the statistic itself is checked in ``tests/stat``, and here only that the
table hands over the right subjects, in the right order.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import pytest
from reference import ADAS, ARMS, LUNG, SEX, VISITS, check, expected, line, same, text
from test_counts_rates import rates

import tabsummary as ts

SHARES = LUNG.assign(good=(LUNG["ecog"] <= 1).astype(int))
BETTER = ADAS.assign(better=np.where(ADAS["cibic"].isna(), None, ADAS["cibic"] <= 3))
EFFECT = ("estimate", "conf_low", "conf_high")
MEN, WOMEN = (LUNG[LUNG["sex"] == k] for k in (1, 2))


def numbers(what: str = "mean (sd)", data: Any = LUNG, **more: Any) -> ts.Result:
    said = {"by": "sex", "levels": SEX} | more
    return ts.summary(data, {"time": "Time"}, **said).stats(what)


def shares() -> ts.Result:
    return ts.summary(SHARES, flags={"Good": {"good": 1}}, by="sex", levels=SEX)


def times(**more: Any) -> ts.Result:
    said = {"time_unit": "days", "levels": SEX} | more
    return ts.survival(LUNG, time="time", event={"event": 1}, by="sex", **said)


def adas(rows: str = "change", data: Any = ADAS, **more: Any) -> ts.Result:
    return ts.summary(data, rows, by="arm", levels={"arm": ARMS} | more)


def better(rows: str = "better") -> ts.Result:
    flags = {"Better": {"better": True}}
    return ts.summary(BETTER, flags=flags, by="arm", levels={"arm": ARMS})


def p_of(table: ts.Result) -> float:
    return float(line(table.tables["tests"])["p_value"])


# ---- two groups ----


EFFECTS: list[tuple[str, Callable[[], ts.Result]]] = [
    ("t test", lambda: numbers().compare("Men")),
    (
        "t test equal variances",
        lambda: numbers().compare("Men", equal_variances=True),
    ),
    ("mean ratio", lambda: numbers("geometric mean").compare("Men")),
    ("difference newcombe", lambda: shares().compare("Men", method="newcombe")),
    ("difference wald", lambda: shares().compare("Men", method={"difference": "wald"})),
    ("risk ratio", lambda: shares().compare("Men", "risk ratio (ci)")),
    (
        "risk ratio strata",
        lambda: shares().compare("Men", "risk ratio (ci)", strata="part"),
    ),
    ("difference at 365", lambda: times().compare("Men", "difference at 365 (ci)")),
    ("mean time difference", lambda: times().compare("Men", "mean time to 365 (ci)")),
    ("mean time ratio", lambda: times().compare("Men", "mean time ratio to 365 (ci)")),
]


@pytest.mark.parametrize(("test", "make"), EFFECTS, ids=[t for t, _ in EFFECTS])
def test_effects_are_those_of_r(test: str, make: Callable[[], ts.Result]) -> None:
    table = make()
    row = line(table.tables["comparisons"])
    names = [n for n in (*EFFECT, "p_value") if n in expected("tables", test)]
    check(row, "tables", test, *names)


def test_a_median_difference_is_the_one_of_hodges_and_lehmann() -> None:
    table = numbers("median").compare("Men").p_values()
    row = line(table.tables["comparisons"])
    want = ts.stat.hodges_lehmann(WOMEN["time"], MEN["time"])
    assert [row[n] for n in EFFECT] == [want.estimate, want.conf_low, want.conf_high]
    assert row["measure"] == "median difference"
    same(p_of(table), expected("tables", "wilcoxon")["p_value"], "wilcoxon")


def test_the_time_in_the_measure_is_in_the_unit_that_prints() -> None:
    days = times().compare("Men", "difference at 365.25 (ci)")
    months = times(show_in="months").compare("Men", "difference at 12 (ci)")
    one, other = (line(t.tables["comparisons"]) for t in (days, months))
    assert [one[n] for n in EFFECT] == pytest.approx([other[n] for n in EFFECT])
    assert one["measure"] == "difference at 365.25"
    said = [r[0] for r in text(months)]
    assert "  Difference at 12 (95% CI)" in said


def test_the_exact_odds_ratio() -> None:
    table = shares().compare("Men", "odds ratio (ci)", method="exact")
    row = line(table.tables["comparisons"])
    want = expected("tables", "fisher")
    for name in ("conf_low", "conf_high", "p_value"):
        same(row[name], want[name], name)


TESTS: list[tuple[str, Callable[[], ts.Result]]] = [
    ("t test", lambda: numbers().p_values()),
    ("t test equal variances", lambda: numbers().p_values(equal_variances=True)),
    ("wilcoxon", lambda: numbers().p_values("wilcoxon")),
    ("anova", lambda: adas().p_values("anova")),
    ("anova", lambda: adas().stats("mean (sd)").p_values()),
    ("anova strata", lambda: adas().p_values("anova", strata="site")),
    ("anova strata", lambda: adas().p_values("t test", strata="site")),
    ("ancova overall", lambda: adas().p_values(adjust="base")),
    ("logistic overall", lambda: better().p_values(adjust="base")),
    ("kruskal-wallis", lambda: adas().p_values("kruskal-wallis")),
    ("van elteren groups", lambda: adas().p_values("wilcoxon", strata="site")),
    ("chi-square", lambda: shares().p_values()),
    ("fisher", lambda: shares().p_values("fisher")),
    (
        "fisher strata",
        lambda: shares().compare("Men").p_values("fisher", strata="part"),
    ),
    ("trend", lambda: better().p_values("trend")),
    ("trend strata", lambda: better().p_values("trend", strata="site")),
]


@pytest.mark.parametrize(
    ("test", "make"), TESTS, ids=[f"{t} {i}" for i, (t, _) in enumerate(TESTS)]
)
def test_p_values_are_those_of_r(test: str, make: Callable[[], ts.Result]) -> None:
    same(p_of(make()), expected("tables", test)["p_value"], test)


def test_levels_inside_strata() -> None:
    levels = SEX | {"ecog": [0, 1, 2, 3]}
    table = ts.summary(LUNG, "ecog", by="sex", levels=levels)
    found = table.p_values(strata="part")
    same(p_of(found), expected("tables", "cmh levels")["p_value"], "cmh")


@pytest.mark.parametrize("test", ["wilcoxon", "tarone-ware", "peto"])
def test_other_weights_of_the_log_rank_test(test: str) -> None:
    table = times().p_values(test, strata="ecog")
    want = ts.stat.log_rank(
        LUNG["time"], LUNG["event"], LUNG["sex"], strata=LUNG["ecog"], method=test
    )
    assert p_of(table) == pytest.approx(want.p_value)


def test_rates() -> None:
    """3 events in 900 days against 12 in 600 days, by hand."""
    from scipy import stats

    people = pd.DataFrame(
        {"who": [1, 2, 3], "arm": list("ABB"), "days": [900.0, 200.0, 400.0]}
    )
    events = pd.DataFrame({"who": [1] * 3 + [2] * 5 + [3] * 7, "term": "Ache"})
    events["day"] = 1.0
    base = rates(people, events, until=None).stats("event rate")
    table = base.compare("A", ["rate ratio (ci)", "rate difference (ci)"]).p_values()
    ratio, difference = table.tables["comparisons"].to_dict("records")
    z, error = stats.norm.ppf(0.975), np.sqrt(1 / 3 + 1 / 12)
    want = [6, 6 * np.exp(-z * error), 6 * np.exp(z * error)]
    assert [ratio[n] for n in EFFECT] == pytest.approx(want)
    years = np.array([600, 900]) / 365.25
    gap = ts.stat.rate_difference([12, 3], years)  # for 100 years
    assert gap.estimate == pytest.approx(100 * (12 / years[0] - 3 / years[1]))
    assert [difference[n] for n in EFFECT] == pytest.approx(
        [gap.estimate, gap.conf_low, gap.conf_high]
    )
    # Of 15 events, 12 fall into a group with 600 of the 1500 days.
    tail = stats.binom.sf(11, 15, 0.4)
    assert p_of(table) == pytest.approx(2 * tail)


def test_mean_scores_differ_without_strata() -> None:
    """The statistic by hand: n - 1 times the share of the squares between groups."""
    data = ADAS.dropna(subset=["cibic"])
    levels = {"arm": ARMS, "cibic": sorted(data["cibic"].unique())}
    table = ts.summary(data, "cibic", by="arm", levels=levels).p_values("row means")
    y = data["cibic"]
    between = data.groupby("arm")["cibic"].agg(["mean", "size"])
    squares = (between["size"] * (between["mean"] - y.mean()) ** 2).sum()
    row = line(table.tables["tests"])
    want = (len(y) - 1) * squares / ((y - y.mean()) ** 2).sum()
    assert row["statistic"] == pytest.approx(want)
    assert row["method"] == "Row means test (one stratum)"


# ---- a test of your own, and corrections ----


def test_a_test_of_your_own() -> None:
    from scipy import stats

    def levene(groups: Any) -> float:
        return float(stats.levene(*groups).pvalue)

    table = numbers().p_values({"time": levene})
    assert p_of(table) == stats.levene(MEN["time"], WOMEN["time"]).pvalue
    assert "p-value: levene." in table.notes
    unnamed = numbers().p_values(lambda groups: 0.25)
    assert p_of(unnamed) == 0.25
    assert "p-value: user-defined test." in unnamed.notes
    answer = numbers().p_values(lambda groups: ts.stat.t_test(*groups))
    same(p_of(answer), expected("tables", "t test")["p_value"], "answer")


@pytest.mark.parametrize(
    ("family", "want", "said"),
    [
        # Two rows and two comparisons: which p-values share the correction?
        ("groups", [[0, 1], [2, 3]], "the groups in each row"),
        ("rows", [[0, 2], [1, 3]], "the rows of each comparison"),
        ("all", [[0, 1, 2, 3]], "all p-values in the table"),
    ],
)
def test_who_shares_a_correction(family: str, want: list[Any], said: str) -> None:
    data = ADAS.assign(rank=ADAS["change"].rank())
    base = ts.summary(data, ["change", "base"], by="arm", levels={"arm": ARMS})
    base = base.stats("mean (sd)").compare("Placebo")
    rows = base.p_values(correct_for="fdr", family=family).tables["tests"]
    p = {(r["column"], r["group"]): r for r in rows.to_dict("records")}
    order = [(c, g) for c in ("change", "base") for g in ("Low", "High")]
    plain = np.array([p[k]["p_value"] for k in order])
    for many in want:
        own = np.sort(plain[many])
        k = len(own)
        fixed = np.minimum.accumulate((own * k / np.arange(1, k + 1))[::-1])[::-1]
        for i in many:
            by_hand = min(1, fixed[np.searchsorted(own, plain[i])])
            assert p[order[i]]["p_corrected"] == pytest.approx(by_hand)
    note = base.p_values(correct_for="fdr", family=family).notes[-1]
    assert note == (
        f"p-values are adjusted for multiple testing across {said} "
        "(Benjamini-Hochberg false discovery rate). Intervals are not adjusted."
    )


def test_a_correction_without_a_comparison() -> None:
    table = ts.summary(ADAS, ["change", "base"], by="arm", levels={"arm": ARMS})
    rows = table.p_values(correct_for="bonferroni", family="rows").tables["tests"]
    assert [*rows["p_corrected"]] == pytest.approx(
        [*np.minimum(1, 2 * rows["p_value"])]
    )


# ---- where it stands ----


def test_two_comparisons_have_a_heading_each() -> None:
    table = numbers().compare("Men").compare("Men", adjust=["age"]).p_values()
    found = [(c.spanners, c.role) for c in table._board.columns if c.role != "group"]
    assert found == [
        (("Not adjusted",), "effect"), (("Not adjusted",), "p"),
        (("Adjusted for age",), "effect"), (("Adjusted for age",), "p"),
    ]  # fmt: skip
    p = table.tables["tests"]["p_value"]
    same(p[0], expected("tables", "t test")["p_value"], "t test")
    same(p[1], expected("tables", "ancova lung")["p_value"], "ancova")
    assert [n for n in table.notes if n.startswith("p-value")] == [
        "p-value: Welch t test (not adjusted).",
        "p-value: analysis of covariance (adjusted for age).",
    ]


def test_two_comparisons_below() -> None:
    table = shares().compare("Men", "risk ratio (ci)", place="below")
    table = table.compare("Men", "odds ratio (ci)", strata="part", place="below")
    rows = {r[0].strip(): r[1:] for r in text(table)}
    assert rows["Risk ratio to Men, not adjusted (95% CI)"] == ["", "0.98 (0.85, 1.13)"]
    want = expected("tables", "odds ratio strata")
    cell = "{:.2f} ({:.2f}, {:.2f})".format(*(want[n][0] for n in EFFECT))
    assert rows["Odds ratio to Men, stratified by part (95% CI)"] == ["", cell]
    curves = times().compare("Men").compare("Men", strata="ecog")
    heads = [r[0].strip() for r in text(curves) if "Compared" in r[0]]
    assert heads == [
        "Compared with Men, not adjusted", "Compared with Men, stratified by ecog",
    ]  # fmt: skip


def test_all_pairs_below_name_who_is_compared() -> None:
    table = adas().stats("mean (sd)").compare("all pairs", place="below").p_values()
    rows = [(r[0].strip(), r[1:]) for r in text(table)]
    labels = [label for label, _ in rows]
    assert labels[-4:] == [
        "Difference from Placebo (95% CI)", "p-value, against Placebo",
        "Difference from Low (95% CI)", "p-value, against Low",
    ]  # fmt: skip
    assert rows[-1][1][:2] == ["", ""]  # nothing under Placebo and Low themselves
    found = table.tables["comparisons"]
    means = ADAS.groupby("arm")["change"].mean()
    row = line(found, group="High", reference="Low")
    assert row["estimate"] == pytest.approx(means["High"] - means["Low"])


def test_several_measures_name_themselves_in_the_heading() -> None:
    table = shares().compare(
        "Men", ["difference (ci)", "risk ratio (ci)", "difference"]
    )
    labels = [c.label for c in table._board.columns if c.role == "effect"]
    assert labels == [
        "Difference\nWomen\nminus Men\n(95% CI)", "Risk ratio\nWomen\n/ Men\n(95% CI)",
        "Difference\nWomen\nminus Men",
    ]  # fmt: skip


def test_numbers_and_shares_in_one_column() -> None:
    table = ts.summary(
        SHARES, ["time"], flags={"Good": {"good": 1}}, by="sex", levels=SEX
    ).stats("geometric mean")
    ratio = table.compare("Men", "risk ratio (ci)")
    both = table.compare("Men")
    label = both._board.columns[-1].label
    assert label == "Women\nagainst Men\n(95% CI)"
    found = both.tables["comparisons"]
    check(line(found, measure="mean ratio"), "tables", "mean ratio", *EFFECT)
    check(line(found, measure="difference"), "tables", "difference newcombe", *EFFECT)
    assert len(ratio.tables["comparisons"]) == 1


def test_only_some_groups_and_columns() -> None:
    table = ts.summary(ADAS, ["change", "base"], by="arm", levels={"arm": ARMS})
    base = table.stats("mean (sd)")
    found = base.compare("Placebo", groups="High", of="base").tables["comparisons"]
    row = line(found)
    means = ADAS.groupby("arm")["base"].mean()
    assert (row["column"], row["group"]) == ("base", "High")
    assert row["estimate"] == pytest.approx(means["High"] - means["Placebo"])


def test_only_the_compared_groups_in_the_model() -> None:
    table = adas().stats("mean (sd)")
    two = table.compare("Placebo", adjust="base", use="compared groups", groups="High")
    own = ADAS[ADAS["arm"] != "Low"]
    alone = ts.summary(own, "change", by="arm", levels={"arm": ["Placebo", "High"]})
    alone = alone.stats("mean (sd)").compare("Placebo", adjust="base")
    one, other = (line(t.tables["comparisons"]) for t in (two, alone))
    assert [one[n] for n in EFFECT] == pytest.approx([other[n] for n in EFFECT])
    everybody = line(
        table.compare("Placebo", adjust="base", groups="High").tables["comparisons"]
    )
    assert one["std_error"] != pytest.approx(everybody["std_error"], rel=1e-4)


# ---- what cannot be compared ----


def test_a_group_without_rows() -> None:
    """Nobody in a group: no number, and the table still stands."""
    empty = {"arm": [*ARMS, "Other"]}
    share = ts.summary(BETTER, flags={"B": {"better": True}}, by="arm", levels=empty)
    for measure in ("risk ratio (ci)", "difference (ci)"):
        found = share.compare("Placebo", measure).tables["comparisons"]
        assert np.isnan(line(found, group="Other")["estimate"])
        assert not np.isnan(line(found, group="High")["estimate"])
    for what in ("median", "geometric mean"):
        data = ADAS.assign(change=ADAS["change"] + 100)
        table = ts.summary(data, "change", by="arm", levels=empty).stats(what)
        found = table.compare("Placebo").tables["comparisons"]
        assert np.isnan(line(found, group="Other")["estimate"])
        assert not np.isnan(line(found, group="High")["estimate"])
    curves = ts.survival(
        LUNG, time="time", event={"event": 1}, by="sex", levels={"sex": [1, 2, 3]}
    )
    for measure in ("hazard ratio (ci)", "difference at 365 (ci)"):
        found = curves.compare("1", measure).tables["comparisons"]
        assert np.isnan(line(found, group="3")["estimate"])
        assert not np.isnan(line(found, group="2")["estimate"])
    tests = curves.compare("1").p_values().tables["tests"]
    assert np.isnan(line(tests, group="3")["p_value"])
    same(
        line(tests, group="2")["p_value"],
        expected("tables", "log-rank")["p_value"],
        "p",
    )


def test_a_group_that_the_model_cannot_use() -> None:
    """All values of the covariate are missing in one group."""
    data = ADAS.assign(base=ADAS["base"].where(ADAS["arm"] != "Low"))
    table = adas(data=data).stats("mean (sd)").compare("Placebo", adjust="base")
    found = table.tables["comparisons"]
    assert np.isnan(line(found, group="Low")["estimate"])
    assert "NE, not estimable" in table.notes[-1]
    own = ts.summary(
        data[data["arm"] != "Low"],
        "change",
        by="arm",
        levels={"arm": ["Placebo", "High"]},
    )
    own = own.stats("mean (sd)").compare("Placebo", adjust="base")
    assert line(found, group="High")["estimate"] == pytest.approx(
        line(own.tables["comparisons"])["estimate"]
    )


def test_a_visit_where_all_changes_are_0_is_not_in_the_mmrm() -> None:
    start = VISITS[VISITS["visit"] == 8].assign(visit=0, change=0)
    data = pd.concat([start, VISITS])

    def fitted(rows: Any) -> ts.Result:
        table = ts.over_time(
            rows, "change", time="visit", by="arm", id="id", levels={"arm": ARMS}
        )
        return table.stats("mean (sd)").compare(
            "Placebo", adjust=["base*visit"], method=ts.mmrm(df="between-within")
        )

    table, alone = fitted(data), fitted(VISITS)
    assert "Excluded from the model (all values are equal): 0." in table.notes
    found, want = (t.tables["comparisons"] for t in (table, alone))
    assert found.loc[found["within"] == "visit = 0", "estimate"].isna().all()
    for visit in (8, 16, 24):
        one, other = (
            line(t, within=f"visit = {visit}", group="High") for t in (found, want)
        )
        assert [one[n] for n in EFFECT] == pytest.approx([other[n] for n in EFFECT])


def pain(change: list[Any]) -> ts.Result:
    data = pd.DataFrame(
        {"id": [1, 2, 3, 4] * 2, "arm": list("AABB") * 2, "visit": [1] * 4 + [2] * 4,
         "x": change}
    )  # fmt: skip
    return ts.over_time(data, "x", time="visit", by="arm", id="id").stats("mean (sd)")


LEVELS = SEX | {"ecog": [0, 1, 2, 3]}
MISTAKES: list[tuple[Callable[[], ts.Result], str]] = [
    (
        lambda: times().compare("Men", method=ts.mmrm()),
        "is for numbers. For this table",
    ),
    (lambda: numbers().compare("Men", model="lm"), "can be ts.mmrm"),
    (lambda: numbers().compare("Men", strata={"part": 1}), "write a list of columns"),
    (lambda: ts.summary(LUNG, "time").p_values(strata="part"), "at least two groups"),
    (lambda: ts.summary(LUNG, "time").p_values(), "at least two groups"),
    (lambda: numbers().compare("Men", groups=["Woman"]), "Did you mean 'Women'"),
    (
        lambda: shares().compare("Men", method={"risk ratio": "koopman"}),
        "method= names 'risk ratio', which is not in this table",
    ),
    (lambda: numbers().compare("Men", method="wald"), "method='wald' does not fit"),
    (lambda: shares().compare("Men", method="magic"), "magic"),
    (lambda: numbers().compare("Men", of="tim"), "has no column 'tim'.*'time'"),
    (lambda: numbers().compare("Men", 5), "write a measure as text"),  # type: ignore
    (lambda: times().compare("Men", "difference at (ci)"), "names no comparison"),
    (
        lambda: times().compare("Men", "difference at 90 (ci)", strata="ecog"),
        "'difference at' works without strata=",
    ),
    (
        lambda: rates(until=None).stats("event rate").compare(adjust="sex"),
        "rates cannot be adjusted",
    ),
    (
        lambda: numbers("median").compare("Men", "median difference", adjust="age"),
        "medians cannot be compared with strata= or adjust=",
    ),
    (
        lambda: numbers(across="stats").compare("Men", place="below"),
        "needs one column for each group",
    ),
    (lambda: shares().p_values("fisher", strata="part"), "needs two groups, and yes"),
    (
        lambda: ts.summary(LUNG, "ecog", by="sex", levels=LEVELS).p_values("trend"),
        "the trend test needs yes or no",
    ),
    (lambda: times().p_values("wald"), "belongs behind .compare"),
    (
        lambda: ts.summary(LUNG, "ecog", by="sex", levels=LEVELS).p_values(
            adjust="age"
        ),
        "adjust= needs yes or no, and ecog has more levels",
    ),
    (
        lambda: (
            ts.summary(LUNG, ["time", "ecog"], by="sex", levels=LEVELS)
            .stats("mean (sd)")
            .compare("Men", adjust="age")
            .p_values()
        ),
        "adjust= needs yes or no, and ecog has more levels",
    ),
    (lambda: pain([*range(8)]).p_values(model="mmrm"), "first for ts.mmrm"),
    (lambda: numbers().p_values(correct="holm"), 'write correct_for="holm"'),
    (
        lambda: numbers().p_values(correct_for="holm", family="groups"),
        'without .compare.* Write family="rows"',
    ),
    (
        lambda: numbers().compare("Men").p_values(correct_for="tukey", family="all"),
        'is for groups: family="groups"',
    ),
    (
        lambda: shares().compare("Men").p_values(correct_for="tukey"),
        "is for means",
    ),
    (lambda: numbers().p_values({"tim": "wilcoxon"}), "no column 'tim'.*'time'"),
    (lambda: numbers().p_values({"time": "fisher"}), "'fisher' does not fit time"),
    (
        lambda: numbers().compare("Men", adjust="age").p_values("wilcoxon"),
        "'wilcoxon' cannot be adjusted",
    ),
    (
        lambda: pain([1, 2, 3, 4, 0, 0, 0, 0]).compare("A", method=ts.mmrm()),
        "at least two visits after baseline",
    ),
    (
        lambda: pain([0] * 8).compare("A", method=ts.mmrm()),
        "x has no values that differ",
    ),
    (
        lambda: numbers("geometric mean", LUNG.assign(time=LUNG["time"] - 100)).compare(
            "Men", adjust="age"
        ),
        "values of 0 or below, and they have no logarithm",
    ),
]


@pytest.mark.parametrize(
    ("said", "message"), MISTAKES, ids=[m[:40] for _, m in MISTAKES]
)
def test_mistakes_say_what_to_write(said: Any, message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        _ = said().tables


# ---- strata and models of subjects who have several rows, or none

PEOPLE = pd.DataFrame({
    "id": range(1, 13), "g": list("AAAAAABBBBBB"), "site": [1, 1, 1, 2, 2, 2] * 2,
    "age": [50, 60, 55, 40, 70, 66, 51, 61, 54, 41, 71, 65],
})  # fmt: skip
RECORDS = pd.DataFrame({
    "id": [1, 1, 2, 4, 7, 8, 8, 9, 10, 11], "what": list("xyxxxxxyxx"),
    "room": [1, 2, 1, 1, 1, 1, 1, 1, 1, 1],
})  # fmt: skip
FLAG = {"flags": {"X": {"what": "x"}}}


def visits_of(**more: Any) -> ts.Result:
    people = ts.subject_data(PEOPLE, id="id", by="g")
    return people.summary(RECORDS, **FLAG | more)


@pytest.mark.parametrize(
    ("more", "weights", "effects"),
    [
        # 100% is who has a row. Site 1: 2/2 and 2/3, site 2: 1/1 and 2/2
        ({}, (2 * 3 / 5, 1 * 2 / 3), (2 / 3 - 1, 0)),
        # 100% is everybody, three subjects in each cell: 2/3 and 2/3, 1/3 and 2/3
        ({"percent_of": "group"}, (1.5, 1.5), (0, 1 / 3)),
    ],
)
def test_subjects_without_a_row(more: Any, weights: Any, effects: Any) -> None:
    table = visits_of(**more).compare("A", strata=["site"])
    want = 100 * np.average(effects, weights=weights)
    found = line(table.tables["comparisons"])["estimate"]
    assert found == pytest.approx(want, abs=1e-9)


def test_a_model_of_subjects_without_a_row() -> None:
    table = visits_of(percent_of="group").compare("A", adjust=["age"])
    one = PEOPLE.assign(x=PEOPLE["id"].isin([1, 2, 4, 7, 8, 10, 11]))
    own = ts.summary(one, flags={"X": {"x": True}}, by="g").compare("A", adjust="age")
    found, want = (line(t.tables["comparisons"]) for t in (table, own))
    for name in EFFECT:
        assert found[name] == pytest.approx(want[name], rel=1e-9)


def test_a_cox_model_with_two_strata() -> None:
    table = times().compare("Men", adjust="age", strata=["ecog", "part"])
    row = line(table.tables["comparisons"])
    check(row, "tables", "hazard ratio two strata", *EFFECT, "p_value")


def test_strata_need_one_value_and_one_line_for_each_subject() -> None:
    with pytest.raises(ts.InputError, match="room changes within a subject, from 1 to"):
        visits_of().compare("A", strata=["room"])
    people = ts.subject_data(PEOPLE, id="id", by="g")
    rows = people.counts(RECORDS, "what", percent_of="row")
    with pytest.raises(ts.InputError, match='Write percent_of="group" for the table'):
        rows.compare("A", strata=["site"])


def test_the_group_to_compare_with_can_be_in_groups() -> None:
    table = ts.survival(LUNG, time="time", event={"event": 1}, by="ecog")
    both = table.compare("0", groups=["0", "1"])
    assert str(both) == str(table.compare("0", groups=["1"]))
    with pytest.raises(ts.InputError, match=r"are: '0', '1', '2', '3'\.$"):
        str(table.compare("0", groups=["5"]))
    with pytest.raises(ts.InputError, match="name a group that is compared with '0'"):
        str(table.compare("0", groups=["0"]))
