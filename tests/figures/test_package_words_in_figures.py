"""The rules and the names of the data in figures: ``sort=`` and ``sort_by=``."""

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
    words = {"id": "id", "by": "arm", "subject_data": PEOPLE, **more}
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
    plot = draw(name, data, sort="frequency")
    assert first(plot) == first(draw(name, data)) == "Ache"


@pytest.mark.parametrize("name", ["bars", "radar"])
def test_what_100_percent_is(name: str) -> None:
    def percents(**more: Any) -> list[float]:
        found = draw(name, **more).numbers
        return [float(x) for x in found.loc[found["group"] == "B", "percent"]][:1]

    assert percents() == percents(denominator="column_n") == [50.0]
    assert percents(denominator="with_record") == [100.0]
    for said, rule in {"N": "column_n", "with a record": "with_record"}.items():
        text = stops(lambda said=said: draw(name, denominator=said))
        assert f'Did you mean denominator="{rule}"?' in text
        text = stops(lambda said=said: draw(name, denominator_by=said))
        assert f'Write denominator="{rule}" for this rule.' in text
    for rule in ("row_total", "with_value"):
        text = stops(lambda rule=rule: draw(name, denominator=rule))
        assert "has no meaning here" in text and '"column_n", "with_record".' in text
    assert "row_total" not in stops(lambda: draw(name, denominator_by="row"))


# ---- the order

SEVERAL = pd.concat([EVENTS, EVENTS.iloc[[2, 2, 2]]])
"""Ache: 3 subjects, 3 events. Rash: 1 subject, 4 events. Itch: 1 and 1."""
COUNTED = ["bars", "radar", "dots", "butterfly", "heatmap"]


def sorted_by(name: str, data: Any = SEVERAL, **more: Any) -> str:
    """The first term of this figure."""
    people = more.pop("subject_data", PEOPLE)
    if name == "heatmap":
        plot = ts.plot.heatmap(
            data, "term", id="id", by="arm", subject_data=people, **more
        )
        return str(plot.numbers["row"].iloc[0])
    return first(draw(name, data, subject_data=people, **more))


@pytest.mark.parametrize("name", COUNTED)
def test_the_three_rules(name: str) -> None:
    data = SEVERAL.replace({"term": {"Itch": "Aaa"}})
    assert sorted_by(name, data, sort="frequency") == "Ache"
    assert sorted_by(name, data, sort="events") == "Rash"
    assert sorted_by(name, data, sort="alphabetical") == "Aaa"
    assert sorted_by(name, data, sort=["events", "alphabetical"]) == "Rash"


@pytest.mark.parametrize("name", COUNTED)
def test_another_text_shows_the_right_rule(name: str) -> None:
    for said, rule in {
        "subjects": "frequency", "event": "events", "alphabet": "alphabetical",
    }.items():  # fmt: skip
        for sort in (said, ["events", said]):
            text = stops(lambda sort=sort: sorted_by(name, sort=sort))
            assert f'Did you mean sort="{rule}"?' in text
        text = stops(lambda said=said: sorted_by(name, sort_by=said))
        assert f'Write sort="{rule}" for this rule.' in text
    text = stops(lambda: sorted_by(name, sort="start"))
    assert "sort='start' has no meaning here" in text
    text = stops(lambda: sorted_by(name, sort="A"))
    assert 'write sort_by="A"' in text
    text = stops(lambda: sorted_by(name, sort="events", sort_by="A"))
    assert "Write only one of them." in text


@pytest.mark.parametrize("name", COUNTED)
@pytest.mark.parametrize("rule", ["frequency", "events", "alphabetical"])
def test_a_name_of_the_user_is_never_a_rule(name: str, rule: str) -> None:
    """2 have the Itch in the arm with this name, 1 the Ache."""
    swap = {"arm": {"B": rule}}
    more = pd.DataFrame({"id": [3, 4], "arm": [rule] * 2, "term": ["Itch"] * 2})
    data, people = pd.concat([SEVERAL.replace(swap), more]), PEOPLE.replace(swap)
    assert sorted_by(name, data, subject_data=people, sort_by=rule) == "Itch"
    column = SEVERAL.assign(**{rule: SEVERAL["term"].map(dict(Itch=1, Ache=2, Rash=3))})
    assert sorted_by(name, column, sort_by=rule) == "Itch"
    want = {"frequency": "Ache", "events": "Rash", "alphabetical": "Ache"}[rule]
    assert sorted_by(name, column, sort=rule) == want


