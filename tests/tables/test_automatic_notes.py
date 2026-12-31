"""What a table says about its cells without being asked, and only where it is true."""

import re

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(8),
        "arm": ["A"] * 4 + ["B"] * 4,
        "age": [50, 61, 47, 70, 66, 58, 49, 73],
        "sex": ["F", "M", "F", "M", "M", "F", "F", "M"],
        "base": ["Low", "High", "Low", "High", "Low", "Low", "High", "High"],
        "last": ["Low", "Low", "High", "High", "Low", "High", "High", "Low"],
    }
)
EVENTS = pd.DataFrame(
    {
        "id": [0, 0, 0, 1, 4, 5, 5],
        "term": ["Rash", "Cough", "Cough", "Rash", "Cough", "Rash", "Nausea"],
        "grade": [1, 2, 1, 2, 2, 1, 2],
    }
)
ONCE = "Each subject is counted once in each row and can be in more than one row."
STUDY = ts.subject_data(PEOPLE, id="id", by="arm")


def head(table: object) -> str:
    """What stands between the first two lines over the whole width."""
    return str(table).split("\n─")[0]


# ---- n (%) in the headings


def test_a_table_of_events_says_what_its_cells_show() -> None:
    assert head(STUDY.counts(EVENTS, "term")).count("n (%)") == 2


def test_it_stays_away_where_the_table_says_it_already() -> None:
    own = STUDY.counts(EVENTS, {"term": "Preferred term, n (%)"})
    assert head(own).count("n (%)") == 1
    flags = STUDY.counts(EVENTS, flags={"Any event, n (%)": {}})
    assert str(flags).count("n (%)") == 1
    both = STUDY.counts(EVENTS, "term").stats(categories="n (%) [events]")
    assert head(both).count("n (%)") == 2


def test_with_levels_beside_each_other_it_stands_once_for_each_group() -> None:
    table = STUDY.counts(
        EVENTS, ["term", "grade"], highest="grade", across="levels"
    )
    assert head(table).count("n (%)") == 2
    below = STUDY.counts(
        EVENTS, ["term", "grade"], highest="grade", across="levels", place="below"
    )
    assert head(below).count("n (%)") == 1


@pytest.mark.parametrize("by", [None, "arm"])
def test_a_cross_table_says_it_behind_the_name_of_its_columns(by: str | None) -> None:
    table = ts.crosstab(PEOPLE, rows="base", columns={"last": "Last value"}, by=by)
    assert head(table).count("Last value, n (%)") == (1 if by is None else 2)
    own = ts.crosstab(PEOPLE, rows="base", columns={"last": "Last, n (%)"}, by=by)
    assert "n (%), n (%)" not in head(own)
    counts = ts.crosstab(PEOPLE, rows="base", columns="last", by=by)
    assert re.search(r"last, n(?! \()", head(counts.stats(categories="n")))
    several = counts.stats(categories=["n", "percent"])
    assert "last, " not in head(several)


def test_it_can_be_removed_like_every_text() -> None:
    assert "n (%)" not in head(STUDY.counts(EVENTS, "term").texts({"n (%)": ""}))


# ---- a subject in several rows


def test_a_subject_in_several_rows_is_said() -> None:
    assert ONCE in STUDY.counts(EVENTS, "term").notes
    assert ONCE in STUDY.counts(EVENTS, ["term"], at_least=1).notes


def test_it_is_not_said_where_it_is_not_so() -> None:
    first = EVENTS.drop_duplicates("id")
    assert ONCE not in STUDY.counts(first, "term").notes
    # The highest grade has a note of its own
    table = STUDY.counts(EVENTS, ["term", "grade"], highest="grade")
    assert ONCE not in table.notes
    # Conditions are no list of events
    flags = {"Any": {}, "Severe": {"grade": 2}}
    assert ONCE not in STUDY.counts(EVENTS, flags=flags).notes
    # Rows are counted, not subjects
    assert ONCE not in STUDY.counts(EVENTS, "term", unit="events").notes
    # Two rows of one class are not two rows of the same kind
    two = EVENTS.assign(organ="Skin").drop_duplicates("id")
    assert ONCE not in STUDY.counts(two, ["organ", "term"]).notes
    # Those who are in two rows are not shown
    assert ONCE not in STUDY.counts(EVENTS, "term", levels={"term": ["Rash"]}).notes


# ---- the names of the effects


def test_a_median_difference_names_its_estimate() -> None:
    table = STUDY.summary("age").stats("median")
    note = "Median difference: Hodges-Lehmann estimate"
    assert f"{note}, Moses interval." in table.compare("A").notes
    assert f"{note}." in table.compare("A", "median difference").notes


def test_a_standardized_difference_says_what_it_is() -> None:
    note = (
        "Standardized difference: difference in means or proportions divided by the "
        "pooled SD"
    )
    table = STUDY.summary(["age", "sex"])
    assert f"{note}." in table.compare("A", "standardized difference").notes
    more = table.compare("A", "standardized difference (ci)").notes
    assert f"{note}, normal interval." in more


# ---- abbreviations


def test_one_abbreviation_is_not_several() -> None:
    table = STUDY.summary("age").stats("mean (sd)")
    assert table.abbreviations().notes == ("Abbreviation: SD, standard deviation.",)
    more = table.compare("A").abbreviations().notes[-1]
    assert more == "Abbreviations: CI, confidence interval; SD, standard deviation."
    line = "Abbreviation: SD, standard deviation."
    assert table.abbreviations().texts({line: ""}).notes == ()


def test_a_ratio_is_explained_only_where_the_table_has_it() -> None:
    table = STUDY.summary("sex").compare("A", "odds ratio (ci)")
    named = table.texts({"Odds ratio": "OR"}).abbreviations()
    assert named.notes[-1] == (
        "Abbreviations: CI, confidence interval; OR, odds ratio."
    )
    heart = STUDY.summary({"age": "HR (beats/min)"}).stats("mean (sd)")
    assert "HR" not in heart.abbreviations().notes[-1]
