"""What several hundred random data sets showed about ``ts.model``, against R.

The numbers come from ``validation/derive/models_random.R``.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd
import pytest
from reference import HOME, check, expected, line, same, text

import tabsummary as ts

FILE = "models_random"


def data(name: str) -> pd.DataFrame:
    return pd.read_csv(HOME / f"data/{FILE}_{name}.csv")


def test_counts_that_vary_a_little_more_than_poisson_allows() -> None:
    """The search for the dispersion ended at 0, where rounding hid the slope."""
    made = ts.model(
        data("counts"), kind="negative binomial", value="n", predictors=["arm"]
    )
    row = line(made.tables["estimates"], level="B")
    check(row, FILE, "weak overdispersion", "estimate", "std_error")
    check(line(made.tables["fit"]), FILE, "weak overdispersion", "log_likelihood")
    assert "Poisson model" not in str(made)


def test_a_year_near_2000_in_a_cox_model() -> None:
    """The climb under a hypothesis took steps of one size for all columns."""
    words: dict[str, Any] = {
        "time": "days", "event": {"died": 1}, "predictors": ["arm*year"],
    }  # fmt: skip
    made = ts.model(
        data("years"), kind=ts.cox(test="likelihood ratio", ci="profile"), **words
    )
    want = expected(FILE, "cox years")
    for row in made.tables["tests"].to_dict("records"):
        name = f"{row['column']} statistic"
        same(row["statistic"], want[name], name)
    row = line(made.tables["hazard ratios"], column="arm*year")
    check(row, FILE, "cox years", "conf_low", "conf_high")


def test_a_cox_model_that_stopped_too_early_climbs_on() -> None:
    """Some hazard ratios have no finite value, and the others were not at their best
    place: the tests and the likelihood came from there."""
    with pytest.warns(ts.SummaryWarning, match="Not estimable"):
        made = ts.model(
            data("few").assign(dose=lambda d: d["dose"].astype(str)),
            kind=ts.cox(ties="breslow"), time="days", event={"died": 1},
            strata="site", predictors=["year*weight*dose"],
        )  # fmt: skip
        found = made.tables
    check(line(found["fit"]), FILE, "cox few", "log_likelihood")
    check(line(found["tests"], column="year*weight*dose"), FILE, "cox few", "statistic")
    assert found["hazard ratios"]["estimate"].isna().all()


def test_a_cox_model_whose_reference_has_no_event() -> None:
    """The two other arms can still be compared with each other."""
    with pytest.warns(ts.SummaryWarning, match="no effect of arm"):
        found = ts.model(
            data("silent"), kind="cox", time="days", event={"died": 1},
            predictors=["arm", "age"], means="arm",
        ).tables  # fmt: skip
    names = ("estimate", "conf_low", "conf_high")
    both = line(found["differences"], level="C", reference="B")
    check(both, FILE, "cox silent C against B", *names)
    check(line(found["hazard ratios"], column="age"), FILE, "cox silent age", *names)
    for level in "BC":
        assert math.isnan(line(found["hazard ratios"], level=level)["estimate"])


def test_rounding_does_not_hide_a_finite_odds_ratio() -> None:
    """Everybody in C has the highest answer, so C says nothing about the others: they
    are as without C. Rounding in the direction of C made them not estimable."""
    table = pd.DataFrame(
        {
            "arm": ["A"] * 13 + ["B"] * 13 + ["C"] * 4,
            "sex": list("MMMMMMMFFFFMMFFMFMFFMFFFMFMFFM"),
            "pain": [int(x) for x in "111222211210202110010012122222"],
        }
    )
    with pytest.warns(ts.SummaryWarning, match="Not estimable"):
        every, rest = (
            ts.model(d, kind="ordinal", value="pain", predictors=["arm", "sex"]).tables[
                "odds ratios"
            ]
            for d in (table, table[table["arm"] != "C"])
        )
    for column in ("arm", "sex"):
        level = {"arm": "B", "sex": "M"}[column]
        wanted = line(rest, column=column, level=level)["estimate"]
        found = line(every, column=column, level=level)["estimate"]
        assert found == pytest.approx(wanted, rel=1e-6)


def test_a_cell_where_everybody_has_the_event() -> None:
    """Type 3 of a main effect takes the mean over all cells of the interaction, so
    one cell without a finite odds ratio leaves it without a Wald test. A number came
    out: that of another question, about the other cells."""
    made = {
        ("a", "x"): (6, 2), ("a", "y"): (5, 3), ("a", "z"): (4, 4),
        ("b", "x"): (3, 5), ("b", "y"): (2, 6), ("b", "z"): (0, 8),
    }  # fmt: skip
    rows = [
        (arm, sex, event)
        for (arm, sex), counts in made.items()
        for event, n in enumerate(counts)
        for _ in range(n)
    ]
    table = pd.DataFrame(rows, columns=["arm", "part", "hit"])
    with pytest.warns(ts.SummaryWarning, match="firth"):
        found = ts.model(
            table, kind="logistic", event={"hit": 1}, predictors=["arm*part"]
        ).tables
    assert found["tests"]["p_value"].isna().all()
    assert list(found["tests"]["df"]) == [1, 2, 2]
    kept = line(found["odds ratios"], column="arm*part", level="b * y")
    assert kept["estimate"] == pytest.approx((6 / 2) / (3 / 5) / ((5 / 3) / (2 / 6)))


@pytest.mark.filterwarnings("ignore")
def test_a_predictor_that_tells_every_event() -> None:
    """No coefficient is left, and every row got the expected proportion 0.5."""
    table = pd.DataFrame({"arm": ["a"] * 6 + ["b"] * 6, "hit": [0] * 6 + [1] * 6})
    found = ts.model(
        table, kind="logistic", event={"hit": 1}, predictors=["arm"], fitted=True
    ).tables
    assert found["fitted"][["expected", "residual"]].isna().all(None)
    assert found["tests"]["p_value"].isna().all()


def test_an_ordered_answer_that_one_level_tells_exactly() -> None:
    """Only that level has no odds ratio. Nothing at all was estimable."""
    with pytest.warns(ts.SummaryWarning, match="Leave one out"):
        made = ts.model(
            data("pain"), kind="ordinal", value="pain", predictors=["arm", "sex"]
        )
        found = made.tables
    want = expected(FILE, "ordinal told exactly")
    for level in ("B", "M"):
        row = line(found["estimates"], level=level)
        for name in ("estimate", "std_error"):
            same(row[name], want[f"{level} {name}"], f"{level} {name}")
    check(line(found["fit"]), FILE, "ordinal told exactly", "log_likelihood")
    assert pd.isna(line(found["odds ratios"], level="C")["estimate"])
    tests = found["tests"].set_index("column")["p_value"]
    assert pd.isna(tests["arm"])
    assert tests["sex"] == pytest.approx(line(found["estimates"], level="M")["p_value"])
    assert "Not estimable: arm 'C'" in " ".join(str(made).split())


def test_events_of_a_count_with_an_interaction_are_the_sum() -> None:
    """The rows with a count of exactly 1 were counted."""
    table = pd.DataFrame(
        {"arm": ["a", "a", "a", "b", "b", "b", "b", "a"],
         "sex": ["f", "f", "m", "f", "m", "m", "f", "m"],
         "falls": [2, 1, 3, 1, 4, 0, 5, 2]}
    )  # fmt: skip
    made = ts.model(table, kind="poisson", value="falls", predictors=["arm*sex"])
    shown = {row[0].strip(): row[1:3] for row in text(made)}
    assert shown["a"] == ["2", "3"]  # women only: the reference of sex
    assert shown["b"] == ["2", "6"]
    assert shown["m"] == ["2", "5"]  # in arm a


def test_alone_has_a_row_for_each_predictor_only() -> None:
    """An intercept of each model stood there too, without the name of its model."""
    words: dict[str, Any] = {"predictors": ["arm", "sex"], "alone": True}
    linear = ts.model(data("pain"), kind="linear", value="pain", **words)
    assert list(linear.tables["alone"]["column"]) == ["arm", "arm", "sex"]


def test_a_limit_of_a_ratio_without_an_end_prints_short() -> None:
    """It had 40 digits and more, and the table had no room for anything else.
    PROC LOGISTIC prints >999.999."""
    table = pd.DataFrame({"dose": [i / 100 for i in range(20)] * 2, "hit": [0, 1] * 20})
    table.loc[table["dose"] > 0.13, "hit"] = 1
    made = ts.model(table, kind="logistic", event={"hit": 1}, predictors=["dose"])
    row = line(made.tables["odds ratios"])
    assert row["conf_high"] > 1e9
    assert text(made)[0][3].endswith(", >999.99)")
    assert text(made.stats("OR: {odds ratio:.3g}"))[0][1] == ">999"


def test_a_column_with_the_sign_of_an_interaction_in_its_name() -> None:
    """The message said that there is no column 'T'."""
    table = pd.DataFrame({"T:C ratio": [1.5, 2.5, 3.0, 4.5], "change": [1, 2, 2, 4]})
    with pytest.raises(ts.InputError, match="'T:C ratio' has a ':' in its name"):
        ts.model(table, kind="linear", value="change", predictors=["T:C ratio"])


def test_the_scale_of_counts_also_holds_with_an_arm_without_an_event() -> None:
    """The likelihood ratio tests lost ``scale=`` as soon as one arm had no event."""
    with pytest.warns(ts.SummaryWarning, match="rate_ratio"):
        found = ts.model(
            data("falls"), kind=ts.poisson(scale="pearson", test="likelihood ratio"),
            value="falls", predictors=["arm", "sex"],
        ).tables  # fmt: skip
    want = expected(FILE, "scaled counts")["sex statistic"]
    same(line(found["tests"], column="sex")["statistic"], want, "sex")


def test_firth_with_one_subject_in_a_level() -> None:
    """The steps jumped from one side of the best place to the other for ever. For one
    category Firth adds half an event and half a subject without one to each level."""
    events = {"A": (0, 1), "B": (10, 14), "C": (5, 12), "D": (5, 6)}
    rows = [(k, int(i < e)) for k, (e, n) in events.items() for i in range(n)]
    found = ts.model(
        pd.DataFrame(rows, columns=["arm", "hit"]), kind=ts.logistic(method="firth"),
        event={"hit": 1}, predictors=["arm"],
    ).tables["odds ratios"]  # fmt: skip
    for level in "BCD":
        e, n = events[level]
        wanted = (e + 0.5) / (n - e + 0.5) / (0.5 / 1.5)
        assert line(found, level=level)["estimate"] == pytest.approx(wanted, rel=1e-8)
