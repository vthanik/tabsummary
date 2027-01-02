"""``add_comparison(correct_for=, across="variables")``: all p-values together.

The expected numbers are from R 4: t.test, chisq.test(correct = FALSE) and p.adjust.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from statsmodels.stats.multitest import multipletests
from table_data import only_page, row, stops

import tabsummary as ts

AGE = [61, 70, 58, 66, 71, 64, 69, 75, 52, 49, 60, 55, 57, 48, 63, 51]
WEIGHT = [80, 72, 91, 66, 77, 85, 69, 90, 71, 70, 82, 60, 75, 66, 79, 58]
PEOPLE = pd.DataFrame(
    {
        "id": range(16),
        "arm": [*"AAAAAAAABBBBBBBB"],
        "three": [*"AAAAABBBBBBCCCCC"],
        "age": AGE,
        "weight": WEIGHT,
        "sex": [*"FMFMMFMMFFFMFFMF"],
        "site": [*"XXYYXYXYYYXYYYXY"],
    }
)
ALONE = [0.000481103302467, 0.076170547559079, 0.130570018115736, 0.301699582478348]
TOGETHER = {
    "holm": [0.00192441320987, 0.22851164267724, 0.26114003623147, 0.30169958247835],
    "bonferroni": [0.00192441320987, 0.30468219023632, 0.52228007246294, 1.0],
    "hommel": [0.00192441320987, 0.19585502717360, 0.26114003623147, 0.30169958247835],
    "fdr": [0.00192441320987, 0.15234109511816, 0.17409335748765, 0.30169958247835],
    "by": [0.00400919418723, 0.31737728149616, 0.36269449476593, 0.62854079682989],
}
ALL: dict[str, str] = {"correct_for": "holm", "across": "variables"}


def table(**words: Any) -> Any:
    made = ts.table(PEOPLE, id="id", **{"columns": "arm", **words})
    return made.add_summary("age", "weight", stats="mean").add_count("sex", "site")


def p_values(made: Any) -> list[float]:
    found = made.numbers
    return [*found[found["statistic"] == "p"]["value"]]


def notes(made: Any) -> str:
    return "\n".join(only_page(made).notes)


@pytest.mark.parametrize("method", TOGETHER)
def test_the_numbers_of_r(method: str) -> None:
    plain = table().add_comparison("p-value")
    assert p_values(plain) == pytest.approx(ALONE, rel=1e-9)
    made = table().add_comparison("p-value", correct_for=method, across="variables")
    assert p_values(made) == pytest.approx(TOGETHER[method], rel=1e-9)
    assert made.numbers["value"].size == plain.numbers["value"].size


def test_the_cells_and_the_note() -> None:
    made = table().add_comparison("p-value", **ALL)
    page = only_page(made)
    assert [row(page, x)[-1] for x in ("age", "weight", "sex", "site")] == [
        "0.002", "0.229", "0.261", "0.302",
    ]  # fmt: skip
    assert notes(made).endswith(
        "p-values are adjusted for multiple testing across the 4 p-values of this "
        "table (Holm)."
    )


def test_intervals_are_named_only_if_they_stand_there() -> None:
    made = table().add_comparison("difference (ci)", "p-value", to="B", **ALL)
    assert "(Holm). Intervals are not adjusted." in notes(made)


def test_several_treatments_and_rows_are_one_group_of_tests() -> None:
    plain = table(columns="three").add_comparison("p-value", to="A")
    alone = p_values(plain)
    assert len(alone) == 8
    made = table(columns="three").add_comparison("p-value", to="A", **ALL)
    assert p_values(made) == pytest.approx(multipletests(alone, method="holm")[1])
    usual = table(columns="three").add_comparison("p-value", to="A", correct_for="holm")
    assert p_values(usual) != pytest.approx(p_values(made))
    same = table(columns="three").add_comparison(
        "p-value", to="A", correct_for="holm", across="treatments"
    )
    assert str(same) == str(usual)


def test_sections_are_together_and_pages_apart() -> None:
    for word, groups in (("sections", 1), ("pages", 2)):
        words = {word: "sex"}
        base = ts.table(PEOPLE, id="id", columns="arm", **words)
        base = base.add_summary("age", "weight", stats="mean")
        alone = p_values(base.add_comparison("p-value"))
        size = len(alone) // groups
        parts = [alone[i : i + size] for i in range(0, len(alone), size)]
        want = [p for part in parts for p in multipletests(part, method="holm")[1]]
        made = base.add_comparison("p-value", **ALL)
        assert p_values(made) == pytest.approx(want)
        said = "2 p-values of this page" if groups > 1 else "4 p-values of this table"
        assert all(said in "\n".join(page.notes) for page in made.pages)


def test_a_missing_p_value_does_not_count() -> None:
    data = PEOPLE.assign(nobody=[1.0, *[None] * 15])
    made = ts.table(data, id="id", columns="arm")
    made = made.add_summary("age", "weight", "nobody", stats="mean")
    made = made.add_comparison("p-value", **ALL)
    want = multipletests(ALONE[:2], method="holm")[1]
    assert p_values(made)[:2] == pytest.approx(want)
    assert row(only_page(made), "nobody")[-1] == "NE"
    assert "across the 2 p-values" in notes(made)


def test_other_decimals_hold_for_the_corrected_number() -> None:
    made = table().precision(p=".4f").add_comparison("p-value", **ALL)
    assert row(only_page(made), "sex")[-1] == "0.2611"


def test_errors() -> None:
    def add(*words: str, **said: Any) -> Any:
        return lambda: table().add_comparison(*(words or ("p-value",)), **said)

    stops(add(across="variables"), "correct_for= how", 'correct_for="holm", across')
    stops(add(correct_for="holm", across="rows"), "across= is", "'rows'")
    stops(add(correct_for="dunnett", to="B", across="variables"), "dunnett", "holm")
    stops(add(correct_for="holm"), 'across="variables"')
    stops(add(correct_for="holm", to="B"), 'across="variables"')
    stops(add("difference", to="B", **ALL), 'Add "p-value"')
    one = ts.table(PEOPLE, id="id", columns="arm").add_count("sex")
    stops(lambda: one.add_comparison("p-value", **ALL), "has a single one")


def test_one_known_p_value_gets_no_note() -> None:
    data = PEOPLE.assign(nobody=[1.0, *[None] * 15])
    made = ts.table(data, id="id", columns="arm")
    made = made.add_summary("age", "nobody", stats="mean")
    made = made.add_comparison("p-value", **ALL)
    assert p_values(made)[0] == pytest.approx(ALONE[0])
    assert "adjusted" not in notes(made)


def test_a_wrong_across_is_named_before_all_else() -> None:
    made = table()
    stops(
        lambda: made.add_comparison("p-value", to="B", correct_for="holm", across="x"),
        'across= is "treatments"', "'x'",
    )  # fmt: skip
