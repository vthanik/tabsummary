"""Regression models on data where the calculation is hard.

Several hundred random data sets showed these cases. The values come from R
(``validation/derive/models_random.R``), from counts by hand, or from scipy.
The functions of ``ts.stat`` fit the models of ``.add_model()``.
"""

from __future__ import annotations

import math
import warnings
from typing import Any

import numpy as np
import pandas as pd
import pytest
from reference import ADAS, ARMS, HOME, LUNG, SEX, expected, line, same
from scipy import stats
from table_data import heading, only_page, row, stops

import tabsummary as ts

FILE = "models_random"
LIMITS = ("estimate", "conf_low", "conf_high")
NO_VALUE = "ignore::tabsummary.SummaryWarning"
"""The warning itself has a test of its own; here the numbers count."""


def data(name: str) -> pd.DataFrame:
    return pd.read_csv(HOME / f"data/{FILE}_{name}.csv")


def numbers(made: Any, *names: str, **where: Any) -> list[float]:
    """The numbers of a table, in the order of the names."""
    found = made.numbers
    for name, value in where.items():
        found = found[found[name] == value]
    return [float(line(found, statistic=name)["value"]) for name in names]


def fitted(row_: Any, test: str, *names: str) -> None:
    want = expected(FILE, test)
    for name in names:
        same(getattr(row_, name), want[name], f"{test}, {name}")


# ---- R


def test_counts_that_vary_a_little_more_than_poisson_allows() -> None:
    """The search for the dispersion ended at 0, where rounding hid the slope."""
    own = data("counts")
    fit = ts.stat.negative_binomial(own["n"], {"arm": own["arm"]})
    test = "weak overdispersion"
    fitted(next(r for r in fit.estimates if r.level == "B"), test,
           "estimate", "std_error")  # fmt: skip
    fitted(fit.fit, test, "log_likelihood")
    made = ts.table(own, one_row_per_subject=True).add_model(
        "negative binomial", value="n", predictors=["arm"], classes=["arm"],
        reference={"arm": "A"},
    )  # fmt: skip
    assert "Poisson model" not in " ".join(only_page(made).notes)


def test_a_year_near_2000_in_a_cox_model() -> None:
    """The climb under a hypothesis took steps of one size for all columns."""
    own = data("years")
    columns = {"arm": own["arm"], "year": own["year"]}
    fit = ts.stat.cox(own["days"], own["died"], columns, ["arm*year"],
                      ci="profile", test="likelihood ratio")  # fmt: skip
    want = expected(FILE, "cox years")
    assert len(fit.tests) == 3
    for one in fit.tests:
        same(one.statistic, want[f"{one.column} statistic"], one.column)
    fitted(next(r for r in fit.ratios if r.column == "arm*year"), "cox years",
           "conf_low", "conf_high")  # fmt: skip
    made = ts.table(own, one_row_per_subject=True).add_model(
        "cox", time="days", event={"died": 1}, predictors=["arm*year"],
        classes=["arm"], reference={"arm": "A"}, stats=["estimate (ci)", "p-value"],
        options={"ci": "profile", "test": "likelihood ratio"},
    )  # fmt: skip
    low, high = numbers(
        made, "hazard ratio ci low", "hazard ratio ci high", column="arm*year"
    )
    same(low, want["conf_low"], "low")
    same(high, want["conf_high"], "high")


def test_a_cox_model_that_stopped_too_early_climbs_on() -> None:
    """Some hazard ratios have no finite value, and the others were not at their best
    place: the tests and the likelihood came from there."""
    own = data("few").assign(dose=lambda d: d["dose"].astype(str))
    columns = {name: own[name] for name in ("year", "weight", "dose")}
    fit = ts.stat.cox(own["days"], own["died"], columns, ["year*weight*dose"],
                      strata=own["site"], ties="breslow")  # fmt: skip
    fitted(fit.fit, "cox few", "log_likelihood")
    last = next(t for t in fit.tests if t.column == "year*weight*dose")
    fitted(last, "cox few", "statistic")
    assert all(math.isnan(r.estimate) for r in fit.ratios)


