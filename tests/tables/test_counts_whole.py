"""What 100% is in ``ts.counts``, recounted with pandas for many small tables."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import pytest

import tabular_summary as ts

Rule = Callable[[pd.Series], pd.Series]

AGES: list[tuple[Any, dict[str, Rule]]] = [
    (
        {"60-69": ">=60, <70", "70+": ">=70"},
        {"60-69": lambda x: (x >= 60) & (x < 70), "70+": lambda x: x >= 70},
    ),
    (
        {"65": 65, "Below 65": "<65", "All": ">0"},
        {"65": lambda x: x == 65, "Below 65": lambda x: x < 65, "All": lambda x: x > 0},
    ),
]
RACES: list[tuple[Any, dict[str, Rule]]] = [
    (
        ["White", "Black", "Asian"],
        {
            "White": lambda x: x == "White",
            "Black": lambda x: x == "Black",
            "Asian": lambda x: x == "Asian",
        },
    ),
    (
        {"White": "White", "Other": ["Black", "Asian", "Native"]},
        {
            "White": lambda x: x == "White",
            "Other": lambda x: x.isin(["Black", "Asian", "Native"]),
        },
    ),
]


def random_data(seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Subjects, and few events, so that most values have no event."""
    r = np.random.default_rng(seed)
    n = int(r.integers(12, 30))
    subjects = pd.DataFrame(
        {
            "id": range(n),
            "arm": np.where(
                np.arange(n) % 3 == 0, "A", np.where(r.random(n) < 0.5, "B", "C")
            ),
            "age": r.integers(58, 76, n),
            "race": r.choice(["White", "Black", "Asian", "Native"], n),
            "sex": r.choice(["F", "M"], n),
        }
    )
    who = r.integers(0, n, int(r.integers(4, 12)))
    events = pd.DataFrame(
        {
            "id": who,
            "term": r.choice(["Rash", "Pain"], len(who)),
            "grade": r.integers(1, 5, len(who)),
            "week": r.integers(1, 9, len(who)),
        }
    )
    return subjects, events


def cells(table: ts.Result) -> dict[tuple[str, str, str], tuple[int, int]]:
    """The n and the N of every cell by group, level and the levels above."""
    found = table.numbers
    found = found[found["statistic"].isin(["n", "N"])]
    out = found.pivot_table(
        index=["group", "level", "within"], columns="statistic", values="value"
    )
    return {
        k: (int(n), int(big))
        for k, n, big in zip(out.index, out["n"], out["N"], strict=True)
    }


ARMS = {
    "A": ["A"],
    "B": ["B"],
    "C": ["C"],
    "B or C": ["B", "C"],
    "Total": ["A", "B", "C"],
}


@pytest.mark.parametrize("seed", range(12))
@pytest.mark.parametrize("copied", [True, False])
@pytest.mark.parametrize(
    ("column", "said", "rules"),
    [("age", *one) for one in AGES] + [("race", *one) for one in RACES],
)
def test_a_level_of_the_subjects_has_all_its_subjects(
    seed: int, copied: bool, column: str, said: Any, rules: dict[str, Rule]
) -> None:
    subjects, events = random_data(seed)
    full = events.merge(subjects[["id", "arm", "age", "race"]], on="id")
    trial = ts.subject_data(
        subjects, id="id", by="arm", pool={"B or C": ["B", "C"]}, total=True
    )
    table = trial.counts(
        full.drop(columns="arm") if copied else events,
        [column, "term"], percent_of=column, levels={column: said},
    ).stats("n/N (%)")  # fmt: skip
    found = cells(table)
    for name, arms in ARMS.items():
        own = subjects[subjects["arm"].isin(arms)]
        rows = full[full["arm"].isin(arms)]
        for level, rule in rules.items():
            whole = int(rule(own[column]).sum())
            mine = rows[rule(rows[column])]
            assert found[name, level, ""] == (mine["id"].nunique(), whole)
            for term in {*full[rule(full[column])]["term"]}:
                n = mine[mine["term"] == term]["id"].nunique()
                assert found[name, term, level] == (n, whole)


AGE, IN_AGE = AGES[0]


def people(subjects: pd.DataFrame) -> ts.SubjectData:
    return ts.subject_data(subjects, id="id", by="arm", total=True)


ARMS_AND_TOTAL = {name: ARMS[name] for name in ("A", "B", "C", "Total")}


@pytest.mark.parametrize("seed", range(20))
def test_two_columns_of_the_subjects_have_all_their_subjects(seed: int) -> None:
    subjects, events = random_data(seed)
    full = events.merge(subjects, on="id")
    levels = {"age": AGE, "sex": ["F", "M"]}
    options: Any = {"levels": levels, "percent_of": ["age", "sex"]}
    trial = people(subjects)
    inner = cells(trial.counts(events, ["age", "sex"], **options).stats("n/N (%)"))
    block = cells(trial.counts(events, "age", within="sex", **options).stats("n/N (%)"))
    side = trial.counts(events, ["age", "sex"], across="levels", **options)
    beside = cells(side.stats("n/N (%)"))
    for name, arms in ARMS_AND_TOTAL.items():
        own = subjects[subjects["arm"].isin(arms)]
        rows = full[full["arm"].isin(arms)]
        for sex in ("F", "M"):
            for level, rule in IN_AGE.items():
                whole = int((rule(own["age"]) & (own["sex"] == sex)).sum())
                mine = rows[rule(rows["age"]) & (rows["sex"] == sex)]
                want = (mine["id"].nunique(), whole)
                assert inner[name, sex, level] == want
                assert beside[name, sex, level] == want
                if (name, level, f"sex = {sex}") in block:
                    assert block[name, level, f"sex = {sex}"] == want
        for level, rule in IN_AGE.items():  # the row above women and men has both
            n = rows[rule(rows["age"])]["id"].nunique()
            assert inner[name, level, ""] == (n, int(rule(own["age"]).sum()))


