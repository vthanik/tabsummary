"""``ts.counts`` with ``.compare()``: inner rows, order by the difference, flags."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

import tabular_summary as ts
from tabular_summary import stat

RANDOM = np.random.default_rng(7)
PEOPLE = pd.DataFrame(
    {
        "id": range(60),
        "arm": np.repeat(["Low", "Placebo", "High"], 20),
        "sex": RANDOM.choice(["F", "M"], 60),
        "origin": RANDOM.choice(["North", "South", "West"], 60),
        "ill": RANDOM.choice(["Y", "N"], 60),
    }
)
EVENTS = pd.DataFrame(
    {
        "id": RANDOM.choice(60, 150),
        "body": RANDOM.choice(["Skin", "Liver", "Heart"], 150),
        "grade": RANDOM.choice([1, 2, 3], 150),
        "serious": RANDOM.choice(["Y", "N"], 150),
        "died": RANDOM.choice(["Y", "N"], 150),
    }
)
EVENTS["term"] = EVENTS["body"].str[0] + RANDOM.choice(list("abc"), 150)
ALL = EVENTS.merge(PEOPLE, on="id")
STUDY = ts.subject_data(PEOPLE, id="id", by="arm",
                        levels={"arm": ["Placebo", "Low", "High"]})  # fmt: skip


def rows(result: ts.Result) -> list[tuple[int, str]]:
    return [(r.indent, r.label) for r in result._board.rows]


def n_percent(n: int, whole: int) -> str:
    return (
        "0" if not n else f"{n} (100)" if n == whole else f"{n} ({100 * n / whole:.1f})"
    )


def share(data: pd.DataFrame, arm: str) -> tuple[int, int]:
    return data[data["arm"] == arm]["id"].nunique(), 20


def difference(data: pd.DataFrame, arm: str = "Low") -> float:
    (a, n), (b, m) = share(data, arm), share(data, "Placebo")
    return 100 * a / n - 100 * b / m


def compared(result: ts.Result) -> dict[tuple[str, str, str], float]:
    found = result.tables["comparisons"]
    keys = zip(found["within"], found["level"], found["group"], strict=True)
    return dict(zip(keys, found["estimate"], strict=True))


# ---- the levels inside a row


def test_the_levels_of_highest_are_compared_too() -> None:
    table = STUDY.counts(EVENTS, ["body", "grade"], highest="grade")
    found = table.compare("Placebo", "difference (ci)")
    estimates = compared(found)
    for body in ("Skin", "Liver", "Heart"):
        own = ALL[ALL["body"] == body]
        worst = own[own["grade"] == own.groupby("id")["grade"].transform("max")]
        for grade in (1, 2, 3):
            some = worst[worst["grade"] == grade]
            expected = difference(some)
            assert estimates[body, str(grade), "Low"] == pytest.approx(expected)
            column = next(c.key for c in found._board.columns if c.role == "effect")
            cell = found.cell(f"{body} > {grade}", column)
            assert cell.startswith(f"{expected:.1f} (")


@pytest.mark.parametrize("measure", ["risk ratio", "odds ratio"])
def test_the_ratios_and_p_values_of_the_levels(measure: str) -> None:
    table = STUDY.counts(EVENTS, ["body", "grade"], highest="grade")
    found = table.compare("Placebo", f"{measure} (ci)", groups=["Low"])
    own = ALL[ALL["body"] == "Skin"]
    worst = own[own["grade"] == own.groupby("id")["grade"].transform("max")]
    a, b = (share(worst[worst["grade"] == 2], arm)[0] for arm in ("Low", "Placebo"))
    assert a and b
    expected = a / b if measure == "risk ratio" else a * (20 - b) / (b * (20 - a))
    assert compared(found)["Skin", "2", "Low"] == pytest.approx(expected)
    tests = found.p_values("fisher").tables["tests"]
    p = tests[(tests["within"] == "Skin") & (tests["level"] == "2")]["p_value"].iloc[0]
    fisher = stat.fisher([[a, 20 - a], [b, 20 - b]])
    assert p == pytest.approx(fisher.p_value)


def test_the_levels_print_once_below_a_top_row() -> None:
    top = {"Any event": "any"}
    table = STUDY.counts(EVENTS, "grade", highest="grade", top_rows=top)
    assert rows(table) == [(0, "Any event"), (1, "1"), (1, "2"), (1, "3")]
    beside = STUDY.counts(
        EVENTS, "grade", highest="grade", top_rows=top, across="levels"
    )
    assert rows(beside) == [(0, "Any event")]


# ---- what 100% is


@pytest.mark.parametrize("columns", ["sex", ["sex", "body"]])
def test_a_base_of_the_subjects_ignores_where(columns: Any) -> None:
    data = ALL if "body" in columns else PEOPLE
    table = STUDY.counts(data, columns, where={"ill": "Y"}, percent_of="sex")
    assert "Percentages are based on subjects with the same sex." in table.notes
    for sex in "FM":
        whole = int(((PEOPLE["arm"] == "Low") & (PEOPLE["sex"] == sex)).sum())
        for body in [None] if data is PEOPLE else [None, "Skin"]:
            some = data[(data["ill"] == "Y") & (data["sex"] == sex)]
            some = some if body is None else some[some["body"] == body]
            n = share(some, "Low")[0]
            label = sex if body is None else f"{sex} > {body}"
            assert table.cell(label, "Low") == n_percent(n, whole)


@pytest.mark.parametrize("frame", [lambda d: d, pl.from_pandas])
def test_a_column_that_only_the_subjects_have(frame: Any) -> None:
    table = ts.counts(
        frame(EVENTS), {"origin": "Region", "body": "Class"}, id="id", by="arm",
        out_of=frame(PEOPLE), percent_of="origin",
    )  # fmt: skip
    for origin in ("North", "South", "West"):
        of = (PEOPLE["arm"] == "Low") & (PEOPLE["origin"] == origin)
        n = share(ALL[ALL["origin"] == origin], "Low")[0]
        assert table.cell(origin, "Low") == n_percent(n, of.sum())


# ---- a row and its inner row with the same name


def test_the_outer_row_of_two_with_the_same_name() -> None:
    data = pd.DataFrame({"id": range(9), "q": "Rash", "t": ["Rash"] * 5 + ["Itch"] * 4})
    table = STUDY.counts(data, {"q": "Query", "t": "Term"}).stats("n")
    assert table.cell("Rash", "Low") == "9"
    assert table.cell("Rash > Rash", "Low") == "5"
    assert len(table.rows_behind("Rash", "Low")) == 9


# ---- the order of the difference


def by_difference(data: pd.DataFrame, column: str, arm: str = "Low") -> list[str]:
    found = {text: difference(own, arm) for text, own in data.groupby(column)}
    total = data.groupby(column)["id"].nunique()
    return sorted(found, key=lambda x: (-found[x], -total[x], x))


def test_the_largest_difference_first_at_each_level() -> None:
    table = STUDY.counts(EVENTS, ["body", "term"], sort="effect")
    found = table.compare("Placebo")
    expected = []
    for body in by_difference(ALL, "body"):
        expected += [(0, body)]
        expected += [(1, t) for t in by_difference(ALL[ALL["body"] == body], "term")]
    assert rows(found) == expected
    said = "Rows are ordered by the difference for Low, largest first."
    assert said in found.notes
    high = table.compare("Placebo", groups=["High"])
    assert [label for deep, label in rows(high) if not deep] == by_difference(
        ALL, "body", "High"
    )
    assert "Rows are ordered by the difference, largest first." in high.notes


def test_the_order_of_one_column_and_what_stays_at_the_end() -> None:
    data = EVENTS.assign(term=EVENTS["term"].mask(EVENTS.index % 9 == 0))
    table = STUDY.counts(
        data, ["body", "term"], sort={"body": "alphabet", "term": "effect"},
        top_rows={"Any": "any"},
    ).compare("Placebo", groups=["Low"], place="below")  # fmt: skip
    names = [r.label for r in table._board.rows if r.kind in ("any", "outer")]
    assert names == ["Any", "Heart", "Liver", "Skin"]
    known = data.merge(PEOPLE, on="id")
    skin = [r.label for r in table._board.rows if r.block == "|Skin"]
    skin = [x for x in skin if x in {*EVENTS["term"], "Missing"}]
    own = known[known["body"] == "Skin"]
    assert skin == [*by_difference(own, "term"), "Missing"]


def test_the_order_needs_a_comparison() -> None:
    table = STUDY.counts(EVENTS, "term", sort="effect")
    with pytest.raises(ts.InputError, match=r"\.compare\("):
        str(table)
    with pytest.raises(ts.InputError, match=r"\.compare\("):
        _ = table.p_values().frame
    with pytest.raises(ts.InputError, match="stands first"):
        STUDY.counts(EVENTS, "term", sort=["alphabet", "effect"])


# ---- conditions below a condition


def test_conditions_below_a_condition() -> None:
    flags = {
        "Any": {},
        "Serious": {"serious": "Y", "Died": {"died": "Y"}, "Skin": {"body": "Skin"}},
    }
    table = STUDY.counts(EVENTS, flags=flags)
    assert rows(table) == [(0, "Any"), (0, "Serious"), (1, "Died"), (1, "Skin")]
    serious = ALL[ALL["serious"] == "Y"]
    for label, some in {
        "Serious": serious,
        "Serious > Died": serious[serious["died"] == "Y"],
        "Serious > Skin": serious[serious["body"] == "Skin"],
    }.items():
        n = share(some, "Low")[0]
        assert table.cell(label, "Low") == f"{n} ({100 * n / 20:.1f})"
        found = compared(table.compare("Placebo"))
        above, _, name = label.rpartition(" > ")
        assert found[above, name, "Low"] == pytest.approx(difference(some))


def test_conditions_below_a_condition_and_columns() -> None:
    flags = {"Serious": {"serious": "Y", "Died": {"died": "Y"}}}
    worst = STUDY.counts(EVENTS, "grade", flags=flags, highest="grade")
    assert rows(worst)[:5] == [
        (0, "Serious"), (1, "1"), (1, "2"), (1, "3"), (1, "Died"),
    ]  # fmt: skip
    with pytest.raises(ts.InputError, match="below another one"):
        STUDY.counts(EVENTS, "body", flags=flags)


def test_rows_in_the_order_of_levels_are_not_called_ordered_by_the_difference() -> None:
    levels = {"grade": ["1", "2", "3"]}
    options: Any = {"highest": "grade", "levels": levels}
    kept = STUDY.counts(EVENTS, "grade", sort="effect", **options).compare("Placebo")
    assert [text for _, text in rows(kept)] == levels["grade"]
    assert not [x for x in kept.notes if "ordered by" in x]
    with pytest.raises(ts.InputError, match="from the lowest to the highest"):
        STUDY.counts(EVENTS, "grade", sort={"grade": "effect"}, **options)