def test_a_cox_model_whose_reference_has_no_event() -> None:
    """The two other treatments can still be compared with each other."""
    own = data("silent")
    columns = {"arm": own["arm"], "age": own["age"]}
    fit = ts.stat.cox(own["days"], own["died"], columns, means="arm")
    both = next(r for r in fit.differences if (r.level, r.reference) == ("C", "B"))
    fitted(both, "cox silent C against B", *LIMITS)
    fitted(next(r for r in fit.ratios if r.column == "age"), "cox silent age", *LIMITS)
    table = ts.table(own, one_row_per_subject=True).add_model(
        "cox", time="days", event={"died": 1}, predictors=["arm", "age"],
        classes=["arm"], reference={"arm": "A"},
    )  # fmt: skip
    with pytest.warns(ts.SummaryWarning, match="no effect of arm"):
        page = only_page(table)
    assert "NE" in row(page, "B") and "NE" in row(page, "C")
    want = expected(FILE, "cox silent age")
    for ours, name in zip(numbers(table, "hazard ratio", column="age"), LIMITS,
                          strict=False):  # fmt: skip
        same(ours, want[name], name)


def test_an_ordered_answer_that_one_level_tells_exactly() -> None:
    """Only that level has no odds ratio. Nothing at all was estimable."""
    own = data("pain")
    test = "ordinal told exactly"
    fit = ts.stat.ordinal(own["pain"], {"arm": own["arm"], "sex": own["sex"]})
    want = expected(FILE, test)
    for level in ("B", "M"):
        one = next(r for r in fit.estimates if r.level == level)
        for name in ("estimate", "std_error"):
            same(getattr(one, name), want[f"{level} {name}"], f"{level} {name}")
    fitted(fit.fit, test, "log_likelihood")
    made = ts.table(own, one_row_per_subject=True).add_model(
        "ordinal", value="pain", predictors=["arm", "sex"], classes=["arm", "sex"],
        reference={"arm": "A", "sex": "F"},
    )  # fmt: skip
    with pytest.warns(ts.SummaryWarning, match="Leave one out"):
        page = only_page(made)
    assert row(page, "C")[-2:] == ["NE", "NE"]
    (ours,) = numbers(made, "odds ratio", level="B")
    same(math.log(ours), want["B estimate"], "B")


def test_the_scale_of_counts_also_holds_with_a_group_without_an_event() -> None:
    """The likelihood ratio tests lost ``scale`` as soon as one had no event."""
    own = data("falls")
    fit = ts.stat.poisson(
        own["falls"], {"arm": own["arm"], "sex": own["sex"]}, scale="pearson",
        test="likelihood ratio",
    )  # fmt: skip
    one = next(t for t in fit.tests if t.column == "sex")
    want = expected(FILE, "scaled counts")["sex statistic"]
    same(one.statistic, want, "sex")
    made = ts.table(own, one_row_per_subject=True).add_model(
        "poisson", value="falls", predictors=["arm", "sex"], classes=["arm", "sex"],
        reference={"arm": sorted({*own["arm"]})[0], "sex": "F"},
        options={"scale": "pearson", "test": "likelihood ratio"}, stats=["p-value"],
    )  # fmt: skip
    with pytest.warns(ts.SummaryWarning):
        (p,) = numbers(made, "p", column="sex", kind="effect")
    assert p == pytest.approx(stats.chi2.sf(want[0], 1), rel=1e-5)


# ---- by hand


@pytest.mark.filterwarnings(NO_VALUE)
def test_rounding_does_not_hide_a_finite_odds_ratio() -> None:
    """Everybody in C has the highest answer, so C says nothing about the others: they
    are as without C. Rounding in the direction of C made them not estimable."""
    own = pd.DataFrame({
        "arm": ["A"] * 13 + ["B"] * 13 + ["C"] * 4,
        "sex": list("MMMMMMMFFFFMMFFMFMFFMFFFMFMFFM"),
        "pain": [int(x) for x in "111222211210202110010012122222"],
    })  # fmt: skip

    def made(rows: pd.DataFrame, column: str, level: str) -> float:
        table = ts.table(rows, one_row_per_subject=True).add_model(
            "ordinal", value="pain", predictors=["arm", "sex"],
            classes=["arm", "sex"], reference={"arm": "A", "sex": "F"},
        )  # fmt: skip
        return numbers(table, "odds ratio", column=column, level=level)[0]

    for column, level in (("arm", "B"), ("sex", "M")):
        want = made(own[own["arm"] != "C"], column, level)
        assert made(own, column, level) == pytest.approx(want, rel=1e-6)


