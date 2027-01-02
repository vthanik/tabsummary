"""``ts.FREQUENCY``, ``ts.EVENTS``, ``ts.N`` and the other words in figures."""

from __future__ import annotations

from functools import partial
from typing import Any

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError

PEOPLE = pd.DataFrame({"id": [1, 2, 3, 4], "arm": ["A", "A", "B", "B"]})
EVENTS = pd.DataFrame({
    "id": [1, 2, 2, 1, 3], "arm": ["A", "A", "A", "A", "B"],
    "term": ["Ache", "Ache", "Rash", "Itch", "Ache"],
})  # fmt: skip


def draw(name: str, data: Any = EVENTS, **more: Any) -> Any:
    words = {"id": "id", "by": "arm", "out_of": PEOPLE, **more}
    return getattr(ts.plot, name)(data, "term", **words)


def stops(call: Any) -> str:
    with pytest.raises(InputError) as found:
        call()
    return str(found.value)


def first(plot: Any) -> str:
    column = next(c for c in ("label", "name", "term", "category", "spoke")
                  if c in plot.numbers)  # fmt: skip
    return str(plot.numbers[column].iloc[0])


@pytest.mark.parametrize("name", ["bars", "radar", "dots", "butterfly"])
def test_the_most_frequent_first(name: str) -> None:
    data = pd.concat([EVENTS, EVENTS.assign(term="Cough").iloc[:1]])
    plot = draw(name, data, sort=ts.FREQUENCY)
    assert first(plot) == first(draw(name, data)) == "Ache"
    for old in ("subjects", "frequency"):
        assert "Did you mean ts.FREQUENCY?" in stops(
            lambda old=old: draw(name, data, sort=old)
        )
    assert "ts.ROW has no meaning here" in stops(lambda: draw(name, sort=ts.ROW))


@pytest.mark.parametrize("name", ["bars", "radar"])
def test_what_100_percent_is(name: str) -> None:
    def percents(**more: Any) -> list[float]:
        found = draw(name, **more).numbers
        return [float(x) for x in found.loc[found["group"] == "B", "percent"]][:1]

    assert percents() == percents(percent_of=ts.N) == [50.0]
    assert percents(percent_of=ts.WITH_RECORD) == [100.0]
    for old, word in {"N": "ts.N", "with a record": "ts.WITH_RECORD"}.items():
        said = stops(lambda old=old: draw(name, percent_of=old))
        assert f"Did you mean {word}?" in said
    said = stops(lambda: draw(name, percent_of=ts.ROW))
    assert "ts.ROW has no meaning here" in said and "ts.N" in said


def test_a_treatment_or_a_column_with_the_name_of_a_word() -> None:
    swap = {"B": "subjects"}
    data, people = EVENTS.replace({"arm": swap}), PEOPLE.replace({"arm": swap})
    more = pd.DataFrame({"id": [3, 4], "arm": ["subjects"] * 2, "term": ["Rash"] * 2})
    both = pd.concat([data, more])
    assert first(draw("bars", both, out_of=people, sort="subjects")) == "Rash"
    column = EVENTS.assign(frequency=[3, 3, 1, 2, 3])
    assert first(draw("bars", column, sort="frequency")) == "Rash"


# ---- ts.EVENTS, ts.ALPHABET and ts.START

SEVERAL = pd.concat([EVENTS, EVENTS.iloc[[2, 2, 2]]])
"""Ache: 3 subjects, 3 events. Rash: 1 subject, 4 events. Itch: 1 and 1."""
COUNTED = ["bars", "radar", "dots", "butterfly", "heatmap"]


def sorted_by(name: str, sort: Any, data: Any = SEVERAL, **more: Any) -> str:
    """The first term of this figure."""
    people = more.pop("out_of", PEOPLE)
    if name == "heatmap":
        plot = ts.plot.heatmap(
            data, "term", id="id", by="arm", sort=sort, out_of=people
        )
        return str(plot.numbers["row"].iloc[0])
    return first(draw(name, data, sort=sort, out_of=people, **more))


@pytest.mark.parametrize("name", COUNTED)
def test_the_most_events_first(name: str) -> None:
    assert sorted_by(name, ts.FREQUENCY) == "Ache"
    assert sorted_by(name, ts.EVENTS) == "Rash"
    assert sorted_by(name, [ts.EVENTS, ts.ALPHABET]) == "Rash"


@pytest.mark.parametrize("name", COUNTED)
def test_the_alphabet(name: str) -> None:
    data = SEVERAL.replace({"term": {"Itch": "Aaa"}})
    assert sorted_by(name, ts.ALPHABET, data) == "Aaa"
    assert sorted_by(name, ts.EVENTS, data) == "Rash"


@pytest.mark.parametrize("name", COUNTED)
def test_the_old_text_of_an_order_shows_the_new_word(name: str) -> None:
    for old, word in {
        "events": "ts.EVENTS", "alphabet": "ts.ALPHABET",
        "alphabetical": "ts.ALPHABET", "ts.EVENTS": "ts.EVENTS",
    }.items():  # fmt: skip
        for said in (old, ["A", old]):
            with pytest.raises(InputError, match=f"Did you mean {word}\\?"):
                sorted_by(name, said)
    with pytest.raises(InputError, match=r"ts\.START has no meaning here"):
        sorted_by(name, ts.START)


