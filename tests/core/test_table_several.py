"""Several variables in one call, one inside the other, and several rows at once."""

from typing import Any

import pandas as pd
import pytest
from table_data import EVENTS, only_page, safety, stops

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5, 6],
        "sex": ["F", "F", "M", "M", "F", "M"],
        "race": ["White", "Black", "White", "Black", "White", "White"],
        "region": ["Asia", "Asia", "Asia", "Europe", "Europe", "Europe"],
        "country": ["Japan", "Japan", "China", "Spain", "Spain", "Italy"],
    }
)


def people() -> Any:
    return ts.table(PEOPLE, id="id")


def rows(table: Any) -> Any:
    return only_page(table).rows


def test_several_variables_stand_below_each_other() -> None:
    one_by_one = people().add_count("sex").add_count("race")
    assert rows(people().add_count("sex", "race")) == rows(one_by_one)
    assert rows(people().add_count(["sex", "race"])) == rows(one_by_one)


def test_the_other_words_act_on_each_variable() -> None:
    words = {"stats": "n", "sort": "frequency", "where": {"region": "Asia"}}
    one_by_one = people().add_count("sex", **words).add_count("race", **words)
    assert rows(people().add_count("sex", "race", **words)) == rows(one_by_one)
    frequent = people().add_count("sex", "race", at_least=4)
    assert [label for label, _ in rows(frequent)] == ["race", "White"]


def test_one_variable_inside_another() -> None:
    found = rows(people().add_count("country", inside="region"))
    assert [label for label, _ in found] == [
        "Asia", "China", "Japan", "Europe", "Italy", "Spain"
    ]  # fmt: skip
    three = people().add_count("sex", inside=["region", "country"], stats="n")
    assert [label for label, _ in rows(three)][:5] == [
        "Asia", "China", "M", "Japan", "F"
    ]  # fmt: skip


def test_a_race_can_stand_inside_a_sex_if_the_call_says_so() -> None:
    found = rows(people().add_count("race", inside="sex", stats="n"))
    assert found == [
        ("F", ["3"]), ("Black", ["1"]), ("White", ["2"]),
        ("M", ["3"]), ("Black", ["1"]), ("White", ["2"]),
    ]  # fmt: skip


def test_several_rows_in_one_call() -> None:
    table = safety().table(EVENTS)
    one_by_one = (
        table.add_count(label="Any event")
        .add_count(label="Severe", where={"sev": "SEVERE"})
        .add_count(label="Severe headache", where={"sev": "SEVERE", "term": "Headache"})
    )
    at_once = table.add_count(
        rows={
            "Any event": {},
            "Severe": {"sev": "SEVERE"},
            "Severe headache": {"sev": "SEVERE", "term": "Headache"},
        }
    )
    assert rows(at_once) == rows(one_by_one)
    both = table.add_count(
        rows={"Severe": {"sev": "SEVERE"}}, where={"term": "Headache"}
    )
    assert [cells for _, cells in rows(both)] == [rows(one_by_one)[2][1]]


MANY = pd.concat([PEOPLE] * 3, ignore_index=True).assign(id=range(18))


def test_classes_and_terms_in_one_flat_list_stop() -> None:
    table = ts.table(MANY, id="id")
    stops(
        lambda: table.add_count("region", "country"),
        r'add_count\("country", inside="region"\)',
        r'add_count\("region"\)\.add_count\("country"\)',
    )
    # Two steps say that it is meant so.
    assert rows(table.add_count("region").add_count("country"))


def test_the_outer_and_the_inner_variable_exchanged_stop() -> None:
    stops(
        lambda: ts.table(MANY, id="id").add_count("region", inside="country"),
        r'add_count\("country", inside="region"\)',
    )


def test_in_a_small_study_columns_can_look_nested_by_chance() -> None:
    """Six persons: 1/2 for each of the two countries that occur twice, so 25 %."""
    one_by_one = people().add_count("region").add_count("country")
    assert rows(people().add_count("region", "country")) == rows(one_by_one)
    assert rows(people().add_count("region", inside="country"))
    # Records of the same six persons are no more evidence.
    often = ts.subject_data(PEOPLE[["id", "sex"]], id="id").table(
        pd.concat([PEOPLE.drop(columns="sex")] * 9)
    )
    assert rows(often.add_count("region", "country"))


def test_what_does_not_fit_together_stops() -> None:
    table = people()
    nested = [["region", "country"], "sex"]
    stops(lambda: table.add_count(nested), r'"country", inside="region"')
    stops(lambda: table.add_count(["region", "country"], "sex"), "inside=")
    stops(lambda: table.add_count("sex", "race", inside="region"), "one variable")
    stops(lambda: table.add_count(inside="region"), "one variable")
    stops(lambda: table.add_count("sex", inside="sex"), "twice")
    stops(lambda: table.add_count("sex", "race", label="Who"), "labels=")
    stops(lambda: table.add_count("sex", rows={"Women": {"sex": "F"}}), "rows=")
    stops(lambda: table.add_count(label="x", rows={"Women": {"sex": "F"}}), "rows=")
    stops(lambda: table.add_count(rows={}), "rows=")
    stops(lambda: table.add_count(rows={"Women": "F"}), "rows=")
    stops(lambda: table.add_count(rows={"Women": {"sex": "X"}}), "X")
    stops(
        lambda: table.add_count(rows={"Women": {"sex": "F"}}, where={"sex": "M"}), "sex"
    )
    stops(
        lambda: table.add_count("sex", "race", at_risk={"F": {"sex": "F"}}), "at_risk="
    )


def test_rows_that_only_some_subjects_can_have() -> None:
    wanted = {"Women": {"sex": "F"}, "In Asia": {"region": "Asia"}}
    table = people().add_count(rows=wanted, at_risk={"In Asia": {"sex": "F"}})
    assert rows(table) == [("Women", ["3 (50.0)"]), ("In Asia", ["2/3 (66.7)"])]
    stops(
        lambda: people().add_count(rows=wanted, at_risk={"Asia": {"sex": "F"}}), "Asia"
    )


def test_rates_have_the_same_words() -> None:
    data = PEOPLE.assign(years=[1.0, 2.0, 1.0, 2.0, 1.0, 3.0])
    table = ts.table(data, id="id")
    words = {
        "count": "subjects", "time": "years", "time_unit": "years",
        "where": {"race": "White"},
    }  # fmt: skip
    assert rows(table.add_rate("sex", "region", **words)) == rows(
        table.add_rate("sex", **words).add_rate("region", **words)
    )
    nested = rows(table.add_rate("country", inside="region", **words))
    assert [label for label, _ in nested][:2] == ["Asia", "China"]
    assert rows(
        table.add_rate(rows={"All": {}, "Women": {"sex": "F"}}, **words)
    ) == rows(
        table.add_rate(label="All", **words).add_rate(
            label="Women", **{**words, "where": {"race": "White", "sex": "F"}}
        )
    )


@pytest.mark.parametrize("names", [["region", "sex"], ["sex", "region"]])
def test_variables_that_only_cross_do_not_stop(names: list[str]) -> None:
    assert rows(people().add_count(*names))


def test_a_note_does_not_begin_with_an_empty_label() -> None:
    data = pd.DataFrame({"who": ["1", "1"], "years": [1.0, 2.0]})
    table = ts.table(
        data, id="who", labels={"years": ""}, per_subject={"years": "each"}
    ).add_summary("years", stats={"Patient-years": "{sum:.1f}"})
    notes = [line.strip() for line in str(table).splitlines()]
    assert "Each value is used, and a subject can have several." in notes
