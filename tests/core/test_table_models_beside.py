"""``estimates=["crude", "adjusted"]``: models beside each other."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from table_data import only_page, row, stops
from test_table_model import BIRTH, LOW, SCORES, check, headings, plain, shown

import tabsummary as ts

BOTH = ["crude", "adjusted"]
SAID: dict[str, Any] = {
    "value": "score", "predictors": ["arm", "weight"], "reference": {"arm": "Placebo"},
}  # fmt: skip


def birth(data: Any = BIRTH, **said: Any) -> Any:
    words = {**LOW, "per": {"age": 5}, "estimates": BOTH, **said}
    return ts.table(data, one_row_per_subject=True).add_model("logistic", **words)


def linear(**said: Any) -> Any:
    words = {**SAID, "estimates": BOTH, **said}
    return plain().add_model("linear", **words)


# ---- the numbers


ROWS = [("age", None), ("race", "black"), ("race", "other"), ("smoke", "yes")]


def test_both_results_of_r() -> None:
    made = birth(stats=["estimate (ci)", "p-value"])
    for group, test in (("Crude", "birth alone"), ("Adjusted", "birth")):
        for column, level in ROWS:
            name = f"{test} {column} {level or ''}".strip()
            within = "age per 5" if column == "age" else ""
            check(made, "model_tables", name, column, level, within=within, group=group)


def test_each_cell_is_the_one_of_the_single_model() -> None:
    """The cells of one model for each predictor, and of the model with all."""
    stats = ["n", "events", "estimate (ci)", "p-value"]
    page = only_page(birth(stats=stats))
    together = dict(only_page(birth(estimates=None, stats=stats)).rows)
    alone: dict[str, Any] = {}
    for name in LOW["predictors"]:
        own = {
            "predictors": name, "estimates": None, "per": {"age": 5},
            "classes": [c for c in LOW["classes"] if c == name],
            "reference": {k: v for k, v in LOW["reference"].items() if k == name},
        }  # fmt: skip
        if name != "age":
            own["per"] = None
        alone |= dict(only_page(birth(**own, stats=stats)).rows)
    assert [name for name, _ in page.rows] == [*together]
    for name, cells in page.rows:
        assert cells == [*alone[name], *together[name]], name


def test_the_headings() -> None:
    page = only_page(birth())
    assert headings(page) == [
        f"{group} {name}" for group in ("Crude", "Adjusted")
        for name in ("n", "Events", "Odds ratio (95% CI)", "p-value")
    ]  # fmt: skip


def test_the_order_is_yours_and_one_alone_works() -> None:
    page = only_page(birth(estimates=["adjusted", "crude"], stats="estimate"))
    other = only_page(birth(stats="estimate"))
    assert [c[::-1] for _, c in page.rows] == [c for _, c in other.rows]
    for word in ("crude", ["crude"]):
        text = str(birth(estimates=word, stats="estimate"))
        assert "Crude" in text
        assert "Adjusted" not in text


# ---- who is in the models


def test_models_with_other_subjects_say_so() -> None:
    lost = BIRTH.assign(age=BIRTH["age"].where(np.arange(len(BIRTH)) % 10 > 0))
    made = birth(lost, per=None)
    for column, level in ROWS:
        name = f"birth missing {column} {level or ''}".strip()
        check(made, "model_tables", name, column, level, group="Adjusted")
    notes = only_page(made).notes
    assert (
        "The models do not have the same subjects: Crude 170 to 189, Adjusted 170, of "
        "189 subjects. Missing values: age (19)." in notes
    )
    assert not [n for n in notes if n.startswith("Model")]


def test_the_same_number_of_other_subjects() -> None:
    """One lacks the weight and another one the height: both models have 8 of 9."""
    data = SCORES.assign(height=np.arange(9) ** 2 / 7)
    data.loc[data.index[data["weight"].notna()][0], "height"] = np.nan
    page = only_page(plain(data).add_model(
        "linear", value="score", predictors=["weight", "height"], estimates="crude"
    ))  # fmt: skip
    assert (
        "The models do not have the same subjects: Crude 8, of 9 subjects. Missing "
        "values: weight (1), height (1)." in page.notes
    )


def test_models_with_the_same_subjects_say_it_once() -> None:
    data = SCORES.dropna(subset=["weight"])
    page = only_page(plain(data).add_model("linear", **SAID, estimates=BOTH))
    assert not [n for n in page.notes if "subjects" in n]
    data = SCORES.assign(score=SCORES["score"].where(SCORES["weight"].notna()))
    page = only_page(plain(data).add_model("linear", **SAID, estimates=BOTH))
    found = [n for n in page.notes if "subjects" in n]
    assert len(found) == 1
    assert found[0].startswith("Model: 8 of 9 subjects. Missing values: score (1)")


# ---- with the other words


def test_show_leaves_the_others_in_the_adjusted_model() -> None:
    page = only_page(linear(show="arm", stats=["estimate"]))
    assert [name for name, _ in page.rows] == ["arm", "Placebo", "Drug"]
    assert "Other terms in the model (Adjusted): weight." in page.notes
    alone = only_page(linear(show="arm", predictors="arm", estimates=None,
                             stats=["estimate"]))  # fmt: skip
    assert row(page, "Drug")[0] == row(alone, "Drug")[0]
    assert row(page, "Drug")[0] != row(page, "Drug")[1]


def test_adjusted_means() -> None:
    page = only_page(linear(stats=["mean", "estimate"]))
    means = SCORES.groupby("arm")["score"].mean()
    assert row(page, "Placebo")[0] == f"{means['Placebo']:.1f}"
    assert row(page, "weight")[0] == row(page, "weight")[2] == ""


def test_a_ratio_and_a_slope_share_their_column() -> None:
    page = only_page(linear(log=True, stats="estimate"))
    assert headings(page) == ["Crude Mean ratio", "Adjusted Mean ratio"]
    assert all(cells[0] and cells[1] for name, cells in page.rows if name != "arm")


def test_several_outcomes_and_a_label() -> None:
    made = linear(value=["score", "age"], stats="estimate")
    assert [name for name, _ in shown(only_page(made))] == [
        "score", "arm", "Placebo", "Drug", "weight",
        "age", "arm", "Placebo", "Drug", "weight",
    ]  # fmt: skip
    page = only_page(linear(label="Treatment", show="arm", stats="estimate"))
    assert page.rows[0][0] == "Treatment"


def test_sections_have_their_own_models() -> None:
    made = ts.table(BIRTH, one_row_per_subject=True, row_groups="ht").add_model(
        "logistic", event={"low": 1}, predictors=["age", "smoke"],
        reference={"smoke": "no"}, estimates=BOTH, stats="estimate",
    )  # fmt: skip
    names = [name for name, _ in only_page(made).rows]
    assert names.count("smoke") == BIRTH["ht"].nunique()


def test_explain_says_which_model() -> None:
    made = linear(stats=["n", "estimate"])
    crude = made.explain("Drug", column="Crude > n")
    both = made.explain("Drug", column="Adjusted > n")
    assert "with arm." in str(crude)
    assert "with arm, weight." in str(both)


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"estimates": "both"}, [r'estimates=\["crude", "adjusted"\]', "'both'"]),
        ({"estimates": []}, ["estimates="]),
        ({"estimates": True}, ["estimates=", "True"]),
        ({"estimates": ["crude", "crude"]}, ["twice"]),
        ({"predictors": ["arm*weight"]}, [r"arm\*weight", "no crude"]),
        ({"reference": {"ar": "Placebo"}}, ["'ar'"]),
        ({"separate": True}, ["no separate=", r'estimates=\["crude"']),
    ],
)
def test_wrong_words(said: dict[str, Any], words: list[str]) -> None:
    stops(lambda: linear(**said), *words)


def test_the_visits_of_a_model_cannot_stand_alone() -> None:
    data = SCORES.assign(visit=1)
    stops(
        lambda: plain(data).add_model(
            "mmrm", value="score", time="visit", predictors=["arm", "visit"],
            reference={"arm": "Placebo", "visit": 1}, estimates="crude",
        ),
        "mmrm", "visit",
    )  # fmt: skip


@pytest.mark.filterwarnings("ignore::tabsummary.SummaryWarning")
def test_a_fact_about_one_model_names_it() -> None:
    data = BIRTH.assign(smoke=np.where(BIRTH["low"] == 1, "yes", "no"))
    notes = only_page(birth(data, stats="estimate (ci)")).notes
    facts = [note for note in notes if "Not estimable" in note]
    assert [fact.partition(":")[0] for fact in facts] == ["Crude", "Adjusted"]
    assert "Logistic regression, Wald confidence limits." in notes


def test_a_fault_names_the_model() -> None:
    data = SCORES.assign(weight=np.nan)
    stops(lambda: plain(data).add_model("linear", **SAID, estimates=BOTH),
          "add_model", r"Crude, weight")  # fmt: skip


def test_the_forest_plot_has_a_part_for_each() -> None:
    stats = ["n", "events", "estimate (ci)", "p-value"]
    found = ts.plot.forest(birth(stats=stats)).numbers
    assert [*dict.fromkeys(found["panel"])] == ["Crude", "Adjusted"]
    for group in ("Crude", "Adjusted"):
        table = birth(stats=stats, estimates=group.lower())
        one = ts.plot.forest(table).numbers
        both = found[found["panel"] == group]
        assert one["estimate"].tolist() == both["estimate"].tolist()
