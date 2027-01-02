"""A figure on a page of tabreport."""

import re
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import tabreport as tr

import tabsummary as ts


def test_a_figure_without_notes_goes_into_a_report(tmp_path: Path) -> None:
    people = pd.DataFrame({"arm": ["A", "A", "B"], "age": [61, 70, 58]})
    figure = ts.plot.ecdf(people, "age", by="arm")
    assert not figure.notes
    tr.Report(figure).title("Age").save(tmp_path / "age.pdf")
    assert (tmp_path / "age.pdf").stat().st_size > 1000


def lanes(many: int, **words: Any) -> Any:
    """A swimmer plot with groups and events. 32 lanes are too many for a wide page."""
    days = range(10, 10 + many)
    people = pd.DataFrame({"id": days, "days": days, "arm": [*"AB"] * (many // 2)})
    return ts.plot.swimmer(
        people, "days", id="id", color="arm", time_unit="days",
        marks={"Late": {"where": {"days": ">20"}}}, **{"per_page": many, **words},
    )  # fmt: skip


def on_paper(figure: Any, folder: Path, **page: Any) -> None:
    report = tr.Report(figure).title("Table 1", "Time on treatment", "All subjects")
    (report.page(**page) if page else report).save(folder / "lanes.pdf")


def test_what_the_error_of_a_full_page_says_helps(tmp_path: Path) -> None:
    with pytest.raises(tr.ReportError) as error:
        on_paper(lanes(32), tmp_path)
    said = str(error.value)
    assert ".layout(" not in said
    assert '.page(orientation="portrait") on the report' in said
    on_paper(lanes(32), tmp_path, orientation="portrait")
    size = float(re.findall(r"\.font\(fontsize=([\d.]+)\)", said)[0])
    on_paper(lanes(32).font(fontsize=size), tmp_path)
    fewer = int(re.findall(r"per_page=(\d+) in swimmer\(\)", said)[0])
    on_paper(lanes(32, per_page=fewer), tmp_path)


def test_the_error_of_a_full_page_names_only_what_fits(tmp_path: Path) -> None:
    with pytest.raises(tr.ReportError) as error:
        on_paper(lanes(40), tmp_path)
    assert ".font(" not in str(error.value)
    assert ".page(" in str(error.value)
    on_paper(lanes(40), tmp_path, orientation="portrait")
    with pytest.raises(tr.ReportError) as error:
        on_paper(lanes(40), tmp_path, orientation="portrait", margins=2)
    assert ".page(" not in str(error.value)


def by_sex() -> Any:
    people = pd.DataFrame(
        {"arm": [*"AB"] * 8, "sex": [*"FFMM"] * 4, "age": range(40, 56)}
    )
    return ts.plot.boxplot(people, "age", by="arm", pages="sex")


def pictures(report: Any, file: Path) -> list[bytes]:
    """The pictures of a Word file, and its text at the end."""
    report.save(file)
    with zipfile.ZipFile(file) as parts:
        names = sorted(n for n in parts.namelist() if "/media/" in n)
        text = re.sub(r"<[^>]+>", "", parts.read("word/document.xml").decode())
        return [*(parts.read(n) for n in names), text.encode()]


def test_the_title_of_a_report_knows_the_value_of_each_page(tmp_path: Path) -> None:
    here = pictures(tr.Report(by_sex()).title("Age, {sex}"), tmp_path / "a.docx")
    there = pictures(tr.Report(by_sex().title("Age, {sex}")), tmp_path / "b.docx")
    assert here == there
    assert b"Age, F" in here[-1] and b"Age, M" in here[-1]


def test_a_value_that_no_title_names_stands_above_the_plot(tmp_path: Path) -> None:
    here = pictures(tr.Report(by_sex()).title("Age"), tmp_path / "a.docx")
    there = pictures(tr.Report(by_sex().title("Age")), tmp_path / "b.docx")
    named = pictures(tr.Report(by_sex()).title("Age, {sex}"), tmp_path / "c.docx")
    assert here == there
    assert here[0] != named[0]


def test_a_report_says_which_names_its_title_can_hold(tmp_path: Path) -> None:
    with pytest.raises(tr.ReportError, match=r"Known are \{sex\}"):
        tr.Report(by_sex()).title("Age, {SEX}").save(tmp_path / "a.pdf")


def test_the_title_of_a_report_replaces_that_of_the_figure(tmp_path: Path) -> None:
    own = by_sex().title("Own, {sex}")
    here = pictures(tr.Report(own).title("Age, {sex}"), tmp_path / "a.docx")
    there = pictures(tr.Report(by_sex()).title("Age, {sex}"), tmp_path / "b.docx")
    assert here == there
    assert b"Own" not in here[-1]


def test_the_title_of_a_part_of_a_page_knows_its_value(tmp_path: Path) -> None:
    people = pd.DataFrame({"arm": [*"AB"] * 8, "sex": "F", "age": range(40, 56)})
    women = ts.plot.boxplot(people, "age", by="arm", pages="sex")
    table = pd.DataFrame({"arm": ["A", "B"], "n": ["8", "8"]})
    page = tr.one_page([tr.Report(women).title("Age, {sex}"), table])
    assert b"Age, F" in pictures(page, tmp_path / "a.docx")[-1]
    with pytest.raises(tr.ReportError, match="part 1 has 2 pages of its own"):
        tr.one_page([tr.Report(by_sex()).title("Age, {sex}"), table])


def test_the_error_says_how_many_plots_fit_on_a_page(tmp_path: Path) -> None:
    people = pd.DataFrame({
        "id": range(240), "value": [i * 7 % 50 for i in range(240)],
        "site": [f"Site {i % 24:02}" for i in range(240)],
    })  # fmt: skip
    words = {"id": "id", "panels": "site"}
    with pytest.raises(tr.ReportError) as error:
        on_paper(ts.plot.boxplot(people, "value", **words), tmp_path)
    fewer = int(re.findall(r"per_page=(\d+) in boxplot\(\)", str(error.value))[0])
    assert 3 < fewer < 24
    on_paper(ts.plot.boxplot(people, "value", per_page=fewer, **words), tmp_path)
