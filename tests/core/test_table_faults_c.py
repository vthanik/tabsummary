"""The 100 % of rows within rows, and the time of a rate there.

Every expected number is counted again here with pandas, or by hand beside the data.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page, row, share_of

import tabsummary as ts

AGES = {"young": "<50", "old": ">=50"}


def trial(seed: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Subjects, events, and both together. Many subjects have no event."""
    r = np.random.default_rng(seed)
    n = 40
    people = pd.DataFrame(
        {
            "id": range(n),
            "arm": [*"AB"] * (n // 2),
            "sex": r.choice(["F", "M"], n),
            "age": r.integers(30, 70, n),
            "land": r.choice(["x", "y"], n),
            "time": r.integers(1, 9, n).astype(float),
        }
    )
    size = 45
    events = pd.DataFrame(
        {
            "id": r.integers(0, n, size),
            "term": r.choice(["Ache", "Itch", "Rash"], size),
            "grade": r.integers(1, 4, size),
            "visit": r.integers(1, 3, size),
        }
    )
    events["body"] = events["term"].map(
        {"Ache": "Head", "Itch": "Skin", "Rash": "Skin"}
    )
    return people, events, events.merge(people, on="id")


def who(frame: pd.DataFrame) -> int:
    return int(frame["id"].nunique())


def at(frame: pd.DataFrame, **places: str) -> pd.DataFrame:
    """The rows of these places of a table."""
    for name, value in places.items():
        if name == "age":
            frame = frame[(frame["age"] >= 50) == (value == "old")]
        elif value != "All":
            frame = frame[frame[name].astype(str) == value]
    return frame


def cells(table: Any, *columns: str) -> list[tuple[dict[str, str], Any]]:
    """The places of every percentage, and its line in ``.numbers``."""
    out = []
    found = table.numbers
    for _, one in found[found["statistic"] == "percent"].iterrows():
        places = dict(zip(columns, one["group"].split(" | "), strict=True))
        inside = filter(None, one["within"].split(", "))
        places |= dict(p.split(" = ") for p in inside)
        out.append(({**places, one["column"]: one["level"]}, one))
    return out


def study(people: pd.DataFrame, events: pd.DataFrame, **words: Any) -> Any:
    data = ts.subject_data(people, id="id", by="arm")
    return data.table(events, levels={"age": AGES}, **words)


# ---- denominator_by= a column of the subjects


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize(
    ("inside", "base"),
    [
        (["sex", "age"], "sex"),
        (["sex", "age"], "age"),
        (["age", "body"], "age"),
        (["body", "age"], "age"),
        (["age", "body"], "body"),
    ],
)
@pytest.mark.parametrize("place", [None, "land", "visit"])
def test_rows_within_several_rows(
    seed: int, inside: list[str], base: str, place: str | None
) -> None:
    """All subjects of the outer rows are in the 100 %, also those without events."""
    people, events, full = trial(seed)
    table = study(people, events, **share_of(base), row_groups=place, total="All")
    seen = 0
    for places, one in cells(table.add_count("term", inside=inside), "arm"):
        own, mine = at(people, arm=places["arm"]), at(full, **places)
        names = [n for n in (*inside, "term") if n in places]
        if place == "land":
            own = at(own, land=places["land"])
        if base in names:
            names = names[: names.index(base) + 1]
        who_is = {n: places[n] for n in names if n in ("sex", "age")}
        whole = at(own, **who_is)
        if base == "body":  # a class of events: only those who have one
            near = {n: places[n] for n in (*names, "arm", place) if n in places}
            whole = at(full, **near) if "body" in places else whole
        if base not in places:
            continue  # the row above: its 100 % is the column
        assert (one["count"], one["denominator"]) == (who(mine), who(whole)), places
        seen += 1
    assert seen > 20


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("words", [{"pages": "land"}, {"subgroups": "land"}])
def test_pages_and_subgroups_split_the_100_percent(seed: int, words: Any) -> None:
    people, events, full = trial(seed)
    table = study(people, events, denominator_by="sex", **words)
    made = table.add_count("term", inside="sex")
    seen = 0
    for places, one in cells(made, "arm"):
        if "pages" in words:
            places = {**places, "land": one["page"].removeprefix("land: ")}
        own = {k: v for k, v in places.items() if k != "term"}
        want = who(at(full, **places)), who(at(people, **own))
        assert (one["count"], one["denominator"]) == want, places
        seen += 1
    assert seen > 15


def test_the_highest_grade_within_a_sex() -> None:
    """Women 1, 2, 3: grades 1 and 3, grade 2, and no event. Man 4 has no event."""
    people = pd.DataFrame({"id": [1, 2, 3, 4], "sex": [*"FFFM"]})
    events = pd.DataFrame({"id": [1, 1, 2], "grade": [1, 3, 2]})
    table = ts.subject_data(people, id="id").table(
        events, denominator_by="sex", per_subject={"grade": "highest"}
    )
    page = only_page(table.add_count("grade", inside="sex", stats="n/N"))
    assert row(page, "F") == ["2/3"]
    assert [row(page, g) for g in "23"] == [["1/3"], ["1/3"]]


def test_the_sex_itself_counts_the_women_with_an_event() -> None:
    """Two of four women and one of two men have an event."""
    people = pd.DataFrame({"id": range(6), "sex": ["F", "M", "F", "F", "M", "F"]})
    events = pd.DataFrame({"id": [0, 1, 3], "term": "Rash"})
    table = ts.subject_data(people, id="id").table(events, denominator_by="sex")
    page = only_page(table.add_count("sex", stats="n/N (%)"))
    assert [row(page, sex) for sex in "FM"] == [["2/4 (50.0)"], ["1/2 (50.0)"]]


def test_a_comparison_within_a_sex_takes_all_its_subjects() -> None:
    """Women: 1 of 4 in A and 3 of 4 in B, so 50 points more. Each arm has one man."""
    people = pd.DataFrame({"id": range(10), "arm": [*"AAAABBBBAB"],
                           "sex": [*"FFFFFFFFMM"]})  # fmt: skip
    events = pd.DataFrame({"id": [0, 4, 5, 6, 8], "term": "Rash"})
    data = ts.subject_data(people, id="id", by="arm")
    table = data.table(events, denominator_by="sex").add_count("term", inside="sex")
    found = table.add_comparison("difference", "odds ratio", reference="A").numbers
    rash = found[(found["level"] == "Rash") & (found["within"] == "sex = F")]
    values = rash.set_index("statistic")["value"]
    assert values["difference"] == pytest.approx(50)
    assert values["odds ratio"] == pytest.approx((3 / 1) / (1 / 3))


def test_a_limit_looks_at_the_new_100_percent() -> None:
    """1 of 4 women is 25 %, although she is the only one with an event."""
    people = pd.DataFrame({"id": range(5), "sex": [*"FFFFM"]})
    events = pd.DataFrame({"id": [0, 4], "term": ["Rash", "Itch"]})
    table = ts.subject_data(people, id="id").table(events, denominator_by="sex")
    page = only_page(table.add_count("term", inside="sex", at_least="50%"))
    assert [label.strip() for label, _ in page.rows if label.strip()] == ["M", "Itch"]


# ---- at_risk=


PEOPLE = pd.DataFrame({"id": [1, 2, 3, 4, 5, 6], "arm": [*"AAABBB"],
                       "sex": [*"MFMMFM"], "stage": [1, 1, 2, 1, 1, 2]})  # fmt: skip
SKIN = pd.DataFrame({"id": [1, 2, 4, 6], "body": "Skin", "term": "Itch"})


def risky(at_risk: Any, stats: str = "n/N", **words: Any) -> Any:
    table = ts.subject_data(PEOPLE, id="id", by="arm").table(SKIN, **words)
    return table.add_count("term", inside="body", stats=stats, at_risk=at_risk)


def test_two_limits_hold_together() -> None:
    """Men in stage 1: subject 1 in A, subject 4 in B."""
    page = only_page(risky({"Skin": {"sex": "M"}, "Itch": {"stage": 1}}))
    assert row(page, "Skin") == ["1/2", "2/2"]
    assert row(page, "Itch") == ["1/1", "1/1"]


def test_who_is_not_at_risk_is_named_once() -> None:
    notes = only_page(risky({"Skin": {"sex": "M"}})).notes
    assert [n for n in notes if "risk" in n] == [
        "Skin: 100 % is the subjects at risk (sex: M).",
        "Skin: 1 subject with it is not at risk and is not counted.",
    ]


def test_the_explanation_names_the_limit_of_the_row_above() -> None:
    told = str(risky({"Skin": {"sex": "M"}}).explain("Itch", "A"))
    assert "100 % is 2 subjects" in told
    assert "only those at risk of Skin (sex: M)" in told


def test_the_cell_below_shows_its_100_percent_too() -> None:
    page = only_page(risky({"Skin": {"sex": "M"}}, stats="n/N (%)"))
    assert row(page, "Itch") == ["1/2 (50.0)", "2/2 (100)"]


def test_at_risk_stays_inside_another_100_percent() -> None:
    """Men with a record: 1 in A, 4 and 6 in B. All men with Itch: 1, 4, 6."""
    men = {"Skin": {"sex": "M"}}
    for base, want in {
        "with_record": ["1/1", "2/2"], "row_total": ["1/3", "2/3"],
        "body": ["1/1", "2/2"]
    }.items():  # fmt: skip
        page = only_page(risky(men, **share_of(base)))
        assert row(page, "Itch") == want, base
        assert "Skin: 100 % holds only subjects at risk (sex: M)." in page.notes


def test_a_comparison_below_takes_only_those_at_risk() -> None:
    """Men with Itch: 1 of 2 in A, 2 of 2 in B."""
    table = risky({"Skin": {"sex": "M"}}).add_comparison("difference", reference="A")
    found = table.numbers
    found = found[(found["level"] == "Itch") & (found["statistic"] == "difference")]
    assert [*found["value"]] == [pytest.approx(50)]


# ---- rates


RATE = {"count": "events", "time": "time", "time_unit": "years", "per": "1 year"}


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("place", [None, "land"])
def test_a_rate_of_the_women_has_the_time_of_the_women(
    seed: int, place: str | None
) -> None:
    people, events, full = trial(seed)
    table = study(people, events, row_groups=place)
    found = table.add_rate("term", inside=["sex", "age"], stats="rate", **RATE).numbers
    seen = 0
    for _, one in found[found["statistic"] == "rate"].iterrows():
        inside = filter(None, one["within"].split(", "))
        places = {"arm": one["group"], **dict(p.split(" = ") for p in inside)}
        places[one["column"]] = one["level"]
        who_is = {k: v for k, v in places.items() if k != "term"}
        years = at(people, **who_is)["time"].sum()
        rate = len(at(full, **places)) / years if years else float("nan")
        assert one["value"] == pytest.approx(rate, nan_ok=True), places
        seen += 1
    assert seen > 20


def test_a_rate_ratio_within_a_sex() -> None:
    """Women: 1 event in 10 years in A, 3 in 10 years in B. The men have 90 years."""
    people = pd.DataFrame({"id": range(4), "arm": [*"ABAB"], "sex": [*"FFMM"],
                           "time": [10.0, 10, 90, 90]})  # fmt: skip
    events = pd.DataFrame({"id": [0, 1, 1, 1, 2], "term": "Rash"})
    table = ts.subject_data(people, id="id", by="arm").table(events)
    table = table.add_rate("term", inside="sex", stats="rate (ci)", **RATE)
    found = table.add_comparison("rate difference", reference="A").numbers
    here = (found["within"] == "sex = F") & (found["statistic"] == "rate difference")
    assert [*found[here]["value"]] == [pytest.approx(0.2)]


def test_a_cause_in_the_subject_data_has_the_time_of_all() -> None:
    """One of three subjects stopped for pain. All have 12 years, the women 7."""
    people = pd.DataFrame({"id": range(3), "sex": [*"FFM"], "time": [2.0, 5, 5],
                           "cause": ["Pain", None, None]})  # fmt: skip
    data = ts.subject_data(people, id="id")
    every = only_page(data.table().add_rate("cause", stats="{rate:.4f}", **RATE))
    assert row(every, "Pain") == [f"{1 / 12:.4f}"]
    table = data.table().add_rate("cause", inside="sex", stats="{rate:.4f}", **RATE)
    assert row(only_page(table), "Pain") == [f"{1 / 7:.4f}"]
