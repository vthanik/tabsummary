"""Messages that name the word which the user wrote, and show a call that runs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from table_data import EVENTS, only_page, row, safety, stops

import tabsummary as ts

DAYS: dict[str, Any] = {"count": "events", "time": "age", "time_unit": "days"}


def sexes(**words: Any) -> Any:
    return safety().table(**words).add_count(rows="Everybody")


# ---- a curly bracket written twice


@pytest.mark.parametrize(
    "text, printed",
    [
        ("100 {{x}}", "100 {x}"),
        ("Set {{a, b}}", "Set {a, b}"),
        ("{{{{x}}}}", "{{x}}"),
        ("{{page}}", "{page}"),
    ],
)
def test_a_bracket_written_twice_prints_once_in_a_title(
    text: str, printed: str
) -> None:
    title = str(sexes().title(text)).split("\n")[0]
    assert title.strip() == printed
    assert printed in str(sexes().add_footnote(text))


def test_a_name_in_two_brackets_is_no_value_of_the_page() -> None:
    table = sexes(pages="sex").title("{{sex}}")
    assert [page.label for page in table.pages] == ["sex: F", "sex: M"]
    filled = sexes(pages="sex").title("{{{sex}}}")
    assert [line.strip() for line in str(filled).split("\n") if "{" in line] == [
        "{F}", "{M}"
    ]  # fmt: skip


# ---- rows= and where=


def test_a_condition_of_a_row_is_called_rows() -> None:
    table = safety().table(EVENTS)
    for wrong, said in (
        ({"NOPE": "Y"}, "^rows=: there is no variable 'NOPE'"),
        ({"sev": "Z"}, "^rows=: sev never holds 'Z'"),
    ):
        one: Any = {"rows": {"x": wrong}}
        stops(lambda one=one: table.add_count(**one), said)
        stops(lambda one=one: table.add_count(**one, where={"serious": "Y"}), said)
        stops(lambda one=one: table.add_rate(**one, **DAYS), said)
    stops(lambda: table.add_count(rows={"x": {}}, where={"NOPE": "Y"}), "^where=:")
    stops(lambda: table.add_count("sev", where={"NOPE": "Y"}), "^where=:")


# ---- ts.concat() inside ts.concat()


def test_two_concat_inside_each_other_say_so() -> None:
    table = safety().table()
    inside = ts.concat({"A": table.add_count("sex"), "B": table.add_count("race")})
    other = table.add_summary("age")
    stops(
        lambda: ts.concat({"X": inside, "Y": other}),
        r"the block 'X' is made by ts\.concat\(\) already",
        r'ts\.concat\(\{"A": \.\.\., "B": \.\.\.\}\)',
    )
    blocks = {"A": table.add_count("sex"), "B": table.add_count("race"), "Y": other}
    assert "Y" in str(ts.concat(blocks))
    assert "Y" not in str(ts.concat([inside, other]))  # a list needs no second line


# ---- a shift table whose data are all subject data


def test_a_shift_table_of_the_subject_data_shows_the_right_word() -> None:
    """With ``"row_total"`` each row has its own 100 % in each arm. Counted with pandas.
    """
    people = pd.DataFrame({
        "id": range(9), "arm": [*"AABBABABA"], "base": [*"LLHHLHHLH"],
        "post": [*"LHHLHHL", None, None],
    })  # fmt: skip
    study = ts.subject_data(people, id="id", by="arm")
    shift = study.table(columns=["arm", "post"])
    stops(
        lambda: shift.add_count("base", denominator_by="base"),
        "base and the variables arm and post all come from the subject data",
        "its own 100 %", 'denominator="row_total"',
    )  # fmt: skip
    stops(
        lambda: study.table().add_count("base", denominator_by="base"),
        "base is the row itself, so each cell would be 100 %",
    )
    by_page = study.table(columns="post", pages="arm")
    stops(
        lambda: by_page.add_count("base", denominator_by="base"),
        "base and the variable post all come from the subject data",
    )
    pages = by_page.add_count("base", denominator="row_total").add_denominator().pages
    assert [row(page, "L")[0] for page in pages] == ["3", "1"]
    table = shift.add_count("base", denominator="row_total", stats="n/N (%)")
    counts = pd.crosstab([people["arm"], people["base"]], people["post"].fillna("-"))
    for base in "HL":
        want = []
        for arm in "AB":
            own = counts.loc[(arm, base)]
            for post in "HL-":
                n, whole = int(own[post]), int(own.sum())
                want.append(f"{n}/{whole}" + f" ({100 * n / whole:.1f})" * (n > 0))
        found = [cell.replace("( ", "(") for cell in row(only_page(table), base)]
        assert [cell.replace("(100)", "(100.0)") for cell in found] == want


# ---- .explain() of two rows with the same text


def test_two_rows_with_the_same_text_need_another_label() -> None:
    table = safety().table()
    old = {"where": {"age": ">=70"}}
    both = table.add_count("sex").add_count("sex", **old)
    stops(
        lambda: both.explain("sex > F", "Drug"),
        "2 rows 'sex > F' with the same text", 'label="',
    )
    named = table.add_count("sex").add_count("sex", label="From 70 years", **old)
    assert "Counts 1 subject" in named.explain("From 70 years > F", "Drug").text
    stops(lambda: named.explain("F", "Drug"), "Say which one", "From 70 years > F")


# ---- n beside the rate of all events


def test_n_beside_the_rate_of_all_events_is_explained() -> None:
    """A reader of "4 (21.2)" would take the 4 for the events of the rate."""
    said = "n = subjects with the event."
    table = safety().table(EVENTS)

    def notes(stats: Any, count: str = "events") -> list[str]:
        words = {**DAYS, "count": count, "stats": stats}
        return only_page(table.add_rate(rows="Any", **words)).notes

    assert said in notes("{n} ({rate:.1f})")
    assert said in notes(["n (%)", "rate"])
    assert said not in notes("{events} ({rate:.1f})")
    assert said not in notes("{n}, {events} ({rate:.1f})")
    assert said not in notes("{n} ({rate:.1f})", "subjects")
    assert said not in notes("rate")


# ---- the name of a file


def test_a_file_name_without_pages_shows_the_word_of_a_table(tmp_path: Path) -> None:
    stops(lambda: sexes().save(tmp_path / "a_{sex}.rtf"), r"Write pages='sex' in table")
    sexes(pages="sex").save(tmp_path / "a_{sex}.rtf")
    assert {one.name for one in tmp_path.iterdir()} == {"a_F.rtf", "a_M.rtf"}
