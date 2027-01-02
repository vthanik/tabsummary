"""``add_comparison(p_adjust=, across=)``: over the rows, or all p-values together.

The expected numbers are from R 4: t.test, chisq.test(correct = FALSE) and p.adjust.
"""

from __future__ import annotations

from typing import Any

import numpy as np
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
ALL: dict[str, str] = {"p_adjust": "holm", "across": "table"}
ROWS: dict[str, str] = {"p_adjust": "holm", "across": "rows"}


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
    made = table().add_comparison("p-value", p_adjust=method, across="table")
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
    made = table().add_comparison("difference (ci)", "p-value", reference="B", **ALL)
    assert "(Holm). Intervals are not adjusted." in notes(made)


def test_several_treatments_and_rows_are_one_group_of_tests() -> None:
    plain = table(columns="three").add_comparison("p-value", reference="A")
    alone = p_values(plain)
    assert len(alone) == 8
    made = table(columns="three").add_comparison("p-value", reference="A", **ALL)
    assert p_values(made) == pytest.approx(multipletests(alone, method="holm")[1])
    usual = table(columns="three").add_comparison(
        "p-value", reference="A", p_adjust="holm"
    )
    assert p_values(usual) != pytest.approx(p_values(made))
    same = table(columns="three").add_comparison(
        "p-value", reference="A", p_adjust="holm", across="treatments"
    )
    assert str(same) == str(usual)


def test_over_the_rows_of_each_treatment() -> None:
    """B and C are each compared with A in four rows: two families of four."""
    plain = table(columns="three").add_comparison("p-value", reference="A")
    found = plain.numbers[plain.numbers["statistic"] == "p"]
    made = table(columns="three").add_comparison("p-value", reference="A", **ROWS)
    fixed = made.numbers[made.numbers["statistic"] == "p"]
    assert [*fixed["group"]] == [*found["group"]]
    for group in ("B", "C"):
        alone = found[found["group"].str.startswith(group)]["value"]
        own = fixed[fixed["group"].str.startswith(group)]["value"]
        assert len(alone) == 4
        assert [*own] == pytest.approx(multipletests(alone, method="holm")[1])
    assert "across the 4 p-values of each comparison in this table (Holm)." in (
        notes(made)
    )


@pytest.mark.parametrize(
    "words",
    [
        {"row_groups": "sex"},
        {"subgroups": "sex"},
        {"stats_in_columns": True},
        {"columns": ["sex", "arm"]},
        {"columns": ["sex", "three"]},
    ],
    ids=str,
)
def test_each_comparison_is_a_family_in_every_layout(words: Any) -> None:
    base = table(**{"columns": "three", **words})
    several = {"reference": ["B"] if "arm" in words.get("columns", ()) else ["A", "B"]}
    alone = base.add_comparison("p-value", **several).numbers
    fixed = base.add_comparison("p-value", **several, **ROWS).numbers
    alone, fixed = (x[x["statistic"] == "p"] for x in (alone, fixed))
    families = alone.groupby(["group", "versus"])
    assert len(families) > 1
    for one, rows in families:
        known = rows["value"].dropna()
        want = multipletests(known, method="holm")[1]
        assert [*fixed.loc[known.index, "value"]] == pytest.approx([*want]), one


def test_comparisons_below_each_other_in_one_column_are_apart() -> None:
    """Of two curves, C against A and C against B both stand in the column of C."""
    rng = np.random.default_rng(3)
    data = PEOPLE.assign(
        **{name: rng.integers(5, 60, 16) for name in ("death", "relapse")}, event=1
    )
    base = ts.table(data, id="id", columns="three")
    for name in ("death", "relapse"):
        words = {"time": name, "event": {"event": 1}, "label": name}
        base = base.add_survival(**words, time_unit="months", stats="median")
    alone = base.add_comparison("p-value", reference=["A", "B"]).numbers
    fixed = base.add_comparison("p-value", reference=["A", "B"], **ROWS).numbers
    alone, fixed = (x[x["statistic"] == "p"] for x in (alone, fixed))
    for one, rows in alone.groupby(["group", "versus"]):
        want = multipletests(rows["value"], method="holm")[1]
        assert len(rows) == 2
        assert [*fixed.loc[rows.index, "value"]] == pytest.approx([*want]), one


