"""What the final review found: an order that nobody gave, and a treatment under N."""

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {"id": [1, 2, 3, 4], "arm": ["Drug", "Drug", "Placebo", "Placebo"]}
)
EVENTS = pd.DataFrame({
    "id": [1, 1, 2, 3], "term": ["Rash", "Itch", "Rash", "Rash"],
    "given": ["Drug", "Drug", "Drug", "Placebo"],
    "level": ["Normal", "High", "Low", "Normal"],
})  # fmt: skip
TRIAL = ts.subject_data(PEOPLE, id="id", by="arm")


def test_no_message_suggests_an_order_of_a_text() -> None:
    """From A to Z, High is the lowest. Copied, it hides each high value."""
    levels = {"level": {"Low": "Low", "Normal": "Normal", "High": "High"}}
    table = TRIAL.table(EVENTS, columns=["arm", "level"], levels=levels)
    say = r"per_subject=\{'level': \[\.\.\.\]\}.*your order.*A to Z"
    with pytest.raises(ts.InputError, match=say):
        _ = table.add_count(rows="Any").numbers
    with pytest.raises(ts.InputError, match=r"is text.*your order.*\[\.\.\.\]"):
        TRIAL.table(EVENTS, per_subject={"level": "highest"})


@pytest.mark.parametrize("place", ["columns", "pages", "row_groups"])
def test_the_treatment_of_the_records_does_not_split_the_table(place: str) -> None:
    """Rash was 2 of 4 subjects, and it is 2 of the 2 with the drug."""
    words: dict[str, Any] = {place: "given"}
    with pytest.raises(ts.InputError, match=f"{place}= given .* Write {place}='arm'"):
        TRIAL.table(EVENTS, **words)
    other = EVENTS.assign(given=["Drug", "Drug", "Placebo", "Placebo"])
    TRIAL.table(other, **words)  # not the same groups, so it says something else


def test_one_value_for_everybody_is_no_second_treatment() -> None:
    one = ts.subject_data(PEOPLE, id="id", by="arm", where={"arm": "Drug"})
    one.table(EVENTS, columns="given").add_count("term")


def test_a_function_that_stops_says_so() -> None:
    table = TRIAL.table().add_summary("id", stats=[lambda x: 1 / 0])
    with pytest.raises(ts.InputError, match=r"your function .* stopped: .*zero"):
        _ = table.numbers


def test_the_page_number_is_no_page_column() -> None:
    with pytest.raises(ts.InputError, match=r"\.page_header\(right="):
        str(TRIAL.table().add_count("arm").title("Page {page}"))


@pytest.mark.parametrize("word", ["to_pandas", "df", "data"])
def test_who_looks_for_a_data_frame_finds_numbers(word: str) -> None:
    with pytest.raises(AttributeError, match=r"\.numbers, a data frame"):
        getattr(TRIAL.table(), word)