@pytest.mark.filterwarnings(NO_VALUE)
def test_a_cell_where_everybody_has_the_event() -> None:
    """Type 3 of a main effect takes the mean over all cells of the interaction, so
    one cell without a finite odds ratio leaves it without a Wald test."""
    cells = {
        ("a", "x"): (6, 2), ("a", "y"): (5, 3), ("a", "z"): (4, 4),
        ("b", "x"): (3, 5), ("b", "y"): (2, 6), ("b", "z"): (0, 8),
    }  # fmt: skip
    rows = [
        (arm, part, event)
        for (arm, part), counts in cells.items()
        for event, n in enumerate(counts)
        for _ in range(n)
    ]
    own = pd.DataFrame(rows, columns=["arm", "part", "hit"])
    fit = ts.stat.logistic(own["hit"], {"arm": own["arm"], "part": own["part"]},
                           ["arm*part"])  # fmt: skip
    assert all(math.isnan(t.p_value) for t in fit.tests)
    assert [t.df for t in fit.tests] == [1, 2, 2]
    made = ts.table(own, one_row_per_subject=True).add_model(
        "logistic", event={"hit": 1}, predictors=["arm*part"],
        classes=["arm", "part"], reference={"arm": "a", "part": "x"},
    )  # fmt: skip
    (ours,) = numbers(made, "odds ratio", column="arm*part", level="b * y")
    assert ours == pytest.approx((6 / 2) / (3 / 5) / ((5 / 3) / (2 / 6)))


def test_firth_with_one_subject_in_a_class() -> None:
    """The steps jumped from one side of the best place to the other for ever. For one
    column Firth adds half an event and half a subject without one to each class."""
    events = {"A": (0, 1), "B": (10, 14), "C": (5, 12), "D": (5, 6)}
    rows = [(k, int(i < e)) for k, (e, n) in events.items() for i in range(n)]
    data = pd.DataFrame(rows, columns=["arm", "hit"])
    made = ts.table(data, one_row_per_subject=True).add_model(
        "logistic", event={"hit": 1}, predictors=["arm"], classes=["arm"],
        reference={"arm": "A"}, options={"method": "firth"},
    )  # fmt: skip
    for level in "BCD":
        e, n = events[level]
        want = (e + 0.5) / (n - e + 0.5) / (0.5 / 1.5)
        assert numbers(made, "odds ratio", level=level)[0] == pytest.approx(want)


def test_events_of_a_count_are_their_sum() -> None:
    """The rows with a count of exactly 1 were counted."""
    own = pd.DataFrame({
        "arm": ["a", "a", "a", "b", "b", "b", "b", "a"],
        "sex": ["f", "f", "m", "f", "m", "m", "f", "m"],
        "falls": [2, 1, 3, 1, 4, 0, 5, 2],
    })  # fmt: skip
    made = ts.table(own, one_row_per_subject=True).add_model(
        "poisson", value="falls", predictors=["arm*sex"], classes=["arm", "sex"],
        reference={"arm": "a", "sex": "f"},
    )  # fmt: skip
    page = only_page(made)
    assert row(page, "a")[:2] == ["2", "3"]  # women only: the reference of sex
    assert row(page, "b")[:2] == ["2", "6"]
    assert row(page, "m")[:2] == ["2", "5"]  # in treatment a


def test_a_limit_of_a_ratio_without_an_end_prints_short() -> None:
    """It had 40 digits and more. PROC LOGISTIC prints >999.999."""
    own = pd.DataFrame({"dose": [i / 100 for i in range(20)] * 2, "hit": [0, 1] * 20})
    own.loc[own["dose"] > 0.13, "hit"] = 1
    made = ts.table(own, one_row_per_subject=True).add_model(
        "logistic", event={"hit": 1}, predictors=["dose"]
    )
    assert numbers(made, "odds ratio ci high")[0] > 1e9
    shown = next(c for _, cells in only_page(made).rows for c in cells if "(" in c)
    assert shown.endswith(", >999.99)")


def test_a_column_with_the_sign_of_an_interaction_in_its_name() -> None:
    """The message said that there is no column 'T'."""
    own = pd.DataFrame({"T:C ratio": [1.5, 2.5, 3.0, 4.5], "change": [1, 2, 2, 4]})
    stops(
        lambda: ts.table(own, one_row_per_subject=True).add_model(
            "linear", value="change", predictors=["T:C ratio"]
        ),
        "'T:C ratio'",
        "':' in its name",
    )


# ---- options of R and SAS reach the model

BIRTH = pd.read_csv(HOME / "data/models_birth.csv")
INSURE = pd.read_csv(HOME / "data/models_insure.csv")
WINE = pd.read_csv(HOME / "data/models_wine.csv")
RATIO = {"ci": "profile", "test": "likelihood ratio"}


