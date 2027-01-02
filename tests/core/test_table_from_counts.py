"""Every count and its 100 %, recounted here with pandas for many small trials.

The trials are random, with few events, so that many cells have nobody. The pilot
study at the end is public CDISC data; its counts are typed from the printed report of
the study, table 14-5.01.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import pytest
from pilot import ARMS, pilot
from table_data import only_page, row, share_of

import tabsummary as ts


def trial(seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    r = np.random.default_rng(seed)
    n = int(r.integers(12, 30))
    people = pd.DataFrame(
        {
            "id": range(n),
            "arm": np.where(np.arange(n) % 3 == 0, "A", r.choice(["B", "C"], n)),
            "sex": r.choice(["F", "M"], n),
            "age": r.integers(58, 76, n),
        }
    )
    size = int(r.integers(6, 40))
    events = pd.DataFrame(
        {
            "id": r.integers(0, n, size),
            "body": r.choice(["Skin", "Head"], size),
            "grade": r.integers(1, 5, size),
            "visit": r.integers(1, 3, size),
        }
    )
    events["term"] = events["body"] + r.choice([" pain", " itch", " burn"], size)
    events.loc[r.random(size) < 0.15, "term"] = None
    return people, events


Cell = tuple[str, str, str]


def numbers(table: Any) -> dict[Cell, tuple[int, int]]:
    """Count and 100 % by column, by the place of the row, and by its value."""
    found = table.numbers
    found = found[found["statistic"] == "percent"]
    keys = zip(found["group"], found["within"], found["level"], strict=True)
    out = dict(zip(keys, zip(found["count"], found["denominator"], strict=True),
                   strict=True))  # fmt: skip
    assert len(out) == len(found), "two numbers for one cell"
    return {k: (int(n), int(whole)) for k, (n, whole) in out.items()}


def who(frame: pd.DataFrame) -> int:
    return int(frame["id"].nunique())


Base = Callable[[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame], int]
BASES: dict[str, Base] = {
    # the subjects of the column, their events in this section, those of the same
    # class, and the events of the row in all treatments
    "column_n": lambda people, events, near, every: who(people),
    "with_value": lambda people, events, near, every: who(near),  # of all classes
    "with_record": lambda people, events, near, every: who(events),
    "row_total": lambda people, events, near, every: who(every),
    "body": lambda people, events, near, every: who(near),
}


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("by_visit", [False, True])
def test_terms_within_their_class(seed: int, base: str, by_visit: bool) -> None:
    people, events = trial(seed)
    full = events.merge(people, on="id")
    table = ts.subject_data(people, id="id", by="arm").table(
        events, row_groups="visit" if by_visit else None, total="All", **share_of(base)
    )
    found = numbers(table.add_count("term", inside="body"))
    seen = 0
    for (arm, within, level), ours in found.items():
        places = dict(p.split(" = ") for p in within.split(", ")) if within else {}
        own = people if arm == "All" else people[people["arm"] == arm]
        every = full
        if by_visit:
            every = every[every["visit"] == int(places["visit"])]
        events_of = every[every["id"].isin(own["id"])]
        body = places.get("body", level)
        near = events_of[events_of["body"] == body]
        every = every[every["body"] == body]
        if "body" in places:  # a term in its class
            known = every["term"]
            every = every[known.isna() if level == "Missing" else known == level]
            if base == "with_value":
                near = events_of[events_of["term"].notna()]
        elif base == "with_value":
            near = events_of  # each event has a class
        n = who(every[every["id"].isin(own["id"])])
        assert ours == (n, BASES[base](own, events_of, near, every)), (within, level)
        seen += n > 0
    assert seen > 5


AGES: dict[str, Any] = {"60-69": ">=60, <70", "70+": ">=70", "Any age": ">0"}


def of_age(level: str, age: pd.Series) -> pd.Series:
    return {"60-69": (age >= 60) & (age < 70), "70+": age >= 70}.get(level, age > 0)


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("base", ["column_n", "row_total", "sex", "age"])
def test_events_within_classes_of_the_subjects(seed: int, base: str) -> None:
    """An age class has all its subjects in its 100 %, also those without events."""
    people, events = trial(seed)
    full = events.merge(people, on="id")
    table = ts.subject_data(people, id="id", by="arm").table(
        events, total="All", row_groups="sex", **share_of(base), levels={"age": AGES}
    )
    found = numbers(table.add_count("term", inside="age"))
    seen = 0
    for (arm, within, level), ours in found.items():
        places = dict(p.split(" = ") for p in within.split(", "))
        own = people if arm == "All" else people[people["arm"] == arm]
        own = own[own["sex"] == places["sex"]]
        rows = full[full["sex"] == places["sex"]]
        name = places.get("age", level)
        rows = rows[of_age(name, rows["age"])]
        if "age" in places:
            known = rows["term"]
            rows = rows[known.isna() if level == "Missing" else known == level]
        mine = rows[rows["id"].isin(own["id"])]
        whole = {
            "column_n": own, "sex": own, "age": own[of_age(name, own["age"])],
            "row_total": rows,
        }[base]  # fmt: skip
        assert ours == (who(mine), who(whole)), (arm, within, level)
        seen += who(mine) > 0
    assert seen > 5


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("pick", ["highest", "lowest"])
@pytest.mark.parametrize("base", ["column_n", "with_record", "row_total"])
def test_the_highest_grade_in_columns(seed: int, pick: str, base: str) -> None:
    """Each subject stands in one column of a row: the highest grade of that row."""
    people, events = trial(seed)
    full = events.merge(people, on="id")
    table = ts.subject_data(people, id="id", by="arm").table(
        events, columns=["arm", "grade"], per_subject={"grade": pick}, **share_of(base)
    )
    made = table.add_count("body").numbers
    made = made[made["statistic"] == "percent"]
    assert len(made) > 10
    for one in made.itertuples():
        arm, grade = one.group.split(" | ")
        rows = full[(full["arm"] == arm) & (full["body"] == one.level)]
        top = rows.groupby("id")["grade"].agg("max" if pick == "highest" else "min")
        whole = {
            "column_n": int((people["arm"] == arm).sum()),
            "with_record": who(full[full["arm"] == arm]),
            "row_total": who(rows),
        }[base]
        want = (int((top == int(grade)).sum()), whole)
        assert (one.count, one.denominator) == want, (arm, grade, one.level)


@pytest.mark.parametrize("seed", range(4))
def test_subgroups_and_two_kinds_of_columns(seed: int) -> None:
    people, events = trial(seed)
    full = events.merge(people, on="id")
    data = ts.subject_data(people, id="id", by="arm")
    beside = numbers(data.table(events, columns=["arm", "sex"]).add_count("body"))
    below = numbers(data.table(events, subgroups="sex").add_count("body"))
    seen = 0
    for (group, within, level), ours in {**beside, **below}.items():
        arm, _, sex = group.partition(" | ")
        sex = sex or within.removeprefix("sex = ")
        own = people[people["arm"] == arm]
        own = own[own["sex"] == sex] if sex else own
        rows = full[(full["body"] == level) & full["id"].isin(own["id"])]
        assert ours == (who(rows), len(own)), (group, within, level)
        seen += 1
    assert seen == len(beside) + len(below) > 20


def test_subjects_without_events_are_in_100_percent_of_their_sex() -> None:
    """Two of four women have a rash: 50 %, wherever the sex stands."""
    people = pd.DataFrame({"id": range(6), "sex": list("FFFFMM")})
    events = pd.DataFrame({"id": [0, 1, 4], "term": "Rash"})
    data = ts.subject_data(people, id="id")
    above = data.table(
        events, row_groups="sex", denominator_by="sex", count_stats="n/N (%)"
    ).add_count("term")
    inside = data.table(events, denominator_by="sex", count_stats="n/N (%)").add_count(
        "term", inside="sex"
    )
    for table in (above, inside):
        cells = [c[0] for label, c in only_page(table).rows if "Rash" in label]
        assert cells == ["2/4 (50.0)", "1/2 (50.0)"]


# ---- the CDISC pilot study


def pilot_events(**words: Any) -> Any:
    data = ts.subject_data(
        pilot("adsl"), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
    )
    return data.table(pilot("adae"), **words)


def test_adverse_events_as_in_the_printed_report() -> None:
    table = pilot_events(where={"TRTEMFL": "Y"})
    words: dict[str, Any] = {"stats": "n (%) [events]"}
    table = table.add_count(rows="ANY BODY SYSTEM", **words)
    page = only_page(table.add_count("AEDECOD", inside="AEBODSYS", **words))
    assert [c[0].split("\n")[0] for c in page.columns] == [*ARMS]
    for label, want in {
        "ANY BODY SYSTEM": ["65 (75.6) [281]", "77 (91.7) [412]", "76 (90.5) [433]"],
        "CARDIAC DISORDERS": ["12 (14.0) [26]", "13 (15.5) [30]", "15 (17.9) [30]"],
        "SINUS BRADYCARDIA": ["2 (2.3) [2]", "7 (8.3) [10]", "8 (9.5) [12]"],
        "ATRIAL FIBRILLATION": ["1 (1.2) [1]", "1 (1.2) [1]", "3 (3.6) [5]"],
    }.items():
        assert row(page, label) == want
