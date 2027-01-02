"""How the results of ts.stat print: every value has a line or a column of its own."""

from __future__ import annotations

import re

import numpy as np
import pytest

import tabsummary as ts
from tabsummary.stat import Answer
from tabsummary.stat._show import MOST, RULE, Named, Several

HIGH, LOW = [1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 4.0, 9.0]


def lines(one: object) -> dict[str, str]:
    """The first word of each line and what follows it, without the title."""
    found = (x.split(maxsplit=1) for x in repr(one).splitlines()[1:])
    return {words[0]: words[1] for words in found if len(words) == 2}


def body(one: object) -> list[str]:
    """The lines without the horizontal ones."""
    return [x for x in repr(one).splitlines() if set(x) != {RULE}]


def test_an_answer_prints_its_values_in_parts() -> None:
    answer = ts.stat.t_test(HIGH, LOW)
    text = repr(answer).splitlines()
    assert text[0] == "Welch t test"
    assert set(text[1]) == set(text[-1]) == {RULE}
    assert len(text[1]) == max(map(len, text))
    parts = [x for x in body(answer)[1:] if not x.startswith(" ")]
    assert parts == ["Estimate", "Test", "More"]
    said = lines(answer)
    assert said["measure"] == "mean difference"
    assert said["estimate"] == "-2"
    assert said["p_value"] == f"{answer.p_value:.6g}"
    assert said["mean_1"] == "2.5"
    # each name that prints is an attribute, or a key of more
    for name in said:
        assert hasattr(answer, name) or name in answer.more


def test_what_a_test_does_not_have_is_not_printed() -> None:
    answer = ts.stat.fisher([[1, 2], [3, 4]])
    assert answer.estimate is None
    assert "stimate" not in repr(answer)
    assert "None" not in repr(answer)
    assert body(answer)[:3] == ["Fisher exact test", "Test", body(answer)[2]]
    share = ts.stat.risk_difference([28, 12], denominator=[75, 75])
    assert body(share)[:2] == ["Risk difference", "Estimate"]
    assert "Test" not in body(share)
    assert lines(share)["n"] == "150"


def test_several_answers_print_as_a_table_with_the_groups() -> None:
    found = ts.stat.dunnett({"P": [1, 2, 3], "L": [2, 3, 4], "H": [4, 5, 7]}, "P")
    title, head, first, second, *same = body(found)
    assert title == "Dunnett test"
    assert head.split()[:3] == ["group", "reference", "estimate"]
    assert [first.split()[:2], second.split()[:2]] == [["L", "P"], ["H", "P"]]
    # what is the same in all rows prints once
    assert dict(x.split(maxsplit=1) for x in same) == {
        "measure": "mean difference", "confidence": "0.95",
        "conf_method": "Dunnett", "n": "6",
    }  # fmt: skip
    assert isinstance(found, list)
    assert len(found[:1]) == 1
    assert repr(found[:1]).startswith("Dunnett test")
    assert repr(Several()) == "[]"


def test_a_row_without_an_interval_and_different_tests() -> None:
    found = ts.stat.association([[26, 26, 23, 18, 9], [6, 7, 9, 14, 23]])
    title, head, *_ = body(found)
    assert title == "Results"
    assert "method" in head.split()  # two tests, so each row names its own
    assert "confidence" not in head
    assert lines(found)["confidence"] == "0.95"


def test_a_curve_prints_its_first_rows_and_says_how_many_follow() -> None:
    curve = ts.stat.kaplan_meier([*range(1, 15)], [1, 0] * 7)
    text = body(curve)
    assert text[0] == "Kaplan-Meier curve"
    first = next(i for i, line in enumerate(text) if line.split()[0] == "time")
    assert text[first].split()[:3] == ["time", "at_risk", "events"]
    assert len(text) - first - 2 == MOST
    assert text[-1] == f"... {len(curve.time) - MOST} more rows"


def test_a_model_prints_its_tables() -> None:
    fit = ts.stat.logistic(
        [0, 1, 0, 1, 1, 0, 1, 0, 1, 1],
        {"age": range(1, 11), "sex": list("abababbbaa")},
    )
    text = body(fit)
    assert text[0].startswith("Logistic regression")
    for name in ("estimates", "ratios", "tests", "fit", "levels"):
        assert name in text
        assert hasattr(fit, name)


def test_numbers_by_name() -> None:
    found = ts.stat.describe(LOW)
    assert lines(found)["range"] == "7"
    assert isinstance(found, dict)
    assert repr(Named()) == "{}"