@pytest.mark.parametrize("old", ["events", "alphabet", "alphabetical"])
def test_an_order_with_the_name_of_a_word(old: str) -> None:
    """A treatment and a variable of the user win, and their text is never the word."""
    swap = {"arm": {"B": old}}
    more = pd.DataFrame({"id": [3, 4], "arm": [old] * 2, "term": ["Itch"] * 2})
    data, people = pd.concat([SEVERAL.replace(swap), more]), PEOPLE.replace(swap)
    assert sorted_by("bars", old, data, out_of=people) == "Itch"
    column = SEVERAL.assign(**{old: SEVERAL["term"].map(dict(Itch=1, Ache=2, Rash=3))})
    assert sorted_by("bars", old, column) == "Itch"
    assert sorted_by("bars", ts.EVENTS, column) == "Rash"


def test_a_rule_for_each_column_shows_the_word() -> None:
    data = SEVERAL.assign(system="Skin")
    words: dict[str, Any] = {"sections": "system", "levels": {"term": ["Rash", "Ache"]}}
    assert "sort={'term': ts.ALPHABET}" in stops(
        lambda: draw("dots", data, ascending={"term": True}, **words)
    )
    said = stops(lambda: draw("dots", data, sort="nothing"))
    assert "ts.FREQUENCY, ts.EVENTS, ts.ALPHABET, or a variable" in said


LANES = pd.DataFrame({
    "who": ["c", "a", "b"], "size": [30, 10, 20], "alphabet": [2, 3, 1],
})  # fmt: skip


def lanes(name: str, data: Any, **more: Any) -> list[str]:
    plot = getattr(ts.plot, name)(data, "size", id="who", **more)
    return list(dict.fromkeys(plot.numbers["subject"]))


@pytest.mark.parametrize("name", ["waterfall", "swimmer"])
def test_the_alphabet_of_the_subjects(name: str) -> None:
    plain = LANES.drop(columns="alphabet")
    assert lanes(name, plain) == ["c", "b", "a"]
    assert lanes(name, plain, sort=ts.ALPHABET) == ["a", "b", "c"]
    assert lanes(name, plain, sort=[ts.ALPHABET], ascending=[False]) == [
        "c",
        "b",
        "a",
    ]
    assert "Did you mean ts.ALPHABET?" in stops(
        lambda: lanes(name, plain, sort="alphabet")
    )
    assert "ts.EVENTS has no meaning here" in stops(
        lambda: lanes(name, plain, sort=ts.EVENTS)
    )
    assert lanes(name, LANES, sort="alphabet") == ["b", "c", "a"]
    assert lanes(name, LANES, sort=ts.ALPHABET) == ["a", "b", "c"]


PERIODS = pd.DataFrame({
    "id": [7, 7, 7], "what": ["Rash", "Ache", "Cough"], "from": [1, 5, 9],
    "to": [3, 6, 12],
})  # fmt: skip
BARS = {"start": "from", "end": "to", "text": "what"}


def periods(data: Any = PERIODS, bars: Any = BARS, **more: Any) -> list[str]:
    plot = ts.plot.timeline(data, 7, id="id", bars=bars, **more)
    return [str(x) for x in plot.numbers["text"]]


def test_the_first_day_of_a_timeline() -> None:
    assert periods() == periods(sort=ts.START) == ["Rash", "Ache", "Cough"]
    assert periods(sort=ts.START, ascending=False) == ["Cough", "Ache", "Rash"]
    assert periods(sort=ts.ALPHABET) == ["Ache", "Cough", "Rash"]
    assert periods(bars={"Effects": BARS}, sort={"Effects": ts.ALPHABET})[0] == "Ache"
    for old, word in {
        "start": "ts.START", "alphabet": "ts.ALPHABET",
        "alphabetical": "ts.ALPHABET",
    }.items():  # fmt: skip
        for more in ({"sort": old}, {"sort": [old]}):
            assert f"Did you mean {word}?" in stops(lambda more=more: periods(**more))
    assert "ts.FREQUENCY has no meaning here" in stops(
        lambda: periods(sort=ts.FREQUENCY)
    )


@pytest.mark.parametrize("old", ["start", "alphabet", "events"])
def test_a_variable_of_a_timeline_with_the_name_of_a_word(old: str) -> None:
    data = PERIODS.assign(**{old: [3, 1, 2]})
    assert periods(data, sort=old) == ["Ache", "Cough", "Rash"]
    assert periods(data, sort=ts.START) == ["Rash", "Ache", "Cough"]


@pytest.mark.parametrize(
    ("name", "args", "old"),
    [("upset", (EVENTS, "term"), "sets"),
     ("missing", (pd.DataFrame({"id": [1, 2], "x": [1.0, None]}),), "missing")],
)  # fmt: skip
def test_where_no_variable_can_stand_the_text_stays(
    name: str, args: Any, old: str
) -> None:
    call = partial(getattr(ts.plot, name), *args, id="id")
    assert call(sort=["subjects", old]) is not None
    for word in (ts.FREQUENCY, ts.EVENTS, ts.ALPHABET, ts.START):
        for sort in (word, ["subjects", word]):
            said = stops(partial(call, sort=sort))
            assert f"write 'subjects' or '{old}', not" in said and str(word) in said
