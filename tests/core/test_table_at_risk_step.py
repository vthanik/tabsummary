"""``at_risk={"sex": "M"}``: one condition for all rows of a step."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page, stops

import tabsummary as ts

RNG = np.random.default_rng(3)
PEOPLE = pd.DataFrame(
    {
        "id": range(60),
        "arm": RNG.choice(["A", "B"], 60),
        "sex": RNG.choice(["F", "M"], 60),
        "race": RNG.choice(["X", "Y"], 60),
    }
)
EVENTS = pd.DataFrame(
    {
        "id": RNG.integers(0, 60, 90),
        "class": RNG.choice(["Prostate", "Testis"], 90),
        "serious": RNG.choice(["Y", "N"], 90),
    }
)
EVENTS["term"] = EVENTS["class"] + RNG.choice([" pain", " cyst"], 90)
MEN = {"sex": "M"}


def table(**words: Any) -> Any:
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    return people.table(EVENTS, **words)


def printed(made: Any) -> dict[str, list[str]]:
    return dict(only_page(made).rows)


def notes(made: Any) -> list[str]:
    return [str(one) for one in only_page(made).notes]


def by_hand(**rule: str) -> list[str]:
    """Men with such an event, of all men, as ``n/N``."""
    men = PEOPLE[PEOPLE.sex == "M"]
    found = EVENTS[EVENTS.id.isin(men.id)]
    for name, value in rule.items():
        found = found[found[name] == value]
    return [
        f"{men[(men.arm == arm) & men.id.isin(found.id)].id.nunique()}/"
        f"{(men.arm == arm).sum()}"
        for arm in ("A", "B")
    ]


TERMS = sorted(EVENTS.term.unique())


def test_each_row_has_the_subjects_at_risk() -> None:
    made = printed(table().add_count("term", stats="n/N", at_risk=MEN))
    assert {k: v for k, v in made.items() if k in TERMS} == {
        term: by_hand(term=term) for term in TERMS
    }


def test_it_is_the_short_form_of_all_rows() -> None:
    short = table().add_count("term", stats="n/N (%)", at_risk=MEN)
    long = table().add_count(
        "term", stats="n/N (%)", at_risk={term: MEN for term in TERMS}
    )
    assert printed(short) == printed(long)


def test_classes_and_the_row_above_them_too() -> None:
    made = printed(
        table().add_count(
            "term", inside="class", rows="Any event", stats="n/N", at_risk=MEN
        )
    )
    assert made["Any event"] == by_hand()
    for name in ("Prostate", "Testis"):
        assert made[name] == by_hand(**{"class": name})
    for term in TERMS:
        assert made[term] == by_hand(term=term)


def test_rows_that_the_user_writes() -> None:
    rows = {"Any": {}, "Serious": {"serious": "Y"}}
    made = table().add_count(rows=rows, stats="n/N", at_risk=MEN)
    assert printed(made) == {"Any": by_hand(), "Serious": by_hand(serious="Y")}
    flags = PEOPLE.assign(ill=np.where(PEOPLE.id % 3 == 0, "Y", "N"))
    own = ts.table(flags, id="id", columns="arm").add_count(
        rows=["ill"], stats="n/N", at_risk=MEN
    )
    men = flags[flags.sex == "M"].groupby("arm").ill
    want = [f"{(one == 'Y').sum()}/{len(one)}" for _, one in men]
    assert printed(own) == {"ill": want}


def test_several_variables_and_cumulative_numbers() -> None:
    made = ts.table(PEOPLE, id="id", columns="arm").add_count(
        "race", "sex", stats="n/N", at_risk=MEN
    )
    men = PEOPLE[PEOPLE.sex == "M"].groupby("arm")
    want = [f"{(own.race == 'X').sum()}/{len(own)}" for _, own in men]
    assert printed(made)["X"] == want
    total = ts.table(PEOPLE, id="id", columns="arm").add_count(
        "race", stats=["n", "cumulative n"], at_risk=MEN
    )
    assert only_page(total).rows[-1][1] == [str(len(own)) for _, own in men]


def test_the_notes() -> None:
    men = PEOPLE[PEOPLE.sex == "M"].id
    lost = EVENTS[~EVENTS.id.isin(men)].id.nunique()
    made = table(labels={"sex": "Sex"}).add_count("term", at_risk=MEN)
    assert "Percentages: 100 % is the subjects at risk (Sex: M)." in notes(made)
    assert (
        f"{lost} subjects with one of these rows are not at risk (Sex: M) and are not "
        "counted." in notes(made)
    )
    rare = table().add_count(rows={"Cyst": {"term": "Testis cyst"}}, at_risk=MEN)
    women = EVENTS[(EVENTS.term == "Testis cyst") & ~EVENTS.id.isin(men)].id.nunique()
    assert any(one.startswith(f"{women} subjects with") for one in notes(rare))
    only_men = EVENTS[EVENTS.id.isin(men)]
    clean = ts.subject_data(PEOPLE, id="id", by="arm").table(only_men)
    assert not [
        x for x in notes(clean.add_count("term", at_risk=MEN)) if "not counted" in x
    ]


def test_another_step_keeps_its_percentages() -> None:
    made = table().add_count("term", at_risk=MEN).add_count(rows="Any event")
    assert any("term: 100 % is the subjects at risk" in one for one in notes(made))
    alone = printed(table().add_count(rows="Any event"))
    assert printed(made)["Any event"] == alone["Any event"]


def test_explain_names_the_condition() -> None:
    made = table(labels={"sex": "Sex"}).add_count("term", at_risk=MEN)
    assert "only those at risk (Sex: M)" in str(made.explain(TERMS[0], "A"))


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"sex": "M", "Testis cyst": MEN}, ["both", "for all rows", "step of its own"]),
        ({"Testis cyst": "M"}, ["no variable 'Testis cyst'", r'\{"Testis cyst": \{']),
        ({"serious": "Y"}, ["serious is no variable of the subject data"]),
        ({"sex": "male"}, ["sex never holds 'male'"]),
        ("sex", ["at_risk=", "dictionary"]),
    ],
    ids=str,
)
def test_wrong_words_stop(said: Any, words: list[str]) -> None:
    stops(lambda: table().add_count("term", at_risk=said), *words)


@pytest.mark.parametrize(
    "words",
    [
        {"sort": "frequency", "stats": "n (%) [events]"},
        {"top": 2, "stats": "n/N (%)"},
        {"at_least": "40%", "inside": "class"},
        {"denominator": "with_record", "stats": "n (%)"},
        {"denominator": "row_total"},
    ],
)
def test_it_is_the_table_of_these_subjects_only(words: dict[str, Any]) -> None:
    men = ts.subject_data(PEOPLE, id="id", by="arm", where=MEN)
    short = table().add_count("term", at_risk=MEN, **words)
    assert printed(short) == printed(men.table(EVENTS).add_count("term", **words))


def test_the_note_on_missing_values_counts_those_at_risk() -> None:
    people = PEOPLE.assign(ill=(["Y", None, "N"] * 20))
    made = ts.subject_data(people, id="id", by="arm").table()
    men = int(((people.sex == "M") & people.ill.isna()).sum())
    want = f"A missing value is not counted as yes: ill ({men} subjects)."
    for risk in (MEN, {"ill": MEN}):
        assert want in notes(made.add_count(rows=["ill"], at_risk=risk))


def test_another_spelling_of_the_condition_has_a_note() -> None:
    people = PEOPLE.assign(sex=["M", "m", "F"] * 20)
    made = ts.subject_data(people, id="id", by="arm").table(EVENTS)
    want = 'sex: "M" counts, and "m" (20 subjects) does not.'
    for words in ({"at_risk": MEN}, {"at_risk": {"Testis cyst": MEN}}):
        assert want in notes(made.add_count("term", **words))


def test_a_table_of_the_subjects_does_not_count_the_women_as_lost() -> None:
    made = ts.subject_data(PEOPLE, id="id", by="arm").table()
    assert not [
        x for x in notes(made.add_count("race", at_risk=MEN)) if "not at risk" in x
    ]


@pytest.mark.parametrize("risk", [{"sex": "M"}, {"Testis": {"sex": "M"}}])
def test_a_subject_with_a_missing_value_counts_as_not_at_risk(risk: Any) -> None:
    people = PEOPLE.assign(sex=PEOPLE.sex.where(PEOPLE.id > 2))
    study = ts.subject_data(people, id="id", by="arm", labels={"sex": "Sex"})
    made = study.table(EVENTS).add_count("class", at_risk=risk)
    said = "Sex: 3 subjects with a missing value count as not at risk."
    assert said in only_page(made).notes
    said = study.table(EVENTS).add_count("class", at_risk={"sex": "not missing"})
    assert "missing value" not in " ".join(only_page(said).notes)
    people["sex"] = "M"
    study = ts.subject_data(people, id="id", by="arm")
    made = study.table(EVENTS).add_count("class", at_risk=risk)
    assert "missing value" not in " ".join(only_page(made).notes)
