"""Words of ``.compare()`` and ``.p_values()`` that once did nothing, or half of it."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd
import pytest
import tabreport as tr
from reference import LUNG, SEX, line
from scipy import stats

import tabsummary as ts

GOOD = {"Good": {"good": 1}}
DATA = LUNG.assign(
    good=(LUNG["ecog"] <= 1).astype(int),
    half=np.where(LUNG.index % 2 == 0, "First", "Second"),
    arm=np.array(["A", "B", "C"])[LUNG.index % 3],
)
MEN, WOMEN = (DATA[DATA["sex"] == k] for k in (1, 2))


def age(**options: Any) -> ts.Result:
    said = {"by": "sex", "levels": SEX} | options
    return ts.summary(DATA, {"age": "Age"}, **said).stats("mean")


def good(**options: Any) -> ts.Result:
    said = {"by": "sex", "levels": SEX} | options
    return ts.summary(DATA, flags=GOOD, **said)


def shares(function: Any, *args: Any, **options: Any) -> Any:
    events = [int(d["good"].sum()) for d in (WOMEN, MEN)]
    return function(events, [len(WOMEN), len(MEN)], *args, **options)


def p(table: ts.Result) -> float:
    return float(table.tables["tests"]["p_value"].iloc[0])


def said(table: ts.Result, start: str) -> list[str]:
    return [n for n in table.notes if n.startswith(start)]


# ---- the p-value belongs to the interval


def test_equal_variances_reach_the_p_value() -> None:
    table = age().compare("Men", equal_variances=True)
    pooled = stats.ttest_ind(WOMEN["age"], MEN["age"]).pvalue
    welch = stats.ttest_ind(WOMEN["age"], MEN["age"], equal_var=False).pvalue
    assert p(table.p_values()) == pytest.approx(pooled, rel=1e-10)
    assert p(table.p_values("t test")) == pytest.approx(pooled, rel=1e-10)
    assert p(table.p_values(equal_variances=False)) == pytest.approx(welch, rel=1e-10)
    assert p(age().compare("Men").p_values()) == pytest.approx(welch, rel=1e-10)
    # a word that the other test does not know is no mistake
    rank = stats.mannwhitneyu(WOMEN["age"], MEN["age"], method="asymptotic").pvalue
    assert p(table.p_values("wilcoxon")) == pytest.approx(rank, rel=1e-6)


def test_the_note_says_that_the_interval_is_the_pooled_one() -> None:
    pooled = age().compare("Men", equal_variances=True)
    assert "Difference in means: t interval, equal variances." in pooled.notes
    apart = age().compare("Men")
    assert "Difference in means: t interval, unequal variances." in apart.notes


@pytest.mark.parametrize(
    "words",
    [{"not_worse_by": 0.1, "higher_is_better": True}, {"equal_within": (-0.1, 0.1)}],
)
def test_a_margin_reaches_the_p_value(words: Any) -> None:
    want = shares(ts.stat.risk_difference, **words)
    for table in (
        good().compare("Men", **words).p_values(),
        good().compare("Men").p_values(**words),
    ):
        assert p(table) == pytest.approx(want.p_value, rel=1e-12)
        assert f"p-value: {want.method[0].lower()}{want.method[1:]}." in table.notes
    plain = good().compare("Men", **words).p_values("chi-square")
    assert p(plain) == pytest.approx(shares(ts.stat.chi_square).p_value, rel=1e-12)


def test_a_margin_by_hand() -> None:
    """The Wald test of not worse, written out."""
    a, b = WOMEN["good"], MEN["good"]
    x, y = a.mean(), b.mean()
    error = np.sqrt(x * (1 - x) / len(a) + y * (1 - y) / len(b))
    said = {"not_worse_by": 0.05, "higher_is_better": False, "method": "wald"}
    table = good().compare("Men", **said).p_values()
    want = stats.norm.cdf((x - y - 0.05) / error)
    assert p(table) == pytest.approx(want, rel=1e-10)


def by_hand(x: float, error: float, df: float, high: float) -> float:
    """The one-sided t test of "less than ``high`` worse", for a value that is bad."""
    return float(stats.t.cdf((x - high) / error, df))


def test_a_margin_for_means_by_hand() -> None:
    words = {"not_worse_by": 2, "higher_is_better": False}
    a, b = WOMEN["age"], MEN["age"]
    va, vb = a.var() / len(a), b.var() / len(b)
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    want = by_hand(a.mean() - b.mean(), np.sqrt(va + vb), df, 2)
    for table in (
        age().compare("Men", **words).p_values(),
        age().compare("Men").p_values(**words),
    ):
        assert p(table) == pytest.approx(want, rel=1e-10)
        said = "p-value: one-sided non-inferiority test, margin 2 (Welch t test)."
        assert said in table.notes
        assert "Difference in means: t interval, unequal variances." in table.notes


@pytest.mark.parametrize("own", [{"adjust": ["half"]}, {"strata": "half"}])
def test_a_margin_for_means_from_a_model(own: Any) -> None:
    """The p-value of the model at the margin, not at 0."""
    plain = age().compare("Men", **own).p_values()
    one = plain.tables["comparisons"].iloc[0]
    df = plain.tables["tests"]["df"].iloc[0]
    for limit, words in (
        (2, {"not_worse_by": 2, "higher_is_better": False}),
        (-2, {"not_worse_by": 2, "higher_is_better": True}),
    ):
        table = age().compare("Men", **own, **words).p_values()
        below = by_hand(one["estimate"], one["std_error"], df, limit)
        want = below if limit > 0 else 1 - below
        assert p(table) == pytest.approx(want, rel=1e-9)
        # The interval is that of the model, with or without a margin.
        assert table.notes[0] == plain.notes[0]
        assert table.tables["comparisons"].iloc[0]["conf_low"] == one["conf_low"]


def test_equal_means_need_both_tests() -> None:
    table = age().compare("Men", equal_within=(-3, 1), confidence=0.9).p_values()
    want = ts.stat.t_test(WOMEN["age"], MEN["age"], equal_within=(-3, 1))
    low = ts.stat.t_test(WOMEN["age"], MEN["age"], mean=0)
    t = [(low.estimate - d) / low.std_error for d in (-3, 1)]
    sides = stats.t.sf(t[0], low.df), stats.t.cdf(t[1], low.df)
    assert p(table) == pytest.approx(max(sides), rel=1e-10)
    assert p(table) == pytest.approx(want.p_value, rel=1e-12)
    assert want.confidence == 0.9
    assert want.more["met"] == (want.conf_low > -3 and want.conf_high < 1)
    assert want.more["met"] == (want.p_value < 0.05)


def test_one_margin_is_not_for_means_and_percentages() -> None:
    both = ts.summary(DATA, ["age", "half"], by="sex", levels=SEX)
    words = {"not_worse_by": 2, "higher_is_better": False}
    with pytest.raises(ts.InputError, match=r"means and percentages.*of='age'"):
        both.compare("Men", **words).frame  # noqa: B018
    with pytest.raises(ts.InputError, match=r"means and percentages.*of='age'"):
        both.compare("Men").p_values(**words).frame  # noqa: B018
    assert p(both.compare("Men", of="age", **words).p_values()) < 1


def test_what_a_margin_for_means_refuses() -> None:
    with pytest.raises(ts.InputError, match="higher_is_better=False for pain"):
        age().compare("Men").p_values(not_worse_by=2).frame  # noqa: B018
    with pytest.raises(ts.InputError, match="in the unit of the values, not 0"):
        ts.stat.t_test([1, 2], [2, 4], not_worse_by=0, higher_is_better=True)
    with pytest.raises(ts.InputError, match="the lower one first"):
        ts.stat.t_test([1, 2], [2, 4], equal_within=(3, -3))
    with pytest.raises(ts.InputError, match="compare two columns"):
        ts.stat.t_test([1, 2, 4], equal_within=3)
    margin = age().compare("Men", not_worse_by=2, higher_is_better=True)
    with pytest.raises(ts.InputError, match="not against a margin"):
        margin.p_values(correct_for="dunnett").frame  # noqa: B018


def test_a_margin_inside_strata_and_when_everybody_has_it() -> None:
    words = {"not_worse_by": 0.1, "higher_is_better": True}
    table = good().compare("Men", strata="half", **words).p_values()
    parts = [DATA[DATA["half"] == h] for h in ("First", "Second")]
    events = [[int(d[d["sex"] == s]["good"].sum()) for s in (2, 1)] for d in parts]
    sizes = [[int((d["sex"] == s).sum()) for s in (2, 1)] for d in parts]
    want = ts.stat.common_risk_difference(events, sizes, **words)
    assert p(table) == pytest.approx(want.p_value, rel=1e-12)
    all_of_them = ts.summary(DATA.assign(good=1), flags=GOOD, by="sex", levels=SEX)
    assert 0 < p(all_of_them.compare("Men", **words).p_values()) < 0.025


def test_a_margin_is_tested_in_every_line_of_a_column() -> None:
    words = {"not_worse_by": 0.1, "higher_is_better": True}
    base = ts.summary(DATA, "half", by="sex", levels=SEX)
    table = base.compare("Men", **words).p_values()
    assert table.tables["tests"]["level"].tolist() == ["First", "Second"]
    assert base.compare("Men").p_values().tables["tests"]["level"].tolist() == [None]


def test_a_method_with_its_own_test_reaches_the_p_value() -> None:
    chi = shares(ts.stat.chi_square).p_value
    score = shares(ts.stat.risk_difference, "miettinen-nurminen")
    table = good().compare("Men", method="miettinen-nurminen")
    assert p(table.p_values()) == pytest.approx(score.p_value, rel=1e-12)
    assert p(table.p_values("chi-square")) == pytest.approx(chi, rel=1e-12)
    # Newcombe has no test, so nothing changes
    newcombe = good().compare("Men", method="newcombe").p_values()
    assert p(newcombe) == pytest.approx(chi, rel=1e-12)
    # a method of the second measure says nothing about the first
    both = good().compare(
        "Men", ["difference (ci)", "odds ratio (ci)"], method={"difference": "newcombe"}
    )
    assert p(both.p_values()) == pytest.approx(chi, rel=1e-12)


def test_an_exact_shift_has_the_exact_test() -> None:
    few = DATA.groupby("sex").head(9)
    base = ts.summary(few, "age", by="sex", levels=SEX).stats("median")
    a, b = (few[few["sex"] == k]["age"] for k in (2, 1))
    exact = base.compare("Men", method="exact").p_values()
    assert p(exact) == pytest.approx(ts.stat.wilcoxon(a, b, "exact").p_value)
    assert "p-value: exact Wilcoxon rank sum test." in exact.notes
    plain = base.compare("Men").p_values()
    assert p(plain) == pytest.approx(ts.stat.wilcoxon(a, b).p_value)


def test_subgroups_have_the_same_test() -> None:
    words = {"not_worse_by": 0.1, "higher_is_better": True}
    table = good().compare("Men", **words).p_values().subgroups("half")
    want = shares(ts.stat.risk_difference, **words)
    assert f"p-value: {want.method[0].lower()}{want.method[1:]}." in table.notes
    assert not said(table, "p-value: Chi")


# ---- words that did nothing


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda: age().compare("Men", use="compared groups"), "use= .* adjust="),
        (lambda: age().compare("Men", weights="observed"), "weights= .* adjust="),
        (lambda: good().compare("Men", strata="half", use="all groups"), "use="),
        (lambda: age().p_values(weights="observed"), "weights= .* adjust="),
        (lambda: age().p_values(use="compared groups"), "use= .* adjust="),
        (
            lambda: good().compare("Men", adjust="age", weights="observed"),
            "weights= .* means",
        ),
        (lambda: good().compare("Men", "difference (ci), p"), r"\.p_values\(\)"),
        (lambda: age().compare("Men", "difference (p)"), r"\.p_values\(\)"),
        (lambda: age().p_values(covariance="ar(1)"), "covariance="),
        (lambda: ts.mmrm(covariance="foo"), "covariance= must be one of"),
        (lambda: ts.mmrm(df="foo"), "df= must be one of"),
    ],
)
def test_words_that_do_nothing_stop(make: Any, message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        str(make())


def test_words_of_a_model_still_work() -> None:
    three = ts.summary(DATA, "age", by="arm").stats("mean")
    for own in ({"adjust": ["time"]}, {"strata": ["half"]}):
        str(three.compare("A", use="compared groups", weights="observed", **own))
    str(good().compare("Men", adjust="age", use="compared groups"))


def test_fleming_harrington_needs_its_numbers() -> None:
    times = ts.survival(DATA, time="time", event={"event": 1}, by="sex", levels=SEX)
    with pytest.raises(ts.InputError, match="rho= and gamma="):
        str(times.p_values("fleming-harrington"))
    late = times.p_values("fleming-harrington", rho=0, gamma=1)
    assert p(late) != pytest.approx(p(times.p_values()))


# ---- the last step wins


def test_the_last_p_values_step_replaces_the_earlier_one() -> None:
    once = age().p_values("wilcoxon")
    twice = age().p_values(adjust="time").p_values("wilcoxon")
    assert twice.notes == once.notes
    assert len(twice.tables["tests"]) == 1
    assert str(twice) == str(once)
    two = age().compare("Men").p_values().compare("Men", adjust="time").p_values()
    assert len(two.tables["tests"]) == 2


# ---- two headings


def two(first: str, second: str) -> ts.Result:
    levels = SEX | {"half": ["First", "Second"]}
    return ts.summary(DATA, {"age": "Age"}, by=[first, second], levels=levels).stats(
        "mean"
    )


def test_a_comparison_inside_a_block_stands_in_the_block() -> None:
    table = two("sex", "half").compare("First").p_values()
    above = [c.spanners[0] for c in table._board.columns]
    assert above == ["Men"] * 4 + ["Women"] * 4
    assert [c.role for c in table._board.columns][:4] == ["group"] * 2 + ["effect", "p"]
    assert "Second" in tr.Report(table)._repr_html_()


def test_several_groups_inside_a_block_keep_their_order() -> None:
    levels = SEX | {"arm": ["A", "B", "C"]}
    base = ts.summary(DATA, "age", by=["sex", "arm"], levels=levels).stats("mean")
    columns = base.compare("A").p_values()._board.columns
    assert [c.spanners[0] for c in columns] == ["Men"] * 7 + ["Women"] * 7
    pairs = [(c.group.names[1], c.ref.names[1]) for c in columns if c.role == "effect"]
    assert pairs == [("B", "A"), ("C", "A")] * 2


def test_a_comparison_of_the_blocks_stands_behind_them() -> None:
    table = two("sex", "half").compare("Men")
    roles = [c.role for c in table._board.columns]
    assert roles == ["group"] * 4 + ["effect"] * 2
    tr.Report(table)._repr_html_()


def test_references_of_two_blocks_share_one_row() -> None:
    base = two("sex", "half")
    table = base.compare("First", place="below").p_values()
    rows = [r for r in table._board.rows if r.kind == "effect"]
    assert [r.label for r in rows] == ["Difference from First (95% CI)"]
    assert list(rows[0].cells) == ["Men | Second", "Women | Second"]
    tests = [r for r in table._board.rows if r.kind == "p"]
    assert [r.label for r in tests] == ["p-value"]
    assert list(tests[0].cells) == list(rows[0].cells)
    beside = base.compare("First").tables["comparisons"]
    assert table.tables["comparisons"]["estimate"].tolist() == pytest.approx(
        beside["estimate"].tolist()
    )


# ---- what the notes say


def test_the_mean_of_the_reference_from_the_first_model_is_said() -> None:
    three = ts.summary(DATA, "age", by="arm").stats("mean")
    own = three.compare("A", adjust="time", use="compared groups")
    first = "Adjusted mean of A: estimated in the first comparison that includes A."
    assert said(own, first)
    assert not said(three.compare("A", adjust="time"), "Adjusted mean of A")


def test_the_columns_of_a_model_without_compare_are_named() -> None:
    three = ts.summary(DATA, {"age": "Age"}, by="arm").stats("mean")
    [one] = said(three.p_values(adjust=["time"]), "p-value: analysis")
    assert "adjusted for time" in one
    [one] = said(good().p_values(strata=["half"]), "p-value: Cochran")
    assert "stratified by half" in one
    named = [n for n in age().compare("Men", adjust="time").p_values().notes]
    assert sum("time" in n for n in named) == 1


def test_the_rank_test_says_how_it_was_made() -> None:
    notes = [
        said(age().p_values("wilcoxon", **own), "p-value")[0]
        for own in ({}, {"method": "t"}, {"correction": False}, {"method": "exact"})
    ]
    assert len(set(notes)) == 4
    assert notes[0] == "p-value: Wilcoxon rank sum test."


def test_no_note_about_an_interval_that_is_not_there() -> None:
    assert not any("interval" in n for n in good().compare("Men", "difference").notes)
    assert any("interval" in n for n in good().compare("Men", "difference (ci)").notes)
    [kept] = said(
        good().compare("Men", "difference", strata="half"), "Difference in proportions"
    )
    assert "stratified by half" in kept and "interval" not in kept
    low = good().compare("Men", "difference: difference (ci low)")
    assert any("interval" in n for n in low.notes)


def test_two_rates_say_that_test_and_interval_differ() -> None:
    words = {"by": "sex", "levels": SEX, "time_at_risk": "time", "id": "id"}
    words |= {"time_unit": "days"}
    people = DATA.assign(id=np.arange(1, len(DATA) + 1))
    some = people.groupby("sex")["id"].head(5)
    events = pd.DataFrame({"id": some, "term": "x", "day": 1})
    table = ts.counts(events, ["term"], out_of=people, until="day", **words).stats(
        categories="rate"
    )
    note = "The test of the rates is exact but the interval is not"
    assert said(table.compare("Men").p_values(), note)
    exact = table.compare("Men", method="exact").p_values()
    assert not said(exact, note)
    assert not said(table.compare("Men"), note)
    log = table.compare("Men", method="log").p_values()
    assert "p-value: Wald test." in log.notes
    row = line(log.tables["comparisons"])
    z = np.log(row["estimate"]) / (
        np.log(row["conf_high"] / row["conf_low"]) / 3.919928
    )
    assert p(log) == pytest.approx(2 * stats.norm.sf(abs(z)), rel=1e-5)


def test_notes_on_intervals_read_as_english() -> None:
    ratio = ts.summary(DATA, "age", by="sex", levels=SEX).stats("geometric mean")
    assert (
        "Ratio of geometric means: t interval on the log scale, unequal variances."
        in ratio.compare("Men").notes
    )
    times = ts.survival(DATA, time="time", event={"event": 1}, by="sex", levels=SEX)
    table = times.compare("Men", "mean time ratio to 300 (ci)")
    assert "Ratio of mean times: Wald interval on the log scale." in table.notes
    odds = good().compare("Men", "odds ratio (ci)")
    assert "Odds ratio: Wald interval on the log scale." in odds.notes


def test_a_plain_table_explains_ne() -> None:
    few = pd.DataFrame({"g": ["a", "b", "b"], "x": [1.0, 2.0, 4.0]})
    table = ts.summary(few, "x", by="g").stats("mean (sd)")
    assert table.notes[-1] == "Abbreviation: NE, not estimable."
    assert "NE" not in str(table.stats("mean (sd)", no_value="").notes)
    assert "NE" not in str(ts.summary(few, "x").stats("mean (sd)").notes)
    dash = ts.summary(few, "x").stats("min - max", no_value="-")
    assert not said(dash, "-:")


# ---- subgroups


def test_subgroups_take_the_text_of_a_dictionary() -> None:
    table = (
        good().compare("Men").subgroups({"half": "Half of the data", "part": "Part"})
    )
    heads = [r.label for r in table._board.rows if r.kind == "heading"]
    assert heads == ["Half of the data", "Part"]
    with pytest.raises(ts.InputError, match="text"):
        str(good().compare("Men").subgroups({"half": ["First"]}))


def test_a_difference_without_its_statistic_says_what_is_missing() -> None:
    table = ts.summary(LUNG, "age", by="sex").stats("n")
    needs = {"difference": "mean", "median difference (ci)": "median",
             "mean ratio": "geometric mean"}  # fmt: skip
    for text, shown in needs.items():
        with pytest.raises(ts.InputError, match=f"Show it first: .stats.'{shown}'"):
            table.compare(1, text)
    with pytest.raises(ts.InputError, match="What fits"):
        table.compare(1, "odds ratio")


@pytest.mark.parametrize(
    ("said", "meant"),
    [
        ("event free", "event-free"), ("cumulative-percent", "cumulative %"),
        ("geomean", "geometric mean"), ("geo mean", "geometric mean"),
        ("geometric-mean (ci)", "geometric mean"),
    ],
)  # fmt: skip
def test_a_word_with_another_sign_between_its_parts_gets_the_right_hint(said, meant):
    # "event free" got the hint "event rate", which is another statistic.
    with pytest.raises(ts.InputError, match=f"Did you mean '{meant}'"):
        age().stats(said)


@pytest.mark.parametrize("said", ["standardized-difference (ci)", "difference-at-12"])
def test_the_error_of_a_measure_has_only_words_of_the_user(said):
    with pytest.raises(ts.InputError, match=f"'{re.escape(said)}' names no comp.*What"):
        age().compare("Men", said)
