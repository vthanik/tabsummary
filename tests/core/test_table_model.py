"""``.add_model()``: the estimates of a regression model, one row for each class.

One comparison is small enough for a pocket calculator, the change of nine subjects:

    Placebo  1 2 3 4       mean 2.5   sum of squares  5.0
    Drug     3 5 6 8 9     mean 6.2   sum of squares 22.8

    variance (5 + 22.8) / 7 = 3.971, SE sqrt(3.971 * (1/4 + 1/5)) = 1.337
    t(0.975, 7) = 2.3646: from 3.7 - 3.161 = 0.539 to 6.861

All other numbers are those of R and SAS in ``validation/expected``.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from pilot import pilot
from reference import ADAS, ARMS, HOME, LUNG, VISITS, expected, same
from scipy import stats
from table_data import (
    SUBJECTS,
    cell,
    everything,
    heading,
    only_page,
    row,
    safety,
    stops,
)
from test_table_label import printed

import tabsummary as ts

BIRTH = pd.read_csv(HOME / "data/models_birth.csv")
INSURE = pd.read_csv(HOME / "data/models_insure.csv")
WINE = pd.read_csv(HOME / "data/models_wine.csv")
AUC = pd.read_csv(HOME / "data/models_auc.csv")

SCORES = SUBJECTS[SUBJECTS["safe"] == "Y"].assign(
    score=[1, 2, 3, 4, 3, 5, 6, 8, 9], better=[0, 1, 0, 1, 0, 1, 1, 1, 0]
)
"""Better: Placebo 2 of 4, Drug 3 of 5."""
ARM: dict[str, Any] = {
    "predictors": ["arm"], "classes": ["arm"], "reference": {"arm": "Placebo"},
}  # fmt: skip
SAID = {"value": "score", **ARM}
BETTER = {"event": {"better": 1}, **ARM}


def plain(data: Any = SCORES, **words: Any) -> Any:
    return ts.table(data, id="id", **{"levels": {"arm": ["Placebo", "Drug"]}, **words})


def linear(**said: Any) -> Any:
    return plain().add_model("linear", **{**SAID, **said})


def shown(page: Any) -> list[tuple[str, list[str]]]:
    return [
        (label.strip(), [" ".join(x.replace("\u2007", "").split()) for x in cells])
        for label, cells in page.rows
        if label.strip()
    ]


def headings(page: Any) -> list[str]:
    return [" ".join(heading(c)).strip() for c in page.columns]


# ---- the rows and the columns


def test_the_default_columns() -> None:
    page = only_page(linear())
    assert headings(page) == ["n", "Difference (95% CI)", "p-value"]
    assert shown(page) == [
        ("arm", ["", "", ""]),
        ("Placebo", ["4", "reference", ""]),
        ("Drug", ["5", "3.7 (0.5, 6.9)", "0.028"]),
    ]


def test_means_and_errors_and_two_intervals() -> None:
    page = only_page(
        linear(
            stats=["mean (se)", "estimate (90% ci)", "estimate (ci)", "estimate (se)"]
        )
    )
    assert headings(page) == [
        "Adjusted mean (SE)", "Difference (90% CI)", "Difference (95% CI)",
        "Difference (SE)",
    ]  # fmt: skip
    # sqrt(3.971 / 4) = 0.996, sqrt(3.971 / 5) = 0.891; t(0.95, 7) = 1.8946
    assert shown(page)[1:] == [
        ("Placebo", ["2.5 (1.00)", "reference", "", ""]),
        ("Drug", ["6.2 (0.89)", "3.7 (1.2, 6.2)", "3.7 (0.5, 6.9)", "3.7 (1.34)"]),
    ]


def test_events_and_an_odds_ratio() -> None:
    page = only_page(plain().add_model("logistic", **BETTER))
    assert headings(page) == ["n", "Events", "Odds ratio (95% CI)", "p-value"]
    # (3 / 2) / (2 / 2) = 1.5, SE of its logarithm sqrt(1/3 + 1/2 + 1/2 + 1/2) = 1.354
    low, high = (1.5 * math.exp(x * 1.959964 * math.sqrt(11 / 6)) for x in (-1, 1))
    assert row(page, "Drug")[:3] == ["5", "3", f"1.50 ({low:.2f}, {high:.2f})"]
    assert row(page, "Placebo") == ["4", "2", "reference", ""]
    said = plain().add_model("logistic", **BETTER, stats=["events (%)", "mean"])
    assert shown(only_page(said))[1:] == [
        ("Placebo", ["2 (50.0)", "50.0"]), ("Drug", ["3 (60.0)", "60.0"]),
    ]  # fmt: skip


def test_your_own_names_of_the_columns() -> None:
    page = only_page(linear(stats={"Estimate": "{estimate:.3f}", "SE": "{se:.4f}"}))
    assert headings(page) == ["Estimate", "SE"]
    assert row(page, "Drug") == ["3.700", "1.3368"]


def test_a_label_stands_above_the_rows_and_each_predictor_keeps_its_name() -> None:
    assert [x for x, _ in shown(only_page(linear(label="Score")))] == [
        "Score", "arm", "Placebo", "Drug",
    ]  # fmt: skip
    several = plain().add_model(
        "linear", value="score", predictors=["arm", "weight"], classes=["arm"],
        reference={"arm": "Placebo"}, label="Model 1",
    )  # fmt: skip
    page = only_page(several)
    assert [x for x, _ in shown(page)] == [
        "Model 1", "arm", "Placebo", "Drug", "weight",
    ]  # fmt: skip
    number = plain().add_model(
        "linear", value="score", predictors="weight", label="Weight (kg)"
    )
    assert shown(only_page(number))[0] == ("Weight (kg)", ["", "", ""])
    assert [x for x, _ in shown(only_page(number))] == ["Weight (kg)", "weight"]


def test_a_label_stands_above_all_models_of_one_step() -> None:
    both = {**SAID, "predictors": ["arm", "weight"]}
    page = only_page(
        plain().add_model("linear", **both, estimates="crude", label="Crude")
    )
    assert [x for x, _ in shown(page)] == ["Crude", "arm", "Placebo", "Drug", "weight"]


def test_no_label_where_the_model_has_more_than_one_predictor_stops() -> None:
    both = {**SAID, "predictors": ["arm", "weight"]}
    stops(lambda: plain().add_model("linear", **both, label=False), "label=False")


def test_the_other_terms_are_named() -> None:
    page = only_page(linear(predictors=["arm", "weight", "sex"],
                            classes=["arm", "sex"], show=["arm"]))  # fmt: skip
    assert [x for x, _ in shown(page)] == ["arm", "Placebo", "Drug"]
    assert "Other terms in the model: weight, sex." in page.notes


def test_the_logarithm_gives_ratios() -> None:
    page = only_page(linear(log=True, stats=["mean", "estimate"]))
    assert headings(page) == ["Adjusted geometric mean", "Mean ratio"]
    placebo, drug = 24 ** (1 / 4), (3 * 5 * 6 * 8 * 9) ** (1 / 5)
    assert row(page, "Placebo") == [f"{placebo:.1f}", "reference"]
    assert row(page, "Drug") == [f"{drug:.1f}", f"{drug / placebo:.2f}"]


def test_the_logarithm_with_a_number_gives_a_slope() -> None:
    data = pd.DataFrame({"id": range(6), "dose": np.log([1, 1, 2, 2, 4, 4]),
                         "auc": [10.0, 12, 19, 24, 44, 40]})  # fmt: skip
    slope = np.polyfit(data["dose"], np.log(data["auc"]), 1)[0]
    page = only_page(
        ts.table(data, id="id").add_model(
            "linear", value="auc", predictors="dose", log=True, label="AUC",
            stats=["estimate (90% ci)", "estimate", "se"],
        )
    )  # fmt: skip
    assert headings(page)[:2] == ["Slope (90% CI)", "Slope"]
    assert float(row(page, "dose")[1]) == pytest.approx(slope, abs=0.005)
    assert "the logarithm of the value for an increase of 1" in everything(page)


def test_columns_statistics_is_the_same_table() -> None:
    page = only_page(plain(stats_in_columns=True).add_model("linear", **SAID))
    assert shown(page) == shown(only_page(linear()))


def test_the_means_of_two_classes() -> None:
    said = {"predictors": ["arm", "sex"], "classes": ["arm", "sex"]}
    page = only_page(linear(**said, reference=None, stats="mean"))
    # the residuals of arm + sex by least squares, each mean over both other classes
    x = np.column_stack([np.ones(9), SCORES["arm"] == "Drug", SCORES["sex"] == "M"])
    b = np.linalg.lstsq(x.astype(float), SCORES["score"], rcond=None)[0]
    want = {"Placebo": b[0] + b[2] / 2, "Drug": b[0] + b[1] + b[2] / 2,
            "F": b[0] + b[1] / 2, "M": b[0] + b[2] + b[1] / 2}  # fmt: skip
    for level, mean in want.items():
        assert float(row(page, level)[0]) == pytest.approx(mean, abs=0.05)


def test_a_slope_stands_apart_from_the_differences() -> None:
    """It has more decimals, and they would pull the other numbers apart."""
    text = str(linear(value="weight", predictors=["arm", "age"]))
    assert "( " not in text
    assert "  (" not in text


def test_one_note_for_each_number() -> None:
    general = "Numeric predictors: change in the outcome per unit increase."
    page = only_page(linear(predictors=["arm", "weight"]))
    assert general in page.notes  # 60.5 is no code of a class
    page = only_page(linear(predictors=["arm", "age"]))
    assert "age is a number in the model" in everything(page)
    assert general not in page.notes


# ---- several models


def test_models_stand_below_each_other_with_headings() -> None:
    weight = {**SAID, "value": "weight"}
    made = ts.concat({
        "Score": linear(), "Weight": plain().add_model("linear", **weight)
    })  # fmt: skip
    page = only_page(made)
    assert [x for x, _ in shown(page)] == [
        "Score", "arm", "Placebo", "Drug", "Weight", "arm", "Placebo", "Drug",
    ]  # fmt: skip
    assert "Model (Weight): 8 of 9 subjects. Missing values: weight (1)." in page.notes


def test_several_outcomes_in_one_call() -> None:
    """The same as one call for each, with the names of the outcomes as headings."""
    labels = {"score": "Total score"}
    both = {**SAID, "value": ["score", "weight"]}
    one = plain(labels=labels).add_model("linear", **both)
    each = plain(labels=labels).add_model("linear", **{**SAID, "value": ["score"]})
    each = each.add_model("linear", **{**SAID, "value": ["weight"]})
    assert str(one) == str(each)
    assert [x for x, _ in shown(only_page(one))] == [
        "Total score", "arm", "Placebo", "Drug", "weight", "arm", "Placebo", "Drug",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"value": ["score", "weight"], "label": False}, ["label=False", "names"]),
        ({"value": []}, ["needs value="]),
        ({"value": ["score", "score"]}, ["score", "twice"]),
        ({"value": ["score", "nothing"]}, ["no variable 'nothing'"]),
    ],
)  # fmt: skip
def test_wrong_words_for_several_models(said: dict[str, Any], words: list[str]) -> None:
    with pytest.raises(ts.InputError):
        linear(**said)
    stops(lambda: linear(**said), *words)


def test_a_column_that_one_model_does_not_have() -> None:
    made = plain().add_model("logistic", **BETTER, stats=["n", "events"], label="Odds")
    page = only_page(made.add_model("linear", **SAID, stats=["n", "mean"]))
    assert headings(page) == ["n", "Events", "Adjusted mean"]
    assert [cells for name, cells in shown(page) if name == "Drug"] == [
        ["5", "3", ""], ["5", "", "6.2"],
    ]  # fmt: skip


def test_one_model_for_each_page_and_section() -> None:
    # Asia: Placebo 3 4, Drug 5 9. Europe: Placebo 1 2, Drug 3 6 8
    pages = plain(pages="region").add_model("linear", **SAID, stats=["n", "estimate"])
    asia, europe = pages.pages
    assert (row(asia, "Drug"), row(europe, "Drug")) == (["2", "3.5"], ["3", "4.2"])
    own: Any = {**SAID, "row_groups": "region", "stats": ["n", "estimate"]}
    page = only_page(plain().add_model("linear", label="Region", **own))
    assert [c for name, c in shown(page) if name == "Drug"] == [
        ["2", "3.5"], ["3", "4.2"],
    ]  # fmt: skip


def test_one_model_for_each_subgroup() -> None:
    made = plain(subgroups="region").add_model(
        "linear", **SAID, stats=["n", "estimate"]
    )
    assert [c for name, c in shown(only_page(made)) if name == "Drug"] == [
        ["5", "3.7"], ["2", "3.5"], ["3", "4.2"],
    ]  # fmt: skip


def test_a_section_without_records_has_no_rows() -> None:
    own: Any = {"predictors": "age", "classes": [], "row_groups": "country"}
    made = plain(pages="region").add_model(
        "linear", value="score", label="Country", **own
    )
    names = [[x.split(" ")[0] for x, _ in shown(p)] for p in made.pages]
    assert names[0] == ["Country", "Japan", "age"]
    assert names[1] == ["Country", "Italy", "age", "Spain", "age"]


def test_a_fault_names_the_section() -> None:
    data = SCORES.assign(region=np.where(SCORES["arm"] == "Drug", "Asia", "Europe"))
    stops(lambda: plain(data, pages="region").add_model("linear", **SAID),
          "Asia", "Placebo")  # fmt: skip


# ---- who is in the model


def test_who_is_not_in_the_model() -> None:
    made = safety().table().add_model("linear", **{**SAID, "value": "weight"})
    assert only_page(made).notes[0] == (
        "Model: 8 of 9 subjects. Missing values: weight (1)."
    )
    assert "included in the model" not in everything(only_page(made))
    assert "Model:" not in everything(only_page(linear()))


def test_an_event_that_nobody_knows() -> None:
    data = SCORES.assign(better=SCORES["better"].where(SCORES["id"] != "S06"))
    page = only_page(plain(data).add_model("logistic", **BETTER, stats=["n", "events"]))
    assert row(page, "Drug") == ["4", "2"]
    assert page.notes[0] == "Model: 8 of 9 subjects. Missing values: better (1)."


@pytest.mark.filterwarnings("error")
def test_a_dose_that_nobody_has_in_one_section() -> None:
    doses = ["Dose 1", "Dose 2", "Dose 1", "Dose 1", "Dose 2", "Dose 2", "Dose 3",
             "Dose 1", "Dose 2"]  # fmt: skip
    made = plain(
        SCORES.assign(dose=doses), pages="region",
        levels={"dose": {"One": "Dose 1", "Two": "Dose 2", "Three": "Dose 3"}},
    ).add_model(
        "linear", value="score", predictors="dose", classes="dose",
        reference={"dose": "One"}, stats="n",
    )  # fmt: skip
    asia, europe = ([x for x, _ in shown(page)][1:] for page in made.pages)
    assert asia == europe == ["One", "Two", "Three"]
    assert row(made.pages[0], "Three") == ["0"]


def test_subjects_without_a_record_are_not_in_the_model() -> None:
    week = pd.DataFrame({"id": ["S01", "S02", "S05", "S06", "S07"],
                         "change": [1.0, 3, 4, 6, None]})  # fmt: skip
    page = only_page(
        safety().table(week).add_model("linear", **{**SAID, "value": "change"})
    )
    assert page.notes[0] == "Model: 4 of 9 subjects. Missing values: change (1)."
    assert row(page, "Drug")[:1] == ["2"]


def test_some_of_the_subjects_are_their_own_whole() -> None:
    own: Any = {"where": {"region": "Europe"}, "stats": ["n", "estimate"]}
    page = only_page(ts.concat({"Europe": linear(**own)}))
    assert row(page, "Drug") == ["3", "4.2"]
    assert "Model" not in everything(page)


def test_columns_of_the_subjects_come_along() -> None:
    """The event and a class stand in the subject data, the value in the records."""
    values = SCORES[["id", "score"]].assign(
        dose=["<5", "5+", "<5", "5+", "<5", "5+", "<5", "5+", "<5"]
    )
    study = ts.subject_data(
        SCORES.drop(columns="score"), id="id", by="arm",
        levels={"arm": ["Placebo", "Drug"], "dose": ["<5", "5+"]},
    )  # fmt: skip
    made = study.table(values).add_model("logistic", **BETTER, stats=["n", "events"])
    assert row(only_page(made), "Drug") == ["5", "3"]
    # a text that looks like a limit is still a text
    dose = study.table(values).add_model(
        "linear", value="score", predictors="dose", classes="dose",
        reference={"dose": "<5"}, stats=["n", "mean"],
    )  # fmt: skip
    # 1 3 3 6 9 and 2 4 5 8
    want = [("<5", ["5", "4.4"]), ("5+", ["4", "4.8"])]
    assert shown(only_page(dose))[1:] == want
    alone = ts.table(values, id="id", levels={"dose": ["<5", "5+"]}).add_model(
        "linear", value="score", predictors="dose", classes="dose",
        reference={"dose": "<5"}, stats=["n", "mean"],
    )  # fmt: skip
    assert shown(only_page(alone))[1:] == want


def test_the_reference_is_a_label_or_a_value() -> None:
    for home in ("Women", "F"):
        page = only_page(plain(levels={"sex": {"Women": "F", "Men": "M"}}).add_model(
            "linear", value="score", predictors="sex", classes="sex",
            reference={"sex": home}, stats=["estimate"]))  # fmt: skip
        assert row(page, "Women") == ["reference"]


def test_two_classes_by_visit_need_show() -> None:
    data = VISITS.assign(half=np.where(VISITS["id"] % 2, "odd", "even"))
    said: dict[str, Any] = {
        "value": "change", "time": "visit", "predictors": ["arm*visit", "half*visit"],
        "classes": ["arm", "half"], "reference": {"arm": "Placebo", "half": "odd"},
    }  # fmt: skip
    people = ts.table(data, id="id")
    stops(lambda: people.add_model("mmrm", **said), "compares one class", r"\['arm'\]")
    page = only_page(people.add_model("mmrm", **said, show="half", stats="estimate"))
    assert [x for x, _ in shown(page)][:3] == ["8", "even", "odd"]


def test_a_class_that_levels_leaves_out() -> None:
    data = SCORES.assign(arm=SCORES["arm"].where(SCORES["id"] != "S04", "Other"))
    page = only_page(plain(data).add_model("linear", **SAID, stats=["n", "mean"]))
    assert shown(page)[1:] == [("Placebo", ["3", "2.0"]), ("Drug", ["5", "6.2"])]
    assert page.notes[:2] == [
        "Model: 8 of 9 subjects.", "Excluded: 1 subject with another value of arm.",
    ]  # fmt: skip


def test_explain_gives_the_records() -> None:
    made = plain().add_model("logistic", **BETTER, stats=["n", "events", "estimate"])
    found = made.explain("Drug", "n")
    assert "A logistic model of 9 subjects with arm." in str(found)
    assert list(found.records["id"]) == ["S05", "S06", "S07", "S08", "S09"]
    assert list(made.explain("Drug", "Events").records["id"]) == ["S06", "S07", "S08"]
    assert len(made.explain("Drug", "Odds ratio").records) == 5


def test_explain_in_a_section() -> None:
    made = plain().add_model("linear", **SAID, row_groups="region", label="Region")
    found = made.explain("Region > Asia > arm > Drug", "n")
    assert list(found.records["id"]) == ["S06", "S09"]
    assert "A linear model of 4 subjects with arm.\nOnly region: Asia." in str(found)


def test_numbers_name_their_model() -> None:
    found = ts.concat({"Score": linear(), "Again": linear()}).numbers
    own = found[(found["statistic"] == "difference")]
    assert list(own["group"]) == ["Score", "Again"]
    assert list(own["versus"]) == ["Placebo", "Placebo"]


# ---- what stops


def test_only_models_stand_in_a_table_with_a_model() -> None:
    say = "only with other models"
    stops(lambda: linear().add_count("sex"), say)
    stops(lambda: plain().add_count("sex").add_model("linear", **SAID), say)
    stops(lambda: linear().add_summary("age", label="Age"), say)


def test_a_model_has_no_treatment_columns() -> None:
    stops(lambda: plain(columns="arm").add_model("linear", **SAID),
          "columns=", "row_groups='arm'")  # fmt: skip
    stops(lambda: safety().table(total="Total").add_model("linear", **SAID | {
        "value": "weight"}), "total=")  # fmt: skip


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"classes": ["am"]}, ["'am' is not one of the predictors", "arm"]),
        ({"reference": None}, ["reference=", "'Placebo'", "show="]),
        ({"reference": {"arm": "Plac"}}, ["'Plac'", "Placebo"]),
        ({"reference": {"ar": "Placebo"}}, ["'ar' is not one of the predictors"]),
        ({"reference": "Placebo"}, ["write the variable and its value"]),
        ({"show": ["ar"]}, ["show=", "arm"]),
        ({"show": []}, ["show=", "name a predictor"]),
        ({"value": None}, [r'^add_model\("linear"\) needs value=']),
        ({"value": "sex"}, ["value=", "numeric"]),
        ({"value": "nothing"}, ["no variable 'nothing'"]),
        ({"value": 3}, ["value=", "one variable"]),
        ({"time": ["age"]}, ["time=", "one variable"]),
        ({"predictors": []}, ["predictors="]),
        ({"predictors": ["arm", "score"]}, ["score is the outcome"]),
        ({"predictors": {"arm": 1}}, ["predictors=", "a list"]),
        ({"event": {"better": 1}}, ["event= does not fit", "linear"]),
        ({"options": {"ties": "exact"}}, ["'linear' has no 'ties'", "weights"]),
        ({"options": "firth"}, ["dictionary"]),
        ({"stats": "events"}, ["'events' does not fit"]),
        ({"stats": "n (%)"}, ["does not fit"]),
        ({"stats": "median"}, ["'median' does not fit", '"estimate"']),
        ({"stats": "{p}{stars}"}, ["stars"]),
        ({"stats": "{n}, {mean}"}, ["mixes"]),
        ({"stats": ["n", "n"]}, ["twice"]),
        ({"stats": {"x": len}}, ["your function"]),
        ({"by": 10}, ["no by="]),
    ],
)
def test_wrong_words(said: dict[str, Any], words: list[str]) -> None:
    stops(lambda: linear(**said), *words)
    with pytest.raises(ts.InputError):  # at the call, before the table is made
        linear(**said)


@pytest.mark.parametrize(
    ("kind", "said", "words"),
    [
        ("lineer", SAID, ["'lineer'", "linear"]),
        ("logistic", {**BETTER, "log": True}, ["log=", "linear"]),
        ("logistic", {**BETTER, "stats": "estimate (se)"}, ["no standard error"]),
        ("logistic", {**BETTER, "stats": "n (%)"}, [r"events \(%\)"]),
        ("logistic", {**BETTER, "options": {"methd": 1}}, ["'method'"]),
        ("logistic", {**BETTER, "event": 1}, ["event="]),
        ("cox", BETTER, ["needs time="]),
        ("cox", {**BETTER, "time": "age", "options": {"strata": "regio"}},
         ["'regio'", "region"]),
        ("mmrm", SAID, ["needs time="]),
    ],
)  # fmt: skip
def test_wrong_words_of_a_kind(kind: str, said: Any, words: list[str]) -> None:
    stops(lambda: plain().add_model(kind, **said), *words)


def test_a_mean_needs_a_class() -> None:
    stops(lambda: linear(predictors="weight", classes=[], reference=None,
                         stats="mean"), "mean belongs to a class")  # fmt: skip


def test_a_date_is_no_predictor() -> None:
    data = SCORES.assign(start=pd.to_datetime("2024-01-01"))
    stops(lambda: plain(data).add_model("linear", value="score", predictors="start"),
          "start is a date")  # fmt: skip


def test_few_whole_numbers_must_be_said() -> None:
    """PERIOD 1 and 2 is a class, a score of 0 to 4 may be a number."""
    data = SCORES.assign(period=[1, 2, 1, 2, 1, 2, 1, 2, 1])
    said: dict[str, Any] = {"value": "score", "predictors": ["period", "weight"]}

    def model(**more: Any) -> Any:
        return plain(data).add_model("linear", **said, **more)

    stops(model, "period has only 2 different whole numbers",
          r"classes=\['period'\]", r"classes=\[\]")  # fmt: skip
    number = only_page(model(classes=[]))
    assert [x for x, _ in shown(number)] == ["period", "weight"]
    assert "period is a number in the model" in everything(number)
    a_class = only_page(model(classes="period", reference={"period": 1}))
    assert [x for x, _ in shown(a_class)] == ["period", "1", "2", "weight"]
    assert "is a number in the model" not in everything(a_class)


def test_a_number_with_labels_stays_a_number() -> None:
    """``levels=`` makes groups of a number, but only ``classes=`` decides."""
    groups = {"age": {"Below 65": "<65", "65 or older": ">=65"}}
    plain_age = plain().add_model("linear", value="score", predictors="age", classes=[])
    said = plain(levels=groups).add_model(
        "linear", value="score", predictors="age", classes=[]
    )
    assert shown(only_page(said)) == shown(only_page(plain_age))
    page = only_page(
        plain(levels=groups).add_model(
            "linear", value="score", predictors="age", classes="age",
            reference={"age": "Below 65"}, stats=["n", "estimate"],
        )
    )  # fmt: skip
    # below 65: S01 S05 S08 with 1 3 8, mean 4; the others 2 3 4 5 6 9, mean 4.833
    assert row(page, "65 or older") == ["6", "0.8"]


def test_several_records_of_a_subject_stop() -> None:
    twice = pd.concat([SCORES, SCORES.assign(score=SCORES["score"] + 1)])
    stops(lambda: plain(twice).add_model("linear", **SAID),
          "S01", "2 records", "predictors=", "mmrm")  # fmt: skip
    with_id = plain(twice.assign(visit=np.repeat([1, 2], 9))).add_model(
        "linear", value="score", predictors=["id", "visit"], classes=["id", "visit"],
        reference={"visit": 1}, show="visit",
    )  # fmt: skip
    page = only_page(with_id)
    assert row(page, "2")[1].startswith("1.0")
    assert "18 records from 9 subjects." in page.notes


def test_each_row_can_be_a_person() -> None:
    data = SCORES.drop(columns="id")
    page = only_page(
        ts.table(data, one_row_per_subject=True).add_model("linear", **SAID)
    )
    assert row(page, "Drug") == row(only_page(linear()), "Drug")


def test_robust_errors_join_the_records_of_a_subject() -> None:
    said: dict[str, Any] = {**BETTER, "time": "score", "options": {"robust": True}}
    twice = pd.concat([SCORES, SCORES.assign(score=SCORES["score"] + 1)])
    page = only_page(plain(twice).add_model("cox", **said))
    assert row(page, "Drug")[0] == "10"
    assert "18 records from 9 subjects." in page.notes
    stops(lambda: ts.table(twice, one_row_per_subject=True).add_model("cox", **said),
          "robust", "variable with the subject")  # fmt: skip


def test_numbers_of_the_subjects_are_no_measurement() -> None:
    assert VISITS["id"].nunique() > 200
    stops(lambda: ts.table(VISITS, id="id").add_model(
        "linear", value="change", predictors="id"), r"classes=\['id'\]")  # fmt: skip


def test_the_visits_of_a_model_are_classes() -> None:
    made = ts.table(VISITS, id="id").add_model(
        "mmrm", value="change", time="visit", predictors=["visit", "base"], show="base"
    )
    assert [x for x, _ in shown(only_page(made))] == ["base"]


def test_the_visits_of_a_model_need_the_subject() -> None:
    said = {"value": "change", "time": "visit", "predictors": ["arm*visit"],
            "classes": ["arm"], "reference": {"arm": "Placebo"}}  # fmt: skip
    stops(lambda: ts.table(VISITS, one_row_per_subject=True).add_model("mmrm", **said),
          "variable with the subject")  # fmt: skip


# ---- what cannot be estimated


def test_two_subjects_leave_no_error() -> None:
    page = only_page(plain(SCORES[SCORES["id"].isin(["S01", "S05"])]).add_model(
        "linear", **SAID))  # fmt: skip
    assert shown(page)[2] == ("Drug", ["1", "2.0 (NE)", "NE"])
    assert "NE" in page.notes[-1]


def test_a_hint_names_options() -> None:
    data = SCORES.assign(better=[0, 1, 0, 1, 1, 1, 1, 1, 1])
    with pytest.warns(ts.SummaryWarning, match='options={"method": "firth"}'):
        page = only_page(plain(data).add_model("logistic", **BETTER))
    assert "NE" in row(page, "Drug")[2]
    firth = plain(data).add_model("logistic", **BETTER, options={"method": "firth"})
    # half an event and half a subject without one more: (5.5 / 0.5) / (2.5 / 2.5)
    assert row(only_page(firth), "Drug")[2].startswith("11.00 (")


# ---- the numbers of R and SAS

NAMES = {
    "estimate": "", "conf_low": " ci low", "conf_high": " ci high", "p_value": "p",
    "std_error": "se",
}  # fmt: skip


def number(
    found: pd.DataFrame, name: str, column: str, level: str | None, within: str = "",
    kind: str = "effect", group: str = "",
) -> float:  # fmt: skip
    own = found[(found["kind"] == kind) & (found["column"] == column)]
    own = own[own["group"] == group] if group else own
    own = own[(own["within"] == within)]
    if level is not None:
        own = own[own["level"] == level]
    first = str(own["statistic"].iloc[0])
    what = NAMES[name]
    own = own[own["statistic"] == (what if what in ("p", "se") else first + what)]
    assert own["value"].nunique() == 1, f"{name} {column} {level}: {len(own)} numbers"
    return float(own["value"].iloc[0])


def check(
    made: Any, file: str, test: str, column: str, level: str | None,
    names: Any = ("estimate", "conf_low", "conf_high", "p_value"), **where: str,
) -> None:  # fmt: skip
    want = expected(file, test)
    for name in names:
        ours = number(made.numbers, name, column, level, **where)
        same(ours, want[name], f"{test}, {name}")


LOW: dict[str, Any] = {
    "event": {"low": 1}, "predictors": ["age", "race", "smoke"],
    "classes": ["race", "smoke"], "reference": {"race": "white", "smoke": "no"},
}  # fmt: skip
LIMITS = ("estimate", "conf_low", "conf_high")


BIRTH_BY_5 = BIRTH.assign(age=BIRTH["age"] / 5)


def birth(data: Any = BIRTH_BY_5, **said: Any) -> Any:
    return ts.table(data, one_row_per_subject=True).add_model(
        "logistic", **{**LOW, **said}
    )


def test_logistic_of_r() -> None:
    made = birth(stats=["estimate (ci)", "p-value"])
    lost = BIRTH.assign(age=BIRTH["age"].where(np.arange(len(BIRTH)) % 10 > 0))
    missing = birth(lost)
    for column, level in [("age", None), ("race", "black"), ("race", "other"),
                          ("smoke", "yes")]:  # fmt: skip
        name = f"{column} {level or ''}".strip()
        check(made, "model_tables", f"birth {name}", column, level)
        check(missing, "model_tables", f"birth missing {name}", column, level)
        home = LOW["reference"].get(column)
        alone = birth(
            predictors=[column],
            classes=[column] if home else [],
            reference={column: home} if home else None,
        )
        check(alone, "model_tables", f"birth alone {name}", column, level)
    assert only_page(missing).notes[0] == (
        "Model: 170 of 189 subjects. Missing values: age (19)."
    )


def test_adjusted_percentages_of_r() -> None:
    made = birth(show="race", stats="mean (ci)")
    want = expected
    for level in ("white", "black", "other"):
        for name in LIMITS:
            ours = number(made.numbers, name, "race", level, kind="mean") / 100
            same(ours, want("model_tables", f"birth mean {level}")[name], level)


def test_interaction_of_r() -> None:
    made = birth(BIRTH, predictors=["race*smoke", "age"])
    for level in ("black", "other"):
        check(made, "model_tables", f"birth interaction race {level}", "race", level,
              within="smoke = no")  # fmt: skip
        check(made, "model_tables", f"birth interaction race*smoke {level}*yes",
              "race*smoke", f"{level} * yes")  # fmt: skip
    check(made, "model_tables", "birth interaction smoke yes", "smoke", "yes",
          within="race = white")  # fmt: skip
    check(made, "model_tables", "birth interaction age", "age", None)
    no = BIRTH[(BIRTH["smoke"] == "no") & (BIRTH["race"] == "black")]
    assert row(only_page(made), "black")[:2] == [str(len(no)), str(no["low"].sum())]


def test_cox_of_r() -> None:
    lung = LUNG.assign(age=LUNG["age"] / 10)  # the hazard ratio of 10 years
    people = ts.table(
        lung, one_row_per_subject=True, levels={"sex": {"Men": 1, "Women": 2}}
    )
    said: dict[str, Any] = {
        "time": "time", "event": {"event": 1}, "predictors": ["sex", "age"],
        "classes": ["sex"], "reference": {"sex": "Men"},
    }  # fmt: skip
    made = people.add_model("cox", **said)
    years = ts.table(
        LUNG, one_row_per_subject=True, levels={"sex": {"Men": 1, "Women": 2}}
    )
    strata = years.add_model("cox", **said, options={"strata": "ecog"})
    for column, level in (("sex", "Women"), ("age", None)):
        name = f"{column} {level or ''}".strip()
        check(made, "model_tables", f"lung {name}", column, level)
        check(strata, "model_tables", f"lung strata {name}", column, level)
    assert "Stratified by ecog." in only_page(strata).notes


def test_the_ties_of_r() -> None:
    want = expected("models_r", "cox exact 0.95")
    made = ts.table(LUNG, one_row_per_subject=True).add_model(
        "cox", time="time", event={"event": 1}, predictors=["sex*age", "ecog"],
        classes=["sex", "ecog"], reference={"sex": 1, "ecog": 0}, show="ecog",
        options={"ties": "discrete"},  # the word of SAS for "exact" in R
    )  # fmt: skip
    for level in ("1", "2", "3"):
        for name in LIMITS:
            ours = math.log(number(made.numbers, name, "ecog", level))
            same(ours, want[f"ecog{level} {name}"], f"{level} {name}")


def test_poisson_of_r() -> None:
    cars = ts.table(
        INSURE, one_row_per_subject=True, levels={"car": ["small", "medium", "large"]}
    )
    made = cars.add_model(
        "poisson", value="c", predictors=["car", "age"], classes=["car"],
        reference={"car": "small"}, options={"exposure": "n"},
    )  # fmt: skip
    for column, level in (("car", "medium"), ("car", "large"), ("age", None)):
        name = f"insure {column} {level or ''}".strip()
        check(made, "model_tables", name, column, level)
    page = only_page(made)
    assert headings(page)[1:3] == ["Events", "Rate ratio (95% CI)"]
    small = INSURE[INSURE["car"] == "small"]
    assert row(page, "small")[1] == str(small["c"].sum())


def test_negative_binomial_of_r() -> None:
    data = pd.read_csv(HOME / "data/models_random_counts.csv")
    made = ts.table(data, one_row_per_subject=True).add_model(
        "negative binomial", value="n", **{**ARM, "reference": {"arm": "A"}}
    )
    want = expected("models_random", "weak overdispersion")
    ours = math.log(number(made.numbers, "estimate", "arm", "B"))
    same(ours, want["estimate"], "estimate")


def test_ordinal_of_r() -> None:
    made = ts.table(WINE, one_row_per_subject=True).add_model(
        "ordinal", value="rating", predictors=["temp", "contact"],
        classes=["temp", "contact"], reference={"temp": "cold", "contact": "no"},
    )  # fmt: skip
    for column, level in (("temp", "warm"), ("contact", "yes")):
        check(made, "model_tables", f"wine {column} {level}", column, level,
              names=("estimate",))  # fmt: skip


def test_linear_of_r() -> None:
    said = {"value": "change", **ARM, "predictors": ["arm", "base"]}
    made = ts.table(ADAS, one_row_per_subject=True, levels={"arm": ARMS}).add_model(
        "linear", **said, stats=["mean (ci)", "estimate (ci)", "p-value"]
    )
    for column, level in (("arm", "Low"), ("arm", "High"), ("base", None)):
        name = f"adas {column} {level or ''}".strip()
        check(made, "model_tables", name, column, level)
    for arm in ARMS:
        check(made, "model_tables", f"adas mean {arm}", "arm", arm, names=LIMITS,
              kind="mean")  # fmt: skip


@pytest.mark.parametrize(("covariance", "short"), [("unstructured", "us"),
                                                   ("toeplitz", "toep")])  # fmt: skip
def test_mmrm_of_r(covariance: str, short: str) -> None:
    made = ts.table(VISITS, id="id", levels={"arm": ARMS}).add_model(
        "mmrm", value="change", time="visit", **{**ARM, "predictors": [
            "arm*visit", "base"]}, options={"covariance": covariance},
        stats=["n", "mean (ci)", "estimate (ci)", "p-value"],
    )  # fmt: skip
    for visit in (8, 16, 24):
        at = {"within": f"visit = {visit}"}
        for arm in ARMS:
            name = f"visits {short} mean {visit} {arm}"
            check(made, "model_tables", name, "arm", arm, LIMITS, kind="mean", **at)
        for arm in ARMS[1:]:
            check(made, "model_tables", f"visits {short} {visit} {arm}", "arm", arm,
                  **at)  # fmt: skip
    page = only_page(made)
    assert [x for x, _ in shown(page)] == ["8", *ARMS, "16", *ARMS, "24", *ARMS]
    count = VISITS.dropna(subset=["change", "base"]).query("visit == 8")["arm"]
    assert shown(page)[1][1][0] == str((count == "Placebo").sum())
    assert "Other terms in the model: base." in page.notes


# ---- visits that a mixed model cannot use


def mmrm(data: Any, predictors: Any = ("arm*visit", "base"), **words: Any) -> Any:
    said = {**ARM, "predictors": [*predictors], **words}
    table = ts.table(data, id="id", levels={"arm": ARMS})
    return table.add_model("mmrm", value="change", time="visit", **said)


def with_visit_0(change: Any = 0) -> Any:
    start = VISITS[VISITS["visit"] == 8].dropna(subset=["change", "base"])
    return pd.concat([start.assign(visit=0, change=change), VISITS], ignore_index=True)


def test_a_baseline_visit_without_any_change_is_left_out() -> None:
    """All changes are 0 at visit 0: no variance. R has visits 8, 16 and 24."""
    data = with_visit_0()
    made = mmrm(data, stats=["n", "mean (ci)", "estimate (ci)", "p-value"])
    for visit in (8, 16, 24):
        at = {"within": f"visit = {visit}"}
        for arm in ARMS:
            check(made, "model_tables", f"visits us mean {visit} {arm}", "arm", arm,
                  LIMITS, kind="mean", **at)  # fmt: skip
        for arm in ARMS[1:]:
            check(made, "model_tables", f"visits us {visit} {arm}", "arm", arm, **at)
    page = only_page(made)
    assert [x for x, _ in shown(page)] == ["8", *ARMS, "16", *ARMS, "24", *ARMS]
    count = len(data) - len(VISITS)
    assert (
        f"Model: without visit 0, because all its {count} values are equal."
        in page.notes
    )


def test_a_visit_with_one_value_is_left_out() -> None:
    one = with_visit_0().iloc[[0]].assign(change=3.5)
    page = only_page(mmrm(pd.concat([one, VISITS], ignore_index=True)))
    assert "Model: without visit 0, because it has only one value." in page.notes
    assert shown(page) == shown(only_page(mmrm(VISITS)))


def test_one_visit_with_a_change_needs_no_model_for_visits() -> None:
    data = with_visit_0()
    stops(
        lambda: mmrm(data[data["visit"] <= 8]).pages,
        "at visit 0 all are equal", r'add_model\("linear"\)',
    )  # fmt: skip


def test_a_visit_that_repeats_the_last_value_warns() -> None:
    """A visit "last value" stands beside the visits, so each of its values is twice."""
    seen = VISITS.dropna(subset=["change"]).sort_values("visit", kind="stable")
    last = seen.groupby("id").tail(1).assign(visit=99)
    data = pd.concat([VISITS, last], ignore_index=True)
    words = {"options": {"covariance": "compound symmetry"}}
    with pytest.warns(ts.SummaryWarning, match="counts it twice") as said:
        _ = mmrm(data, **words).pages
    assert len(said) == 1
    assert "where={'visit': '!=99'}" in str(said[0].message)
    table = ts.table(data, id="id", levels={"arm": ARMS}, where={"visit": "!=99"})
    clean = table.add_model(
        "mmrm", value="change", time="visit", **words,
        **{**ARM, "predictors": ["arm*visit", "base"]},
    )  # fmt: skip
    assert shown(only_page(clean)) == shown(only_page(mmrm(VISITS, **words)))
    with pytest.warns(ts.SummaryWarning), pytest.raises(ts.SummaryError) as error:
        _ = mmrm(data).pages
    wanted = 'did not converge with options={"covariance": "unstructured"}'
    assert wanted in str(error.value)


def test_a_crossover_of_r() -> None:
    made = ts.table(AUC, id="id").add_model(
        "linear", value="auc", predictors=["id", "period", "product"],
        classes=["id", "period", "product"], reference={"product": "R"},
        show="product", log=True, stats=["estimate (90% ci)", "estimate (95% ci)"],
    )  # fmt: skip
    want = expected("models_r", "crossover")
    found = made.numbers
    ours = found[found["statistic"] == "mean ratio"]["value"].iloc[0]
    same(ours, want["ratio"], "ratio")
    for level in (0.9, 0.95):
        own = found[found["confidence"] == level].set_index("statistic")["value"]
        same(own["mean ratio ci low"], want[f"conf_low {level}"], f"low {level}")
        same(own["mean ratio ci high"], want[f"conf_high {level}"], f"high {level}")


def test_covariance_analysis_of_sas() -> None:
    data = pd.read_csv(HOME / "data/models_drug_test.csv")
    made = ts.table(data, one_row_per_subject=True).add_model(
        "linear", value="post", predictors=["drug", "pre"], classes=["drug"],
        reference={"drug": "F"}, stats=["mean (se)", "estimate (se)", "p-value"],
    )  # fmt: skip
    want = expected("models_sas", "ancova")
    for drug in "AD":
        ours = number(made.numbers, "estimate", "drug", drug)
        same(ours, want[drug], drug)
        ours = number(made.numbers, "std_error", "drug", drug)
        same(ours, want[f"{drug} std_error"], f"{drug} error")
    for drug in "ADF":
        ours = number(made.numbers, "estimate", "drug", drug, kind="mean")
        same(ours, want[f"mean {drug}"], f"mean {drug}")
        ours = number(made.numbers, "std_error", "drug", drug, kind="mean")
        same(ours, want[f"mean {drug} std_error"], f"mean {drug} error")


def test_logistic_of_sas() -> None:
    data = pd.read_csv(HOME / "data/models_neuralgia.csv")
    made = ts.table(data, one_row_per_subject=True).add_model(
        "logistic", event={"pain": "No"}, predictors=["treatment", "sex", "age"],
        classes=["treatment", "sex"], reference={"treatment": "P", "sex": "M"},
    )  # fmt: skip
    want = expected("models_sas", "neuralgia")
    for column, level, name in (("treatment", "A", "A P"), ("treatment", "B", "B P"),
                                ("sex", "F", "F M")):  # fmt: skip
        for ours, theirs in zip(LIMITS, ("ratio", "low", "high"), strict=True):
            found = number(made.numbers, ours, column, level)
            same(found, want[f"{name} {theirs}"], f"{name} {theirs}")


def test_who_stopped_the_pilot_study() -> None:
    adsl = pilot("adsl")  # skipped without the files of the study
    adsl = adsl.assign(TRT01A=adsl["TRT01A"].str.replace("Xanomeline ", ""),
                       AGE=adsl["AGE"] / 10,
                       DISCONFL=adsl["DISCONFL"].replace("", "N"))  # fmt: skip
    study = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
    people = adsl[adsl["SAFFL"] == "Y"]
    assert len(people) == 254
    made = study.table().add_model(
        "logistic", event={"DISCONFL": "Y"}, predictors=["AGE", "SEX", "TRT01A"],
        classes=["SEX", "TRT01A"], reference={"SEX": "F", "TRT01A": "Placebo"},
    )  # fmt: skip
    for level in ("Low Dose", "High Dose"):
        check(made, "model_tables", f"stopped TRT01A {level}", "TRT01A", level)
    check(made, "model_tables", "stopped SEX M", "SEX", "M")
    assert cell(only_page(made), "Low Dose", "Events") == "59"


# ---- the test that options= names


def p_values(made: Any) -> list[float]:
    found = made.numbers
    return list(found[found["statistic"] == "p"]["value"])


@pytest.mark.parametrize("kind", ["logistic", "poisson", "cox"])
def test_a_likelihood_ratio_test_compares_two_models(kind: str) -> None:
    """Each p-value is that of a model without this one column, in statsmodels."""
    data = BIRTH.assign(event=(BIRTH["low"] == 1).astype(int), time=BIRTH["bwt"])
    columns = {
        "black": data["race"] == "black", "other": data["race"] == "other",
        "smoke": data["smoke"] == "yes", "lwt": data["lwt"],
    }  # fmt: skip
    x = pd.DataFrame(columns).astype(float)

    def loglik(x: pd.DataFrame) -> float:
        if kind == "cox":
            made = sm.PHReg(data["time"], x, status=data["event"], ties="efron")
            return float(made.fit().llf)
        family = {"logistic": sm.families.Binomial(), "poisson": sm.families.Poisson()}
        y = data["event" if kind == "logistic" else "age"]
        return float(sm.GLM(y, sm.add_constant(x), family[kind]).fit(tol=1e-12).llf)

    said: dict[str, Any] = {
        "logistic": {"event": {"event": 1}}, "poisson": {"value": "age"},
        "cox": {"time": "time", "event": {"event": 1}},
    }[kind]  # fmt: skip
    made = ts.table(data, one_row_per_subject=True).add_model(
        kind, predictors=["race", "smoke", "lwt"], classes=["race", "smoke"],
        reference={"race": "white", "smoke": "no"},
        options={"test": "likelihood ratio"}, **said,
    )  # fmt: skip
    whole = loglik(x)
    want = [stats.chi2.sf(2 * (whole - loglik(x.drop(columns=c))), 1) for c in x]
    assert p_values(made) == pytest.approx(want, rel=1e-4)
    used = made.numbers
    assert {*used[used["statistic"] == "p"]["method"]} == {"Likelihood ratio"}


def test_the_p_value_of_a_model_names_its_own_method() -> None:
    made = birth(options={"ci": "profile"}).numbers
    used = made[made["statistic"].isin(["p", "odds ratio ci low"])]
    method = dict(zip(used["statistic"], used["method"], strict=True))
    assert method == {"p": "Wald", "odds ratio ci low": "Profile likelihood"}


def test_a_note_names_the_weights_of_adjusted_means() -> None:
    said: dict[str, Any] = {
        "value": "bwt", "predictors": ["race", "smoke"], "classes": ["race", "smoke"],
        "show": ["race"], "stats": ["mean (ci)"],
    }  # fmt: skip
    table = ts.table(BIRTH, one_row_per_subject=True)
    note = "Adjusted means: categories are weighted by their observed frequencies."
    made = table.add_model("linear", options={"weights": "observed"}, **said)
    assert note in only_page(made).notes
    assert note not in only_page(table.add_model("linear", **said)).notes


def test_an_unknown_kind_names_the_kinds_and_their_own_words() -> None:
    stops(lambda: plain().add_model("anova", **SAID), "'linear' needs value=")
    with pytest.raises(ts.InputError) as found:
        plain().add_model("anova", **SAID)
    assert "id=" not in str(found.value) and "kind=" not in str(found.value)


def test_a_class_without_events_has_a_likelihood_ratio_test() -> None:
    """Wald has no value there. The ratio compares 0 of 6 and 4 of 8 with 4 of 14."""
    data = pd.DataFrame(
        {"arm": ["A"] * 6 + ["B"] * 8, "event": [0] * 6 + [1, 1, 1, 1, 0, 0, 0, 0]}
    )
    table = ts.table(data, one_row_per_subject=True).add_model(
        "logistic", event={"event": 1}, predictors=["arm"], classes=["arm"],
        reference={"arm": "B"}, options={"test": "likelihood ratio"},
        stats=["estimate (ci)", "statistic", "p-value"],
    )  # fmt: skip
    with pytest.warns(ts.SummaryWarning):
        made = table.numbers

    def loglik(yes: int, no: int) -> float:
        return sum(x * math.log(x / (yes + no)) for x in (yes, no) if x)

    chi = 2 * (loglik(0, 6) + loglik(4, 4) - loglik(4, 10))
    numbers = made.set_index("statistic")["value"]
    assert numbers["p"] == pytest.approx(stats.chi2.sf(chi, 1), rel=1e-6)
    assert numbers["statistic"] == pytest.approx(chi, rel=1e-6)


def test_the_statistic_belongs_to_the_likelihood_ratio_test() -> None:
    made = birth(options={"test": "likelihood ratio"}, stats=["statistic", "p-value"])
    found = made.numbers
    both = (list(found[found["statistic"] == x]["value"]) for x in ("statistic", "p"))
    for chi, p in zip(*both, strict=True):
        assert p == pytest.approx(stats.chi2.sf(chi, 1))


def test_the_p_value_of_a_linear_model_is_a_t_test() -> None:
    found = linear().numbers
    assert {*found[found["statistic"] == "p"]["method"]} == {"t"}


@pytest.mark.parametrize("estimates", [None, ["crude", "adjusted"]])
def test_the_same_empty_lines_below_each_kind_of_heading(estimates: Any) -> None:
    """``label=``, ``row_groups=``, ``ts.concat()`` and the name of an outcome."""
    said = {**SAID, "predictors": ["arm", "weight"], "estimates": estimates}
    asia = SCORES[SCORES["region"] == "Asia"]
    want = ["Asia", "  arm", "    Placebo", "    Drug", "", "  weight"]
    for table in (
        plain().add_model("linear", **said, label="Asia"),
        plain(asia, row_groups="region").add_model("linear", **said),
        ts.concat({"Asia": plain().add_model("linear", **said)}),
        plain(labels={"score": "Asia"}).add_model(
            "linear", **{**said, "value": ["score"]}
        ),
    ):
        assert printed(table) == want
