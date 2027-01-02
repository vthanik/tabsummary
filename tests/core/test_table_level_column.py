"""``.level_labels(own_column=True)``: the values in a column beside their variable."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pandas as pd
import pdfplumber
import pytest
from table_data import stops

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5, 6],
        "arm": ["A", "A", "B", "B", "B", "A"],
        "age": [None, 61, 58, 70, 66, 49],
        "sex": ["F", "M", None, None, "F", "F"],
        "site": ["X", "X", "X", "Y", "Y", "Y"],
    }
)


def table(**words: Any) -> Any:
    return ts.table(PEOPLE, id="id", **{"columns": "arm", **words})


def grid(made: Any, folder: Path) -> list[list[str]]:
    """The cells of the Markdown file, which has one line for each row."""
    file = folder / "table.md"
    made.save(file)
    lines = [s for s in file.read_text("utf-8").splitlines() if s.startswith("|")]
    lines = [s.replace("&nbsp;", " ") for s in lines]
    cells = [[c.strip() for c in s.strip("|").split("|")] for s in lines]
    return [row for row in cells[2:] if any(row)]


def test_the_name_stands_on_the_line_of_the_first_value(tmp_path: Path) -> None:
    made = table().add_summary("age", stats="mean").add_count("sex")
    rows = grid(made.level_labels(own_column=True), tmp_path)
    assert rows == [
        ["age, mean", "", "55.0", "64.7"],
        ["sex, n (%)", "F", "2 (66.7)", "1 (33.3)"],
        ["", "M", "1 (33.3)", "0"],
        ["", "Missing", "0", "2 (66.7)"],
    ]


def test_several_statistics_are_values_too(tmp_path: Path) -> None:
    made = table().add_summary("age", stats=["n", "mean"]).level_labels(own_column=True)
    assert [row[:2] for row in grid(made, tmp_path)] == [["age", "n"], ["", "Mean"]]


def test_the_number_of_a_variable_stands_beside_its_first_value(tmp_path: Path) -> None:
    made = table().add_count("sex", "site").add_missing().add_comparison("p-value")
    rows = grid(made.level_labels(own_column=True), tmp_path)
    assert [row[:3] for row in rows] == [
        ["sex", "F", "2"], ["", "M", ""], ["site", "X", "0"], ["", "Y", ""],
    ]  # fmt: skip
    assert [bool(row[-1]) for row in rows] == [True, False, True, False]


def test_both_columns_have_a_heading(tmp_path: Path) -> None:
    made = (
        table()
        .add_count("sex")
        .column_labels(row_labels="Variables")
        .level_labels(own_column=True)
    )
    text = str(made.column_labels({"level": "Level"}))
    assert any(s.split()[:2] == ["Variables", "Level"] for s in text.splitlines())


def test_false_is_the_form_without_the_step() -> None:
    made = table().add_count("sex", "site")
    back = made.level_labels(own_column=True).level_labels(own_column=False)
    assert str(back) == str(made)
    assert str(made.level_labels(own_column=True)) != str(made)


def test_two_variables_of_one_name_stay_two(tmp_path: Path) -> None:
    made = table(labels={"sex": "Code", "site": "Code"}).add_count("sex", "site")
    names = [row[0] for row in grid(made.level_labels(own_column=True), tmp_path)]
    assert names == ["Code", "", "", "Code", ""]


def test_a_section_keeps_its_row(tmp_path: Path) -> None:
    made = table(sections="site").add_count("sex").level_labels(own_column=True)
    text = [s.split()[:2] for s in str(made).splitlines()]
    assert ["X", "(N=2)"] in text
    assert text.count(["sex", "F"]) == 2


def test_the_name_comes_again_on_the_next_page_of_a_pdf(tmp_path: Path) -> None:
    many = pd.DataFrame(
        {"id": range(200), "town": [f"T{i % 90:02}" for i in range(200)]}
    )
    made = ts.table(many, id="id").add_count("town").level_labels(own_column=True)
    made.save(tmp_path / "t.pdf")
    with pdfplumber.open(tmp_path / "t.pdf") as file:
        pages = [page.extract_text() for page in file.pages]
    assert len(pages) > 2
    assert [page.count("town") for page in pages] == [1] * len(pages)


@pytest.mark.parametrize("kind", ["docx", "rtf", "xlsx", "html"])
def test_each_file_has_the_name_once(kind: str, tmp_path: Path) -> None:
    made = table().add_count("sex", "site").level_labels(own_column=True)
    file = tmp_path / f"t.{kind}"
    made.save(file)
    if kind in ("docx", "xlsx"):
        with ZipFile(file) as parts:
            said = "".join(
                parts.read(n).decode("utf-8", "ignore") for n in parts.namelist()
            )
    else:
        said = file.read_text("utf-8")
    assert len(re.findall(r"\bsite\b", said)) == 1


def test_a_look_for_a_variable_reaches_all_its_rows() -> None:
    made = table().add_count("sex").add_summary("age", stats="mean")
    made = made.level_labels(own_column=True).cells(rows="sex", color="#123456")
    lines = re.findall(r"<tr.*?</tr>", made._repr_html_(), re.S)
    found = [re.sub("<.*?>", " ", s).split()[:3] for s in lines if "#123456" in s]
    assert [words[0] for words in found] == ["sex,", "M", "Missing"]


def test_a_variable_without_a_name_keeps_its_rows_apart(tmp_path: Path) -> None:
    made = table(labels={"age": ""}).add_count("sex").add_summary("age")
    rows = grid(made.level_labels(own_column=True), tmp_path)
    assert [row[1] for row in rows[3:]] == ["n", "Mean (SD)", "Median", "Min, Max"]
    assert all(row[0] == "" for row in rows[1:])
    made = table().add_summary("age", stats="mean").add_count("site", label=False)
    rows = grid(made.level_labels(own_column=True), tmp_path)
    assert [row[:2] for row in rows] == [["age, mean", ""], ["n (%)", "X"], ["", "Y"]]


@pytest.mark.parametrize(("old", "new"), [("column", True), ("row", False)])
def test_the_old_form_names_the_new_one(old: str, new: bool) -> None:
    made = table().add_count("sex")
    step = rf"\.level_labels\(own_column={new}\)"
    stops(lambda: made.row_labels(levels=old), "has no levels=", step)


def test_errors() -> None:
    made = table().add_count("sex")
    stops(lambda: made.level_labels(), "own_column=True", '{"level": "Level"}')
    stops(lambda: made.level_labels(own_column="level"), "own_column=True", "'level'")
    stops(lambda: made.column_labels(row_labels=["a", "b"]), "row_labels= takes text")
    made = table(subgroups="site").add_count("sex")
    stops(lambda: made.level_labels(own_column=True), "subgroups=", "sections='site'")
    made = table().add_summary("age", stats="mean").level_labels(own_column=True)
    with pytest.raises(ts.InputError, match="no variable has several rows"):
        str(made)


def test_the_label_of_a_step_without_sections_is_a_section_label() -> None:
    """It stands beside the visits: bold as they are, and in their column."""
    visits = pd.DataFrame({"id": [1, 3] * 2, "visit": [1, 1, 2, 2], "k": range(4)})
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    made = study.table(visits, sections="visit").add_count(rows="Came")
    made = made.add_count(rows={"All": {}}, label="Ever", sections=[])
    made = made.add_count(rows={"All": {}}, label="Each one", id="k", sections=[])
    bold = re.findall(r"font-weight:bold[^>]*>([^<]+)", made._repr_html_())
    assert {"1", "2", "Ever", "Each one"} <= set(bold)
    lines = str(made.section_labels(own_column=True)).splitlines()
    assert any(line.startswith("visit ") for line in lines)
    assert any(re.match(r"Ever +All ", line) for line in lines)
    assert any(re.match(r"Each one \(N=2\) +All ", line) for line in lines)