@pytest.mark.parametrize("seed", range(20))
def test_a_level_of_the_data_has_all_its_rows(seed: int) -> None:
    """The weeks of a level that have no rash count in 100% of the rash too."""
    subjects, events = random_data(seed)
    full = events.merge(subjects, on="id")
    trial = people(subjects)
    table = trial.counts(
        events, ["term", "week"], percent_of="week",
        levels={"week": {"Early": "<4", "Late": ">=4"}},
    ).stats("n/N (%)")  # fmt: skip
    mixed = trial.counts(
        events, ["term", "week"], percent_of=["week", "sex"], within="sex",
        levels={"week": {"Early": "<4", "Late": ">=4"}, "sex": ["F", "M"]},
    ).stats("n/N (%)")  # fmt: skip
    found, both = cells(table), cells(mixed)
    for name, arms in ARMS_AND_TOTAL.items():
        rows = full[full["arm"].isin(arms)]
        for term in {*full["term"]}:
            for level, own in (
                ("Early", rows[rows["week"] < 4]), ("Late", rows[rows["week"] >= 4])
            ):  # fmt: skip
                mine = own[own["term"] == term]
                want = (mine["id"].nunique(), own["id"].nunique())
                assert found[name, level, term] == want
                for sex in ("F", "M"):
                    a, b = (x[x["sex"] == sex]["id"].nunique() for x in (mine, own))
                    where = f"sex = {sex} | {term}"
                    assert both.get((name, level, where), (0, b)) == (a, b)


@pytest.mark.parametrize("seed", range(20))
def test_missing_and_others_have_all_their_subjects(seed: int) -> None:
    subjects, events = random_data(seed)
    subjects.loc[subjects.index % 4 == 1, "race"] = None
    full = events.merge(subjects, on="id")
    table = people(subjects).counts(
        events, "race", percent_of="race", at_least=3, others="Other races"
    )
    found = cells(table.stats("n/N (%)"))
    rows = {level for _, level, _ in found}
    for name, arms in ARMS_AND_TOTAL.items():
        own = subjects[subjects["arm"].isin(arms)]
        mine = full[full["arm"].isin(arms)]
        for level in rows:

            def of(x: pd.Series, level: str = level) -> pd.Series:
                if level == "Missing":
                    return x.isna()
                if level == "Other races":
                    return x.notna() & ~x.isin(rows)
                return x == level

            want = (mine[of(mine["race"])]["id"].nunique(), int(of(own["race"]).sum()))
            assert found[name, level, ""] == want


@pytest.mark.parametrize("seed", range(12))
def test_the_highest_level_the_comparison_and_the_time_use_the_same_100(
    seed: int,
) -> None:
    subjects, events = random_data(seed)
    subjects["days"] = 100 + 7 * subjects["id"]
    full = events.merge(subjects, on="id")
    trial = people(subjects)
    table = trial.counts(
        events, ["age", "grade"], highest="grade", percent_of="age",
        levels={"age": AGE, "grade": [1, 2, 3, 4]}, time_at_risk="days",
        time_unit="days",
    )  # fmt: skip
    shares = table.stats("n/N (%)")
    found = cells(shares)
    compared = shares.compare("A").tables["comparisons"]
    top = full.groupby("id")["grade"].transform("max")
    years = table.stats("{n} {at risk} {years:.2f}").numbers
    years = years.set_index(["group", "level", "within", "statistic"])["value"]
    for level, rule in IN_AGE.items():
        share = {}
        for name, arms in ARMS_AND_TOTAL.items():
            own = subjects[subjects["arm"].isin(arms) & rule(subjects["age"])]
            mine = full[full["arm"].isin(arms) & rule(full["age"])]
            whole = len(own)
            n = mine["id"].nunique()
            assert found[name, level, ""] == (n, whole)
            assert years[name, level, "", "at risk"] == whole
            assert years[name, level, "", "years"] == pytest.approx(
                own["days"].sum() / 365.25
            )
            share[name] = n / whole if whole else np.nan
            for grade in range(1, 5):
                n = mine[top[mine.index] == grade]["id"].nunique()
                assert found[name, str(grade), level] == (n, whole)
        rows = (compared["level"] == level) & (compared["within"] == "")
        one = compared[rows & (compared["group"] == "B")].iloc[0]
        if np.isfinite([share["A"], share["B"]]).all():
            assert one["estimate"] == pytest.approx(100 * (share["B"] - share["A"]))


def test_a_row_without_the_column_uses_the_level_of_its_subjects() -> None:
    """Only women of one age have it, and 100% is their whole level."""
    subjects = pd.DataFrame(
        {"id": range(8), "arm": ["A", "B"] * 4, "age": [61, 62, 63, 64, 71, 72, 73, 74]}
    )
    events = pd.DataFrame({"id": [0, 1], "term": "Rash"})
    table = ts.subject_data(subjects, id="id", by="arm").counts(
        events, "term", percent_of="age", levels={"age": AGE}
    )
    assert cells(table.stats("n/N (%)"))["A", "Rash", ""] == (1, 2)