@pytest.mark.parametrize(
    ("kind", "options"),
    [
        ("logistic", {"method": "firth"}),
        ("logistic", RATIO),
        ("cox", {"ties": "breslow"}),
        ("cox", RATIO),
        ("ordinal", RATIO),
        ("poisson", {"scale": "pearson"}),
        ("negative binomial", {"test": "likelihood ratio"}),
    ],
)
def test_options_reach_the_model(kind: str, options: dict[str, Any]) -> None:
    """The functions of ``ts.stat`` have their own tests against R."""
    frame, said, outcome, columns = {
        "logistic": (BIRTH, {"event": {"low": 1}}, ["low"], ["age", "lwt"]),
        "ordinal": (WINE, {"value": "rating"}, ["rating"], ["judge"]),
        "cox": (LUNG, {"time": "time", "event": {"event": 1}}, ["time", "event"],
                ["age"]),
        "poisson": (INSURE, {"value": "c"}, ["c"], ["age"]),
        "negative binomial": (INSURE, {"value": "c"}, ["c"], ["age"]),
    }[kind]  # fmt: skip
    frame = frame.assign(**{c: frame[c] + 0.5 for c in columns})
    made = ts.table(frame, one_row_per_subject=True).add_model(
        kind, predictors=columns, options=options, **said
    )
    function = getattr(ts.stat, kind.replace(" ", "_"))
    y, x = [frame[c] for c in outcome], {c: frame[c] for c in columns}
    own, plain = function(*y, x, **options), function(*y, x)
    for ratio, test in zip(own.ratios, own.tests, strict=True):
        found = made.numbers.query(f"column == '{ratio.column}'").set_index("statistic")
        name = found.index[found["value"].notna() & (found.index != "n")]
        name = next(x for x in name if x.endswith("ratio"))
        for ending, want in (("", ratio.estimate), (" ci low", ratio.conf_low),
                             (" ci high", ratio.conf_high)):  # fmt: skip
            assert found.loc[f"{name}{ending}", "value"] == pytest.approx(want)
        assert found.loc["p", "value"] == pytest.approx(test.p_value)
    changed = [r.as_dict() for r in own.ratios] != [r.as_dict() for r in plain.ratios]
    assert changed or own.tests != plain.tests


def test_adjusted_means_weigh_as_in_the_data() -> None:
    """Least squares by hand. Half and half, or as often as in the data (OM of SAS)."""
    own = ADAS.assign(old=np.where(ADAS["site"] > 703, "yes", "no"))
    x = np.c_[np.ones(len(own)), own["arm"] == "Low", own["arm"] == "High",
              own["old"] == "yes"]  # fmt: skip
    b = np.linalg.lstsq(x.astype(float), own["change"], rcond=None)[0]
    for weights, share in (("equal", 0.5), ("observed", (own["old"] == "yes").mean())):
        made = ts.table(own, one_row_per_subject=True).add_model(
            "linear", value="change", predictors=["arm", "old"],
            classes=["arm", "old"], reference={"arm": "Placebo", "old": "no"},
            show="arm", stats=["mean (ci)"], options={"weights": weights},
        )  # fmt: skip
        (ours,) = numbers(made, "mean", level="High")
        assert ours == pytest.approx(b[0] + b[2] + share * b[3], abs=1e-9)


def test_means_of_an_interaction() -> None:
    """A mean of each cell at the mean of ``base``, from least squares by hand."""
    own = ADAS.assign(old=np.where(ADAS["site"] > 703, "B", "A"))
    made = ts.table(own, one_row_per_subject=True, levels={"arm": ARMS}).add_model(
        "linear", value="change", predictors=["arm*old", "base"],
        classes=["arm", "old"], reference={"arm": "Placebo", "old": "A"},
        show=["arm*old"], stats=["mean (ci)"],
    )  # fmt: skip
    cells = [(a, o) for a in ARMS for o in "AB"]
    x = np.array([(own["arm"] == a) & (own["old"] == o) for a, o in cells], float)
    x = np.c_[x.T, own["base"] - own["base"].mean()]
    want = np.linalg.lstsq(x, own["change"], rcond=None)[0]
    for (arm, old), mean in zip(cells, want, strict=False):
        (ours,) = numbers(made, "mean", level=f"{arm} * {old}")
        assert ours == pytest.approx(mean)