def test_each_column_of_p_values_is_a_family_without_a_reference() -> None:
    base = table(columns=["sex", "three"])
    alone = base.add_comparison("p-value").numbers
    fixed = base.add_comparison("p-value", **ROWS).numbers
    alone = alone[alone["kind"] == "p-value"]
    families = alone.groupby("statistic")
    assert [name for name, _ in families] == ["p, A", "p, B", "p, C"]
    for _, rows in families:
        known = rows["value"].dropna()
        want = multipletests(known, method="holm")[1]
        assert [*fixed.loc[known.index, "value"]] == pytest.approx([*want])


def test_families_of_different_size_give_no_number_in_the_note() -> None:
    """Nobody of C has a weight, so C has one p-value and B has two."""
    data = PEOPLE.assign(weight=PEOPLE["weight"].where(PEOPLE["three"] != "C"))
    made = ts.table(data, id="id", columns="three")
    made = made.add_summary("age", "weight", stats="mean")
    made = made.add_comparison("p-value", reference="A", **ROWS)
    assert (
        "p-values are adjusted for multiple testing across the p-values of each "
        "comparison in this table (Holm)."
    ) in notes(made)


def test_without_a_reference_the_rows_are_the_whole_table() -> None:
    made = table().add_comparison("p-value", **ROWS)
    assert str(made) == str(table().add_comparison("p-value", **ALL))


def test_sections_are_together_and_pages_apart() -> None:
    for word, groups in (("row_groups", 1), ("pages", 2)):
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

    stops(add(across="table"), "p_adjust= how", 'p_adjust="holm", across')
    stops(add(p_adjust="holm", across="variables"), "across= is", '"rows" for', "'vari")
    stops(add(across="rows"), "p_adjust= how", 'across="rows"')
    stops(add(p_adjust="dunnett", reference="B", across="rows"), "dunnett", "holm")
    stops(add(p_adjust="dunnett", reference="B", across="table"), "dunnett", "holm")
    stops(add(p_adjust="holm"), 'across="rows"')
    stops(add(p_adjust="holm", reference="B"), 'across="rows"')
    stops(add("difference", reference="B", **ALL), 'Add "p-value"')
    one = ts.table(PEOPLE, id="id", columns="arm").add_count("sex")
    stops(lambda: one.add_comparison("p-value", **ALL), "has a single one")
    stops(lambda: one.add_comparison("p-value", **ROWS), "all rows", "a single one")
    both = ts.table(PEOPLE, id="id", columns="three").add_count("sex")
    stops(lambda: both.add_comparison("p-value", reference="A", **ROWS), "a single one")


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
        lambda: made.add_comparison("p-value", reference="B", p_adjust="holm",
        across="x"),
        'across= is "treatments"', "'x'",
    )  # fmt: skip


@pytest.mark.parametrize("across", ["rows", "table"])
def test_the_row_above_is_not_corrected(across: str) -> None:
    """The note says so, and the number has to agree, also with three treatments."""
    events = PEOPLE.assign(term=[*"XYXYXYXXXXXYXXYX"])[2:]
    made = ts.subject_data(PEOPLE, id="id", by="three").table(
        events[["id", "term"]].drop_duplicates()
    )
    made = made.add_count("term", rows={"Any event": {}})
    plain = made.add_comparison("p-value", reference="A")
    fixed = made.add_comparison(
        "p-value", reference="A", p_adjust="holm", across=across
    )
    assert p_values(fixed)[:2] == p_values(plain)[:2]
    assert p_values(fixed)[2:] != p_values(plain)[2:]
    assert "The p-value of Any event is not adjusted." in notes(fixed)
    assert all(0 < p < 0.9 for p in p_values(plain)[:2])
