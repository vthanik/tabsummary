"""``.p_values(mark_tests=True)``: a mark at each p-value names its test."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
import tabreport as tr

import tabsummary as ts

DATA = pd.DataFrame(
    {
        "arm": [*"AAAAAABBBBBB"],
        "age": [50, 61, 58, 70, 44, 52, 66, 71, 49, 80, 77, 69],
        "sex": [*"FMFMFFMMMFMM"],
        "ill": [*"ynnnyyynynnn"],
    }
)
MIXED = {"age": "wilcoxon", "sex": "fisher", "ill": "fisher"}


def table(**words: Any) -> ts.Result:
    one = ts.summary(DATA, ["age", "sex", "ill"], by="arm")
    return one.p_values(MIXED, mark_tests=True, **words)


def test_each_p_value_has_the_mark_of_its_test() -> None:
    found = table()
    text = str(found)
    first, second = (note for note in found.notes if note[0] in "ᵃᵇᶜ")
    assert first.startswith("ᵃ Wilcoxon")
    assert second == "ᵇ Fisher exact test."
    assert text.count("ᵃ") == 2  # one cell, one note
    assert text.count("ᵇ") == 3  # two cells, one note
    assert not any("p-value:" in note for note in found.notes)


def test_the_cell_itself_has_no_mark() -> None:
    assert table().cell("age", "p") == ts.summary(
        DATA, ["age"], by="arm"
    ).p_values("wilcoxon").cell("age", "p")


def test_one_test_for_all_needs_no_marks() -> None:
    one = ts.summary(DATA, ["sex", "ill"], by="arm")
    plain = one.p_values("fisher")
    marked = one.p_values("fisher", mark_tests=True)
    assert str(marked) == str(plain)


def test_numbers_if_letters_have_another_meaning() -> None:
    one = ts.summary(DATA, ["age", "sex"], by="arm").stats("mean (sd)")
    tests = {"age": "anova", "sex": "fisher"}
    found = one.p_values(tests, letters="tukey", mark_tests=True)
    assert any(note.startswith("¹") for note in found.notes)
    assert not any(note.startswith("ᵃ") for note in found.notes)


def test_below_the_rows() -> None:
    text = str(table(place="below"))
    assert text.count("ᵃ") == 2
    assert text.count("ᵇ") == 3


def test_two_tables_share_their_marks() -> None:
    one = ts.summary(DATA, ["age", "sex"], by="arm")
    first = one.p_values({"age": "wilcoxon", "sex": "fisher"}, mark_tests=True)
    second = one.p_values({"age": "t test", "sex": "fisher"}, mark_tests=True)
    notes = ts.combine({"First": first, "Second": second}).notes
    marks = [note[0] for note in notes if note[0] in "ᵃᵇᶜᵈ"]
    assert marks == [*"ᵃᵇᶜ"]


def test_other_words_for_a_test() -> None:
    notes = table().texts({"Fisher exact test": "Exact test of Fisher"}).notes
    assert "ᵇ Exact test of Fisher." in notes


def test_in_a_notebook_and_in_a_report() -> None:
    html = table().gt().as_raw_html()
    assert html.count("gt_footnote_marks") >= 5
    assert "Fisher exact test." in html
    page = tr.Report(table())._repr_html_()
    assert page.count("Fisher exact test.") == 1
    assert page.count("<sup") >= 5


def test_only_true_or_false() -> None:
    with pytest.raises(ts.InputError, match="mark_tests= is True or False"):
        str(ts.summary(DATA, "age", by="arm").p_values(mark_tests="yes"))  # type: ignore[arg-type]
