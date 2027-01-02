"""A list of yes/no variables in ``rows=``: one row for each of them."""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from table_data import only_page, stops

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(1, 9),
        "arm": ["A", "B"] * 4,
        "sex": ["F", "F", "M", "M"] * 2,
        "DIAB": ["Y", "N", "Y", "Y", None, "N", "N", "Y"],
        "HYP": [1, 0, 0, 1, 1, 0, None, None],
        "ASTHMA": [True, False, False, False, True, False, True, True],
        "SMOKER": ["Yes", "No", "No", "No", "Yes", "Yes", "No", "No"],
        "GOUT": ["N", "N", "N", None, "N", "N", "N", "N"],
        "RENAL": ["Y", None, None, None, None, "Y", None, None],
        "EMPTY": [None] * 8,
        "STATUS": ["ill", "well"] * 4,
    }
)
LABELS = {"DIAB": "Diabetes", "HYP": "Hypertension", "GOUT": "Gout"}


def table(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.table(data, id="id", columns="arm", labels=LABELS, **words)


def printed(made: Any) -> dict[str, list[str]]:
    return dict(only_page(made).rows)


def notes(made: Any) -> list[str]:
    return [str(one) for one in only_page(made).notes]


def by_hand(name: str, yes: Any, who: pd.DataFrame = PEOPLE) -> list[str]:
    """The cells of a row, counted in pandas. 100 % is everybody of the arm."""
    out = []
    for arm in ("A", "B"):
        own = PEOPLE[PEOPLE.arm == arm]
        n = int((who[who.arm == arm][name] == yes).sum())
        share = {0: "", 100: " (100)"}.get(100 * n // len(own), "")
        out.append(f"{n}{share or (f' ({100 * n / len(own):.1f})' if n else '')}")
    return out


@pytest.mark.parametrize("make", [pd.DataFrame, pl.from_pandas])
def test_each_variable_has_a_row(make: Any) -> None:
    made = table(make(PEOPLE)).add_count(rows=["HYP", "DIAB", "ASTHMA", "RENAL"])
    assert list(printed(made).items()) == [
        ("Hypertension", by_hand("HYP", 1)),
        ("Diabetes", by_hand("DIAB", "Y")),
        ("ASTHMA", by_hand("ASTHMA", True)),
        ("RENAL", by_hand("RENAL", "Y")),
    ]


def test_it_is_the_same_table_as_the_dictionary() -> None:
    long = {"Diabetes": {"DIAB": "Y"}, "Hypertension": {"HYP": 1}}
    for words in ({}, {"stats": ["n", "%"]}, {"percent_of": ts.NON_MISSING},
                  {"where": {"sex": "F"}}, {"label": "Diseases"}):  # fmt: skip
        short = table().add_count(rows=["DIAB", "HYP"], **words)
        assert printed(short) == printed(table().add_count(rows=long, **words))


def test_a_note_says_how_many_are_missing() -> None:
    made = table().add_count(rows=["DIAB", "HYP", "ASTHMA", "RENAL"])
    assert notes(made) == [
        "A missing value is not counted as yes: Diabetes (1 subject), Hypertension (2 "
        "subjects), RENAL (6 subjects)."
    ]
    women = table().add_count(rows=["DIAB", "HYP"], where={"sex": "M"})
    assert notes(women) == [
        "A missing value is not counted as yes: Hypertension (2 subjects)."
    ]
    assert not notes(table().add_count(rows=["ASTHMA"]))


def test_the_note_is_not_needed_where_100_percent_says_it() -> None:
    made = table().add_count(rows=["DIAB"], percent_of=ts.NON_MISSING)
    assert notes(made) == [
        "Percentages: 100 % is the subjects with a value of Diabetes."
    ]


def test_nobody_has_yes() -> None:
    made = table().add_count(rows=["GOUT", "EMPTY"])
    assert printed(made) == {"Gout": ["0", "0"], "EMPTY": ["0", "0"]}
    assert notes(made) == [
        "A missing value is not counted as yes: Gout (1 subject), EMPTY (8 subjects)."
    ]


def test_another_value_stops() -> None:
    stops(
        lambda: table().add_count(rows=["DIAB", "SMOKER"]),
        r"SMOKER holds 'No', 'Yes'",
        r'add_count\(rows=\["SMOKER"\], yes="Yes"\)',
    )
    stops(lambda: table().add_count(rows=["STATUS"]), r"'ill', 'well'", 'yes="ill"')
    small = PEOPLE.assign(DIAB=["y", "N"] * 4)
    stops(lambda: table(small).add_count(rows=["DIAB"]), "'N', 'y'", 'yes="y"')
    mixed = PEOPLE.assign(DIAB=["Y", "N", "U", "N"] * 2)
    stops(lambda: table(mixed).add_count(rows=["DIAB"]), "'N', 'U', 'Y'", 'yes="Y"')


def test_yes_names_the_value() -> None:
    made = table().add_count(rows=["SMOKER"], yes="Yes")
    assert printed(made) == {"SMOKER": by_hand("SMOKER", "Yes")}
    sick = table().add_count(rows=["STATUS"], yes="ill")
    assert printed(sick) == {"STATUS": by_hand("STATUS", "ill")}
    none = PEOPLE.assign(SMOKER="No")
    assert printed(table(none).add_count(rows=["SMOKER"], yes="Yes")) == {
        "SMOKER": ["0", "0"]
    }
    sign = PEOPLE.assign(SMOKER=[">3", "<=3"] * 4)
    assert printed(table(sign).add_count(rows=["SMOKER"], yes=">3")) == {
        "SMOKER": ["4 (100)", "0"]
    }


def test_yes_that_nobody_has_stops() -> None:
    stops(
        lambda: table().add_count(rows=["SMOKER", "DIAB"], yes="Yes"),
        "DIAB never holds 'Yes'", "'N', 'Y'", "step of its own",
    )  # fmt: skip
    stops(lambda: table().add_count(rows=["HYP"], yes=">0"), "HYP never holds '>0'")
    both = PEOPLE.assign(SMOKER=["Yes", "Y", "No", "No"] * 2)
    stops(
        lambda: table(both).add_count(rows=["SMOKER"], yes="Yes"),
        "SMOKER also holds 'Y'", r'rows=\{"SMOKER": \{"SMOKER": \["Yes", "Y"\]\}\}',
    )  # fmt: skip


def test_wrong_words_stop() -> None:
    new = table()
    stops(lambda: new.add_count(rows=["DIAB", "DIAB"]), "DIAB is listed twice")
    stops(lambda: new.add_count(rows=[]), "rows= needs")
    stops(lambda: new.add_count(rows={"DIAB", "HYP"}), "set has no order", r"\[")
    stops(lambda: new.add_count(rows=["DIAB", 3]), "name of a variable, not 3")
    stops(
        lambda: new.add_count(rows=["DIAB", "Any disease"]),
        "no variable 'Any disease'", '{"Any disease": {}',
    )  # fmt: skip
    stops(lambda: new.add_count(rows={"D": {"DIAB": "Y"}}, yes="Y"), "yes= belongs to")
    stops(lambda: new.add_count("sex", yes="Y"), "yes= belongs to")
    stops(lambda: new.add_count(rows=["SMOKER"], yes=["Yes", "Y"]), "yes= is one value")
    stops(lambda: new.add_count(rows=["DIAB"], where={"DIAB": "Y"}), "both choose DIAB")
    twice = ts.table(
        PEOPLE, id="id", columns="arm", labels={"DIAB": "Ill", "HYP": "Ill"}
    )
    stops(lambda: twice.add_count(rows=["DIAB", "HYP"]), "DIAB and HYP", "'Ill'")
    stops(
        lambda: new.add_rate(rows=["DIAB"], count="subjects", time="HYP"),
        "add_rate", "takes no list",
    )  # fmt: skip


def test_a_name_as_the_text_of_a_row_shows_the_list() -> None:
    stops(lambda: table().add_count(rows="DIAB"), r'rows=\["DIAB"\]')


def test_variables_of_the_subjects_beside_events() -> None:
    events = pd.DataFrame({"id": [1, 1, 2, 4, 5], "bad": ["Y", None, None, "N", "Y"]})
    safety = ts.subject_data(PEOPLE, id="id", by="arm", labels=LABELS)
    made = safety.table(events).add_count(rows=["DIAB", "bad"])
    with_event = PEOPLE[PEOPLE.id.isin(events.id)]
    assert printed(made) == {
        "Diabetes": by_hand("DIAB", "Y", with_event), "bad": ["2 (50.0)", "0"],
    }  # fmt: skip
    assert notes(made) == [
        "Diabetes: only the subjects with a record are counted, 4 of 8.",
        "A missing value is not counted as yes: Diabetes (1 subject), bad (1 subject).",
    ]


def test_two_words_for_yes_show_the_dictionary_at_once() -> None:
    both = PEOPLE.assign(SMOKER=["Y", "N", "Yes", "No"] * 2)
    long = {"SMOKER": {"SMOKER": ["Y", "Yes"]}}
    stops(
        lambda: table(both).add_count(rows=["SMOKER"]),
        "SMOKER holds 'N', 'No', 'Y', 'Yes'",
        r'rows=\{"SMOKER": \{"SMOKER": \["Y", "Yes"\]\}\}',
    )
    assert printed(table(both).add_count(rows=long, stats="n")) == {
        "SMOKER": ["4", "0"]
    }


def test_the_note_names_ten_variables() -> None:
    many = PEOPLE.assign(**{f"F{i:02}FL": PEOPLE.GOUT for i in range(12)})
    (said,) = notes(table(many).add_count(rows=["F*FL"]))
    assert said.endswith("F09FL (1 subject), and 2 more variables.")
    assert "F10FL" not in said