@pytest.mark.parametrize(
    ("value", "text"),
    [({"a": 7.5, "b": 1.0}, "a: 7.5, b: 1"), ([1, 2], "1, 2"),
     (list(range(5)), "list of 5"), (np.array([0.25, 0.5]), "0.25, 0.5"),
     (np.arange(9), "0, 1, 2, 3, 4, 5, 6, 7, 8"), (np.arange(90), "90 values"),
     (np.array([[1.5, 2], [3, 4]]), "(1.5, 2), (3, 4)"), (np.array(7), "7"),
     (np.zeros((30, 2)), "30 x 2 values"), (np.array([]), "0 values"),
     (np.array(["a", "b"]), "a, b")],
)  # fmt: skip
def test_what_stands_in_more(value: object, text: str) -> None:
    answer = Answer("a measure", method="test", more={"it": value}, note="Read this.")
    assert lines(answer)["it"] == text
    assert body(answer)[-1] == "Read this."


def test_expected_counts_print_as_numbers() -> None:
    """Before, they were "ndarray of 2"."""
    one = ts.stat.chi_square([45, 28], denominator=[72, 86])
    rows = one.more["expected"].tolist()
    text = ", ".join(f"({a:.6g}, {b:.6g})" for a, b in rows)
    assert lines(one)["expected"] == text
    assert "ndarray" not in repr(one)


def test_a_long_note_wraps_and_does_not_widen_the_box() -> None:
    note = "The interval is unknown, because too few events are near this time. " * 4
    one = Answer(measure="mean", estimate=1.0, note=note.strip())
    text = repr(one).splitlines()
    assert max(map(len, text)) <= 76
    assert " ".join(note.split()) in " ".join(text)
    many = repr(Several([one, one])).splitlines()
    assert max(map(len, many)) <= 76
    assert " ".join(note.split()) in " ".join(many)


def test_counts_without_a_test_have_no_heading_for_it() -> None:
    text = body(ts.stat.frequencies([2, 6]))
    assert text[0] == "Frequencies"
    assert text[1].split() == ["n", "8"]
    assert "Test" not in text


def test_the_parts_of_a_model_print_as_one_table() -> None:
    sex = list("abababbbaa")
    fit = ts.stat.linear(range(10), {"age": range(1, 11), "sex": sex}, means="sex")
    for part in (
        fit.estimates,
        fit.means,
        fit.differences,
        fit.adjusted_means("sex"),
        fit.predict({"age": [1, 2], "sex": ["a", "b"]}),
    ):
        text = body(part)
        assert "estimate" in text[1]
        assert sum("Estimate" in x for x in text) <= 1
    assert body(fit.means)[0] == "Adjusted mean"
    assert isinstance(fit.estimates, tuple)
    assert "columns" in body(fit.estimates[:1])[1]
    one = repr(fit.estimates[0])
    assert "columns" in one
    assert "references" not in one  # It has none.


def test_an_answer_inside_an_answer_prints_short() -> None:
    time, event, group = [1, 2, 3, 4, 5, 6], [1, 1, 0, 1, 1, 0], list("ababab")
    text = body(ts.stat.survival_difference(time, event, group, 3, reference="b"))
    first = next(x for x in text if x.strip().startswith("first"))
    assert re.fullmatch(r"\s+first\s+[\d.]+ \([\d.]+ to [\d.]+\)", first)
    assert max(map(len, text)) < 95


def test_a_curve_at_several_times_prints_as_one_table() -> None:
    time, event = [1, 2, 3, 4, 5, 6], [1, 1, 0, 1, 1, 0]
    curve = ts.stat.kaplan_meier(time, event)
    share = ts.stat.cumulative_incidence(time, event)
    for part in (curve.at([1, 2, 4]), share.at([1, 2, 4])):
        text = body(part)
        assert text[1].split()[0] == "measure"
        assert sum("std_error" in x for x in text) == 1
    assert body(curve.at([1, 2]))[1].split()[-1] == "at_risk"


def test_what_an_emax_model_expects_prints_as_one_table() -> None:
    dose = [0, 0, 1, 1, 2, 2, 4, 4, 8, 8]
    fit = ts.stat.emax([1.0, 1.2, 3.1, 2.9, 4.2, 4.0, 5.1, 4.8, 5.6, 5.9], dose)
    text = body(fit.predict({"dose": [1, 2, 3]}))
    assert sum("std_error" in x for x in text) == 1