def test_a_variable_with_the_name_effect() -> None:
    data = EVENTS.assign(effect=[3, 3, 1, 2, 3])
    assert first(draw("dots", data, sort_by="effect")) == "Rash"


def test_a_rule_for_one_variable_and_a_name_for_another() -> None:
    """The classes by the alphabet, and the terms by arm B, where only Ache occurs."""
    system = {"Ache": "Whole body", "Rash": "Skin", "Itch": "Whole body"}
    data = SEVERAL.assign(system=SEVERAL["term"].map(system))
    words: dict[str, Any] = {"row_groups": "system"}
    plot = draw(
        "dots", data, sort={"system": "alphabetical"}, sort_by={"term": "B"}, **words
    )
    assert list(dict.fromkeys(plot.numbers["name"])) == ["Rash", "Ache", "Itch"]
    both = {"term": "alphabetical"}, {"term": "B"}
    text = stops(lambda: draw("dots", data, sort=both[0], sort_by=both[1], **words))
    assert "Write only one of them for 'term'." in text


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
    assert lanes(name, plain, sort="alphabetical") == ["a", "b", "c"]
    assert lanes(name, plain, sort=["alphabetical"], ascending=[False]) == [
        "c",
        "b",
        "a",
    ]
    assert 'Write sort="alphabetical" for this rule.' in stops(
        lambda: lanes(name, plain, sort_by="alphabet")
    )
    assert "sort='events' has no meaning here" in stops(
        lambda: lanes(name, plain, sort="events")
    )
    assert lanes(name, LANES, sort_by="alphabet") == ["b", "c", "a"]
    assert lanes(name, LANES, sort="alphabetical") == ["a", "b", "c"]


PERIODS = pd.DataFrame({
    "id": [7, 7, 7], "what": ["Rash", "Ache", "Cough"], "from": [1, 5, 9],
    "to": [3, 6, 12],
})  # fmt: skip
BARS = {"start": "from", "end": "to", "text": "what"}


def periods(data: Any = PERIODS, bars: Any = BARS, **more: Any) -> list[str]:
    plot = ts.plot.timeline(data, 7, id="id", bars=bars, **more)
    return [str(x) for x in plot.numbers["text"]]


def test_the_first_day_of_a_timeline() -> None:
    assert periods() == periods(sort="start") == ["Rash", "Ache", "Cough"]
    assert periods(sort="start", ascending=False) == ["Cough", "Ache", "Rash"]
    assert periods(sort="alphabetical") == ["Ache", "Cough", "Rash"]
    assert (
        periods(bars={"Effects": BARS}, sort={"Effects": "alphabetical"})[0] == "Ache"
    )
    for said, rule in {"begin": "start", "alphabet": "alphabetical"}.items():
        text = stops(lambda said=said: periods(sort=said))
        assert f'"{rule}"' in text
    for name in ("start", "alphabet"):
        text = stops(lambda name=name: periods(sort_by=name))
        assert "for this rule." in text
    assert "sort='frequency' has no meaning here" in stops(
        lambda: periods(sort="frequency")
    )


@pytest.mark.parametrize("old", ["start", "alphabet", "events"])
def test_a_variable_of_a_timeline_with_the_name_of_a_word(old: str) -> None:
    data = PERIODS.assign(**{old: [3, 1, 2]})
    assert periods(data, sort_by=old) == ["Ache", "Cough", "Rash"]
    assert periods(data, sort="start") == ["Rash", "Ache", "Cough"]


@pytest.mark.parametrize(
    ("name", "args", "old"),
    [("upset", (EVENTS, "term"), "sets"),
     ("missing", (pd.DataFrame({"id": [1, 2], "x": [1.0, None]}),), "missing")],
)  # fmt: skip
def test_where_no_variable_can_stand_the_text_stays(
    name: str, args: Any, old: str
) -> None:
    call = partial(getattr(ts.plot, name), *args, id="id")
    assert call(sort=["frequency", old]) is not None
    for word in ("subjects", "events", "alphabetical", "start", "id"):
        for sort in (word, ["frequency", word]):
            assert f"sort=: {word!r} is not known" in stops(partial(call, sort=sort))
