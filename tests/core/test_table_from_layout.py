"""The same cells on the page, in a file and in great_tables, and whole blocks."""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path
from typing import Any

import pandas as pd
import pdfplumber
import pytest
from make import EVENTS, PEOPLE
from table_data import full_rows, only_page, row, stops

import tabsummary as ts

STUDY = ts.subject_data(PEOPLE, id="id", by="arm")
SPACES = re.compile(r"[\s\u00a0\u2007\u2008\u2002-\u200a]+")


def plain(text: str) -> str:
    return SPACES.sub(" ", unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def tables() -> dict[str, Any]:
    return {
        "summary": STUDY.table(total=True).add_summary("age").add_count("sex", "grade"),
        "tests": STUDY.table().add_count("sex").add_comparison("p-value"),
        "events": STUDY.table(EVENTS).add_count(label="Any").add_count(
            "term", inside="group"
        ),
        "two headings": STUDY.table(columns=["arm", "smoker"]).add_count("sex"),
    }  # fmt: skip


@pytest.mark.parametrize("name", tables())
def test_great_tables_has_the_same_cells_in_the_same_order(name: str) -> None:
    table = tables()[name]
    html = table.to_great_tables().as_raw_html()
    body = re.search(r"<tbody.*?</tbody>", html, re.S)
    assert body
    found = [
        [plain(c) for c in re.findall(r"<t[hd][ >].*?</t[hd]>", line, re.S)][1:]
        for line in re.findall(r"<tr.*?</tr>", body[0], re.S)
    ]
    found = [cells for cells in found if any(cells)]
    page = only_page(table)
    assert found == [[plain(c) for c in cells] for cells in full_rows(page)]
    assert all(plain(note) in plain(html) for note in page.notes)


def texts(table: Any, path: Path) -> list[str]:
    table.save(path)
    with pdfplumber.open(path) as file:
        return [page.extract_text() for page in file.pages]


def test_the_statistics_of_a_visit_are_never_on_two_pages(tmp_path: Path) -> None:
    visits = pd.DataFrame(
        [(i, f"Week {w}", w + i) for w in range(1, 30) for i in range(4)],
        columns=["id", "week", "x"],
    )
    table = ts.table(visits, id="id", sections="week").add_summary("x")
    pages = texts(table, tmp_path / "t.pdf")
    assert len(pages) > 2
    for text in pages:
        assert text.count("Week ") == text.count("Min, Max") == text.count("Median")


def test_a_page_never_ends_on_the_heading_of_a_class(tmp_path: Path) -> None:
    events = pd.DataFrame(
        {"id": range(60), "kind": ["First"] * 40 + ["Second"] * 20,
         "term": [f"Term {i:02}" for i in range(60)]}
    )  # fmt: skip
    table = ts.table(events, id="id").add_count("term", inside="kind")
    pages = texts(table, tmp_path / "t.pdf")
    assert len(pages) > 1
    for text in pages:
        last = [line for line in text.splitlines() if line.strip()][-1]
        assert not last.startswith(("First", "Second"))


# ---- a subject with two doses, one in each period

DOSES = pd.DataFrame(
    {
        "id": [1, 2, 3, 1, 2, 3],
        "sex": ["F", "M", "M", "F", "M", "M"],
        "period": ["P1"] * 3 + ["P2"] * 3,
        "dose": ["50", "100", "50", "100", "50", "100"],
        "x": [1, 200, 3, 100, 2, 300],
    }
)


@pytest.mark.parametrize(
    ("columns", "more", "want"),
    [
        (["period", "dose"], {}, [["2", "1", "1", "2"],
                                  ["2.0", "200.0", "2.0", "200.0"]]),
        (["sex", "period"], {"total": True},
         [["1", "1", "2", "2", "3", "3"],
          ["1.0", "100.0", "101.5", "151.0", "68.0", "134.0"]]),
        (["dose", "period"], {"levels": {"dose": {"Any": ["50", "100"]}}},
         [["3", "3"], ["68.0", "134.0"]]),
    ],
)  # fmt: skip
def test_a_value_counts_only_in_its_own_column(
    columns: list[str], more: dict[str, Any], want: list[list[str]]
) -> None:
    """Means by hand: 1, 200 and 3 in the first period, 100, 2 and 300 in the other."""
    if "dose" in columns:
        levels = {"dose": ["50", "100"]} | more.get("levels", {})
        more = more | {"levels": levels}
    table = ts.table(DOSES, id="id", columns=columns, **more)
    assert full_rows(only_page(table.add_summary("x", stats=["n", "mean"]))) == want


def test_a_record_must_say_which_dose_it_belongs_to() -> None:
    study = ts.subject_data(DOSES, id="id", by="dose", crossover=True)
    events = pd.DataFrame({"id": [1, 2], "term": ["Rash", "Rash"]})
    stops(lambda: study.table(events).add_count("term"), "more than one dose", "Add")
    page = only_page(study.table(events.assign(dose="50")).add_count("term"))
    assert sorted(row(page, "Rash")) == ["0", "2 (66.7)"]