def test_a_cox_model_with_two_strata() -> None:
    """``coxph(... + strata(ecog, part))`` of R."""
    made = ts.table(LUNG, one_row_per_subject=True, levels=SEX).add_model(
        "cox", time="time", event={"event": 1}, predictors=["sex", "age"],
        classes=["sex"], reference={"sex": "Men"}, options={"strata": ["ecog", "part"]},
    )  # fmt: skip
    want = expected("tables", "hazard ratio two strata")
    found = numbers(made, "hazard ratio", "hazard ratio ci low", "hazard ratio ci high",
                    "p", column="sex", level="Women")  # fmt: skip
    for ours, name in zip(found, (*LIMITS, "p_value"), strict=True):
        same(ours, want[name], name)
    assert "Stratified by ecog and part." in only_page(made).notes


def test_an_event_of_several_values() -> None:
    made = ts.table(BIRTH, one_row_per_subject=True).add_model(
        "logistic", event={"race": ["black", "other"]}, predictors=["age"]
    )
    page = only_page(made)
    some = str((BIRTH["race"] != "white").sum())
    assert some in page.rows[0][1]


# ---- classes, values and words


def low(frame: pd.DataFrame = BIRTH, **more: Any) -> Any:
    levels = more.pop("levels", None)
    said: dict[str, Any] = {
        "event": {"low": 1}, "predictors": ["age", "race", "smoke"],
        "classes": ["race", "smoke"], "reference": {"race": "white", "smoke": "no"},
    }  # fmt: skip
    return ts.table(frame, one_row_per_subject=True, levels=levels).add_model(
        "logistic", **{**said, **more}
    )


def cells(table: Any) -> dict[str, list[str]]:
    return {label.strip(): list(own) for label, own in only_page(table).rows}


def test_names_of_columns_do_not_matter() -> None:
    """Not even those that the table uses itself."""
    names = {"race": "n", "smoke": "p", "age": "estimate", "low": "level"}
    table = ts.table(BIRTH.rename(columns=names), one_row_per_subject=True,
                     labels={v: k for k, v in names.items()})  # fmt: skip
    made = table.add_model(
        "logistic", event={"level": 1}, predictors=["estimate", "n", "p"],
        classes=["n", "p"], reference={"n": "white", "p": "no"},
    )  # fmt: skip
    assert cells(made) == cells(low())


def test_codes_with_names_are_the_same_classes() -> None:
    code = BIRTH["race"].map({"white": 1, "black": 2, "other": 3})
    made = low(
        BIRTH.assign(race=code), levels={"race": {"white": 1, "black": 2, "other": 3}},
        reference={"race": "white", "smoke": "no"},
    )  # fmt: skip
    assert cells(made) == cells(low(levels={"race": ["white", "black", "other"]}))


def test_yes_and_no_as_true_and_false() -> None:
    own = low(
        BIRTH.assign(smoke=BIRTH["smoke"] == "yes"),
        reference={"race": "white", "smoke": False},
    )
    (ours,) = numbers(own, "odds ratio", column="smoke")
    (want,) = numbers(low(), "odds ratio", column="smoke")
    assert ours == pytest.approx(want, rel=1e-9)


def test_a_class_that_levels_leaves_out_is_not_in_the_model() -> None:
    made = low(levels={"race": ["white", "black"]})
    assert cells(made) == cells(low(BIRTH[BIRTH["race"] != "other"]))
    said = " ".join(only_page(made).notes)
    assert "122 of 189 subjects" in said and "67" in said


def test_a_group_without_an_event_is_named() -> None:
    none = BIRTH.assign(low=BIRTH["low"].where(BIRTH["race"] != "black", 0))
    with pytest.warns(ts.SummaryWarning):
        page = only_page(low(none))
    assert row(page, "black")[:3] == ["26", "0", "NE"]
    assert any("Not estimable: race 'black'" in n for n in page.notes)
    home = BIRTH.assign(low=BIRTH["low"].where(BIRTH["race"] != "white", 0))
    with pytest.warns(ts.SummaryWarning):
        page = only_page(low(home))
    assert (
        "race 'white': none of the subjects had the event. It is the reference, so no "
        "effect of race is estimable."
    ) in page.notes


def test_an_empty_event_is_not_a_no() -> None:
    """130 empty cells: nobody says that they mean no."""
    own = BIRTH.assign(low=BIRTH["low"].map({1: "Y", 0: None}))
    stops(lambda: low(own, event={"low": "Y"}), "59", "130", "empty")


def test_an_order_is_needed_for_ordered_answers() -> None:
    table = ts.table(BIRTH, one_row_per_subject=True)
    said: dict[str, Any] = {"value": "race", "predictors": ["age"]}
    stops(lambda: table.add_model("ordinal", **said), "order", "levels=")


def test_subjects_of_the_study_stand_in_a_cox_model() -> None:
    """Age and sex come from the subjects, the time from the records."""
    people = pd.DataFrame({
        "id": range(228), "sex": np.resize([1, 2, 1], 228), "arm": "A",
        "age": np.resize(np.arange(40, 81), 228),
    })  # fmt: skip
    people.loc[200:, "arm"] = None
    times = pd.DataFrame({"id": range(228), "t": np.resize(np.arange(1, 58), 228)})
    times["x"] = np.resize([0, 1, 1, 0, 1], 228)
    said: dict[str, Any] = {
        "time": "t", "event": {"x": 1}, "predictors": ["sex", "age"],
        "classes": ["sex"], "reference": {"sex": 1},
    }  # fmt: skip
    study = ts.subject_data(people, id="id", by="arm", where={"arm": "A"})
    joined = times.merge(people[people["arm"] == "A"], on="id")
    made = study.table(times).add_model("cox", **said)
    own = ts.table(joined, id="id").add_model("cox", **said)
    assert cells(made) == cells(own)
    fit = ts.stat.cox(joined["t"], joined["x"], {"sex": joined["sex"].astype(str),
                      "age": joined["age"]})  # fmt: skip
    (ours,) = numbers(made, "hazard ratio", column="age")
    assert ours == pytest.approx(next(r for r in fit.ratios if r.column == "age")
                                 .estimate)  # fmt: skip


# ---- decimals


def test_a_slope_has_the_decimals_that_it_needs() -> None:
    """Differences between slopes are small: -0.04 is not "0.0"."""
    made = ts.table(ADAS, one_row_per_subject=True, levels={"arm": ARMS}).add_model(
        "linear", value="change", predictors=["arm*base"], classes=["arm"],
        reference={"arm": "Placebo"},
    )  # fmt: skip
    found = made.numbers
    own = found[(found["column"] == "arm*base") & (found["statistic"] == "difference")]
    assert len(own) == 2
    for value, text in zip(own["value"], own["text"], strict=True):
        assert float(text) == pytest.approx(value, rel=0.05)
        assert len(text.partition(".")[2]) >= 2


def test_adjusted_rates_have_the_decimals_that_they_need() -> None:
    made = ts.table(INSURE, one_row_per_subject=True).add_model(
        "poisson", value="c", predictors=["car"], classes=["car"],
        reference={"car": "small"}, options={"exposure": "n"}, stats=["mean (ci)"],
    )  # fmt: skip
    for car, own in INSURE.groupby("car"):
        found = made.numbers.query(f"level == '{car}'")
        text = found[~found["statistic"].str.contains("ci")]["text"].iloc[-1]
        assert float(text) == pytest.approx(own["c"].sum() / own["n"].sum(), rel=0.01)


def test_headings_of_a_model_of_logarithms() -> None:
    """The ratio of two geometric means of the same subjects, by hand."""
    own = pd.DataFrame({
        "subject": [f"S{i}" for i in range(6) for _ in "12"],
        "drug": ["Ref", "Test", "Test", "Ref"] * 3,
        "auc": [63.1, 70.1, 49.8, 47.4, 92.9, 91.8, 77.0, 69.8, 132, 128, 98, 91],
    })  # fmt: skip
    made = ts.table(own, id="subject").add_model(
        "linear", value="auc", predictors=["subject", "drug"],
        classes=["subject", "drug"], reference={"drug": "Ref"}, show="drug", log=True,
        stats=["mean (90% ci)", "estimate (90% ci)"],
    )  # fmt: skip
    logs = own.assign(auc=np.log(own["auc"])).pivot(index="subject", columns="drug")
    apart = logs["auc", "Test"] - logs["auc", "Ref"]
    (ratio, low_, high) = numbers(
        made, "mean ratio", "mean ratio ci low", "mean ratio ci high"
    )
    # one period effect is not in the model, so it is the paired t interval
    half = stats.t.ppf(0.95, 5) * apart.std() / math.sqrt(6)
    assert [math.log(x) for x in (ratio, low_, high)] == pytest.approx(
        [apart.mean(), apart.mean() - half, apart.mean() + half]
    )
    shown = [heading(c)[-1] for c in only_page(made).columns]
    assert "Adjusted geometric mean (90% CI)" in shown
    assert "Mean ratio (90% CI)" in shown


def test_no_warning_without_a_reason() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert only_page(low()).rows
