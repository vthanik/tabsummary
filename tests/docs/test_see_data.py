"""The data of an example, before and after its data steps, as its page shows them.

The numbers of the rows were found with ``grep -n`` in ``adlb.csv``: the line of a row,
less one for the line with the names.
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

ROOT = Path(__file__).parents[2]
EXAMPLES = ROOT / "docs/examples"
POLARS = sorted(path.stem for path in (EXAMPLES / "polars").glob("*.py"))
START = """
import pandas as pd
import tabsummary as ts
people = pd.read_csv("data/people.csv")
"""
PEOPLE = """ID,ARM,AGE,SEX,NOTE
1,A,41,F,x
2,B,35,M,
3,A,,F,x
4,B,62,M,x
5,A,58,M,x
6,B,44,F,x
7,A,39,F,x
8,B,70,F,x
"""


@pytest.fixture
def see(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(ROOT / "tools")
    return importlib.import_module("see_data")


@pytest.fixture
def files(see: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    """What a small program does with ``people.csv``."""
    (tmp_path / "data").mkdir()
    (tmp_path / "data/people.csv").write_text(PEOPLE, "utf-8")
    monkeypatch.chdir(tmp_path)

    def run(code: str) -> Any:
        with see.watch("small.py") as seen:
            exec(compile(START + code, "small.py", "exec"), {})
        return see.files(seen, START + code)

    return run


TABLE = (
    'ts.table(people, columns="ARM", one_row_per_subject=True)'
    '.add_count("SEX").add_summary("AGE")\n'
)


def of_the_page(see: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    import tabreport as tr

    monkeypatch.chdir(EXAMPLES)
    monkeypatch.setattr(tr.Report, "save", lambda self, *_, **__: self)
    code = Path("lab-change-range.py").read_text("utf-8")
    with see.watch("example.py") as seen:
        exec(compile(code, "example.py", "exec"), {})
    return see.files(seen, code)


def test_the_example_shows_each_value_of_its_new_variable(
    see: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    adsl, adlb = of_the_page(see, monkeypatch)
    assert (adsl.name, adsl.data.shape, adsl.changes) == ("adsl.csv", (254, 23), [])
    assert (adlb.name, adlb.data.shape) == ("adlb.csv", (3502, 12))
    assert adsl.columns == ["USUBJID", "TRT01A", "TRT01AN", "SAFFL"]
    assert adlb.columns == [
        "USUBJID", "PARAMCD", "PARAM", "AVISIT", "AVISITN", "BNRIND", "ANRIND"
    ]  # fmt: skip
    assert "CHANGE" not in adlb.data
    [change] = adlb.changes
    assert (change.name, change.new, change.other) == ("adlb", ["CHANGE"], [])
    assert adlb.rows == change.rows == [1, 2, 3, 36, 274, 453]
    after = see.after([adsl, adlb])
    cells = re.findall(r'<td class="new">(.*?)</td>', after)
    assert cells == ["SAME", "SAME", "SAME", "LOW", "HIGH", "<i>missing</i>"]
    assert "CHANGE <b>new</b>" in after
    assert "You see rows that show what changes.</p>" in after
    assert "3,502 rows, 12 variables" in see.before([adsl, adlb])


def test_a_program_without_data_steps_has_no_changes(see: Any, files: Any) -> None:
    [people] = files(TABLE)
    assert people.changes == []
    assert people.rows == [1, 2, 3, 4, 5, 6]
    assert people.columns == ["ARM", "AGE", "SEX"]
    assert see.after([people]) == ""


def test_rows_that_the_program_leaves_out_are_counted(see: Any, files: Any) -> None:
    [people] = files('people = people[people["AGE"] > 40]\n' + TABLE)
    [change] = people.changes
    assert (len(people.data), len(change.data)) == (8, 5)
    assert change.rows == [1, 4, 5, 6, 8]
    # The data show a row that goes, too.
    assert people.rows == [1, 2, 4, 5, 6, 8]
    assert "You see 6 rows that show what changes, and" in see.before([people])
    assert "<p><code>people</code>: 5 of 8 rows stay.</p>" in see.after([people])


def test_rows_in_another_order_are_no_change_of_a_variable(
    see: Any, files: Any
) -> None:
    [people] = files('people = people[1:].sort_values("AGE")\n' + TABLE)
    assert people.changes[0].rows == [2, 4, 5, 6, 7, 8]
    assert "<p><code>people</code>: 7 of 8 rows stay.</p>" in see.after([people])


def test_a_value_that_changes_shows_what_it_was(see: Any, files: Any) -> None:
    [people] = files('people.loc[people["ID"] == 7, "SEX"] = "M"\n' + TABLE)
    [change] = people.changes
    assert (change.new, change.other) == ([], ["SEX"])
    assert change.rows == [1, 2, 3, 4, 5, 7]
    after = see.after([people])
    assert "SEX <b>changed</b>" in after
    assert re.findall(r'<td class="new">(.*?)</td>', after) == [
        "M <small>was F</small>"
    ]


def test_missing_stays_missing_and_is_no_change(files: Any) -> None:
    [people] = files('people["AGE"] = people["AGE"] * 1\n' + TABLE)
    assert people.changes == []


def test_a_merge_that_keeps_the_rows_is_followed(files: Any) -> None:
    [people] = files(
        'size = pd.DataFrame({"ARM": ["A", "B"], "DOSE": [5, 10]})\n'
        'people = people.merge(size, how="left")\n' + TABLE
    )
    [change] = people.changes
    assert (change.new, change.rows) == (["DOSE"], [1, 2, 3, 4, 5, 6])


def test_what_changes_after_the_table_does_not_count(files: Any) -> None:
    [people] = files(TABLE + 'people["LATE"] = 1\n')
    assert people.changes == []


def test_the_data_of_one_step_are_seen(files: Any) -> None:
    """Every word of a step counts, also if it takes them all in one dictionary."""
    [people] = files(
        'men = people[people["SEX"] == "M"]\n'
        'ts.table(people, columns="ARM", id="ID").add_count(rows="Men", data=men)\n'
    )
    assert [(c.name, c.rows) for c in people.changes] == [("men", [2, 4, 5])]


def test_data_without_a_name_and_in_a_function_are_seen(see: Any, files: Any) -> None:
    [people] = files(
        'ts.table(people.assign(B=1), columns="ARM", one_row_per_subject=True)'
        '.add_count("SEX")\n'
    )
    [change] = people.changes
    assert (change.name, change.new) == ("", ["B"])
    assert "<p>The data: 8 rows, as in <code>people.csv</code>." in see.after([people])
    [people] = files(
        "def one(sex):\n"
        '    some = people[people["SEX"] == sex]\n'
        '    return ts.table(some, columns="ARM", one_row_per_subject=True)'
        '.add_count("SEX")\n'
        'one("F"), one("M")\n'
    )
    assert [(c.name, len(c.data)) for c in people.changes] == [("some", 5)]


def test_the_preview_reads_like_a_table(see: Any, files: Any) -> None:
    [people] = files('people["SEX"] = "<" + people["SEX"]\n' + TABLE)
    html = see.before([people])
    assert '<th scope="col" class="num">AGE</th>' in html
    assert '<td class="num">41</td>' in html  # not 41.0
    assert '<td class="num"><i>missing</i></td>' in html
    assert "&lt;F" in see.after([people])
    assert html.count('<th scope="row">') == 6
    box = re.findall(r'<div class="seen" (.*?)>', html)
    assert box == ['role="region" tabindex="0" aria-label="Rows of people.csv"']


@pytest.fixture
def build(see: Any) -> Any:
    pytest.importorskip("pypdfium2")
    return importlib.import_module("build_site")


def test_the_page_opens_with_the_table(
    see: Any, build: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = of_the_page(see, monkeypatch)
    made = build.Made()
    text = build._seen("lab-change-range", files, "TABLE", "Table", made)
    assert re.findall(r'^===(\+?) "(.*)"$', text, re.M) == [
        ("", "The data"), ("", "After the changes"), ("+", "Table")
    ]  # fmt: skip
    text = build._seen("x", files[:1], "FIGURE", "Figure", made)  # Nothing changes.
    assert re.findall(r'^===\+? "(.*)"$', text, re.M) == ["The data", "Figure"]


def test_the_link_python_looks_at_the_tabs_of_the_program_only() -> None:
    """The tabs of the data stand in a box, so they are no children of the page."""
    style = (ROOT / "docs/style.css").read_text("utf-8")
    links = re.findall(r"\.md-typeset:has\((.*?tabbed-set)", style)
    assert links and set(links) == {"> .tabbed-set"}


def run(path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """What the reports of an example look like, without files."""
    import tabreport as tr

    made: list[str] = []

    def keep(self: tr.Report, *_: str, **__: Any) -> tr.Report:
        made.append(str(self._repr_html_()))
        return self

    monkeypatch.setattr(tr.Report, "save", keep)
    monkeypatch.chdir(EXAMPLES)
    exec(compile(path.read_text("utf-8"), str(path), "exec"), {})
    return made


def test_an_example_in_polars_has_tabs_unless_the_list_names_it(build: Any) -> None:
    assert set(build.NO_TABS) < set(POLARS)
    assert build.has_tabs("lab-change-range")
    assert not build.has_tabs("demographics")  # the same program in Polars
    assert not build.has_tabs(build.NO_TABS[0])


@pytest.mark.parametrize("name", POLARS)
def test_a_page_shows_each_variable_that_its_program_needs(
    see: Any, build: Any, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """Without the others the program makes the same result."""
    path = EXAMPLES / f"{name}.py"
    with see.watch(str(path)) as seen:
        result = run(path, monkeypatch)
    assert run(path, monkeypatch) == result, "the labels of the rows change nothing"
    code = path.read_text("utf-8").split('"""', 2)[2]  # As the build does it.
    if name in build.NO_TABS:
        with pytest.raises(ValueError, match="put together"):
            see.files(seen, code)
        return
    files = see.files(seen, code)
    shown, read = {file.name: file.columns for file in files}, pd.read_csv

    def some(file: str, **words: Any) -> pd.DataFrame:
        frame = read(file, **words)
        return frame[[c for c in frame if c in shown[Path(file).name]]]

    monkeypatch.setattr(pd, "read_csv", some)
    assert run(path, monkeypatch) == result


def test_a_text_that_says_missing_is_not_a_missing_value(see: Any, files: Any) -> None:
    [people] = files(
        'people["NOTE"] = people["NOTE"].replace("x", "missing").fillna("Missing")\n'
        'people.loc[people["ID"] == 1, "NOTE"] = None\n'
        'people["AGE"] = people["AGE"].fillna(0)\n'
        + TABLE
    )  # fmt: skip
    after = see.after([people])
    assert re.findall(r'<td class="(?:num )?new">(.*?)</td>', after) == [
        "<i>missing</i> <small>was x</small>",
        '"Missing" <small>was missing</small>',
        "0 <small>was missing</small>",
        *['"missing" <small>was x</small>'] * 4,
    ]


def test_a_value_of_the_file_is_not_rounded(see: Any, files: Any) -> None:
    people = files('people["THIRD"] = people["AGE"] / 3\n' + TABLE)[0]
    people.data.loc[0, "AGE"] = 10.666667
    people.data.loc[1, "AGE"] = 12345678.0
    html = see.before([people])
    assert ">10.666667<" in html and ">12345678<" in html
    assert ">13.6666667<" in see.after([people])
    [people] = files('people["BIG"] = people["ID"] + 12345678.0\n' + TABLE)
    assert ">12345679<" in see.after([people])


def test_a_day_has_no_time(see: Any, files: Any) -> None:
    [people] = files(
        'days = pd.to_timedelta(people["ID"], "D")\n'
        'people["DAY"] = pd.Timestamp("2024-03-01") + days\n'
        'people["HOUR"] = people["DAY"] + pd.to_timedelta(people["ID"] - 1, "h")\n'
        + TABLE
    )
    after = see.after([people])
    assert ">2024-03-02<" in after and ">2024-03-02 00:00:00<" in after
    assert ">2024-03-03 00:00:00<" not in after


def test_a_text_that_pandas_reads_as_missing_is_named(see: Any, files: Any) -> None:
    text = PEOPLE.replace("1,A,41,F,x", "1,A,41,F,None").replace("M,x", "NA,x", 1)
    Path("data/people.csv").write_text(text, "utf-8")
    [people] = files(TABLE.replace('"SEX"', '"SEX", "NOTE"'))
    html = see.before([people])
    assert "pandas reads the text <code>None</code> in <code>NOTE</code> as" in html
    assert "pandas reads the text <code>NA</code> in <code>SEX</code> as" in html
    assert "pandas" not in see.before(files(TABLE.replace('"SEX"', '"ARM"')))


def test_the_variable_that_sorts_another_is_shown(see: Any, files: Any) -> None:
    """The package reads ``TRT01AN`` by itself. A list for the order needs no number."""
    Path("data/people.csv").write_text(
        re.sub("([AB]),", r"\1,\1,", PEOPLE.replace("ARM,", "ARM,ARMN,"))
        .replace("A,A", "A,2")
        .replace("B,B", "B,1"),
        "utf-8",
    )  # fmt: skip
    [people] = files(TABLE)
    assert people.columns == ["ARM", "ARMN", "AGE", "SEX"]
    assert "<code>ARMN</code> sorts <code>ARM</code>." in see.before([people])
    levels = TABLE.replace("one_row", 'levels={"ARM": ["B", "A"]}, one_row')
    assert levels != TABLE
    [people] = files(levels)
    assert people.columns == ["ARM", "AGE", "SEX"]


def test_what_a_merge_brings_is_shown_if_the_program_uses_it(
    see: Any, files: Any
) -> None:
    Path("data/more.csv").write_text(
        "ID,SEX,DOSE,SITE\n" + "".join(f"{i},F,{i * 5},S{i}\n" for i in range(1, 7)),
        "utf-8",
    )
    people, more = files(
        'more = pd.read_csv("data/more.csv")\n'
        'all_ = people[["ID", "ARM", "AGE"]].merge(more, on="ID", how="left")\n'
        'ts.table(all_, columns="ARM", one_row_per_subject=True)'
        '.add_summary("DOSE", "AGE")\n'
    )
    [change] = people.changes
    assert (more.changes, change.new, change.other) == ([], ["DOSE"], [])
    after = see.after([people, more])
    assert "New variable: <code>DOSE</code>. You see" not in after
    assert "SITE" not in after and "SEX" not in after
    assert "1 more new variable came too, and the program does not use it." in after


def test_a_new_order_of_the_rows_does_not_hide_their_file(files: Any) -> None:
    """Rows 5 to 8 are now called 0 to 3, and are still rows 5 to 8."""
    [people] = files(
        'some = people[people["ID"] > 4].reset_index(drop=True)\n'
        'ts.table(some, one_row_per_subject=True).add_summary("AGE")\n'
    )
    [change] = people.changes
    assert (change.rows, [*change.data["ID"]]) == ([5, 6, 7, 8], [5, 6, 7, 8])


def test_a_merge_after_a_filter_keeps_the_numbers_of_the_rows(
    see: Any, files: Any
) -> None:
    [people] = files(
        'dose = pd.DataFrame({"ARM": ["B"], "DOSE": [10]})\n'
        'some = people[people["AGE"] > 40].merge(dose)\n'
        'ts.table(some, one_row_per_subject=True).add_summary("DOSE")\n'
    )
    [change] = people.changes
    assert (change.made, change.new, change.rows) == (None, ["DOSE"], [4, 6, 8])
    assert "<code>some</code>: 3 of 8 rows stay." in see.after([people])


# ---- rows that are new ------------------------------------------------------

HIGHEST = (
    'later = people[people["VISIT"] > 1]\n'
    'top = later.groupby(["ID", "TEST"], as_index=False)["VALUE"].max()\n'
    'every = ts.subject_data(pd.read_csv("data/every.csv"), id="ID")\n'
    'every.table(top).add_summary("VALUE", where={"TEST": "ALT"})\n'
)


def visits(subjects: int, each: int) -> None:
    lines = [
        f"{one},{test},{visit},{one * 10 + visit}"
        for one in range(1, subjects + 1)
        for test in ("ALT", "AST")
        for visit in range(1, each + 1)
    ]
    Path("data/people.csv").write_text(
        "\n".join(["ID,TEST,VISIT,VALUE", *lines]) + "\n", "utf-8"
    )
    every = "".join(f"{one},{one + 50}\n" for one in range(1, subjects + 1))
    Path("data/every.csv").write_text("ID,AGE\n" + every, "utf-8")


def steps(code: str) -> str:
    """A program that makes ``top`` with these steps."""
    first, _, rest = HIGHEST.partition("top = ")
    return first + code + "\n" + rest.partition("\n")[2]


def numbers(change: Any) -> list[list[int]]:
    """The rows of the file for each new row on the page."""
    return [[row for _, row in change.made[place - 1]] for place in change.rows]


def test_new_rows_name_the_rows_that_they_come_from(see: Any, files: Any) -> None:
    visits(subjects=5, each=3)
    people, _ = files(HIGHEST)
    top = people.changes[-1]
    assert (top.name, top.key) == ("top", ["ID", "TEST"])
    assert numbers(top) == [[2, 3], [5, 6]]
    assert people.rows == [*range(1, 7)]  # all rows of one subject
    after = see.after([people])
    assert "10 new rows, one for each <code>ID</code> and <code>TEST</code>." in after
    assert '<th scope="col">From rows</th>' in after
    assert '<th scope="row">2, 3</th><td class="num">1</td><td>ALT</td>' in after
    assert '<td class="num new">13</td>' in after
    assert "VALUE <b>new</b>" in after and "TEST <b>" not in after
    assert "You see all rows of one subject, and only" in see.before([people])
    assert "You see the rows of the same subject." in after


@pytest.mark.parametrize(
    "code",
    [
        'top = later.groupby(["ID", "TEST"]).VALUE.max().rename("VALUE").reset_index()',
        'top = later.groupby(["ID", "TEST"]).agg(VALUE=("VALUE", "max")).reset_index()',
        'top = later.pivot_table("VALUE", ["ID", "TEST"], aggfunc="max").reset_index()',
        'people.groupby(["ID", "TEST"])["VALUE"].min()\n'  # Another group is no doubt.
        'top = later.groupby(["ID", "TEST"], as_index=False)["VALUE"].max()',
    ],
)
def test_each_way_to_group_is_followed(files: Any, code: str) -> None:
    visits(subjects=5, each=3)
    people, _ = files(steps(code))
    top = people.changes[-1]
    assert (numbers(top), top.key) == ([[2, 3], [5, 6]], ["ID", "TEST"])


def test_a_variable_of_the_program_is_new_also_if_it_makes_the_groups(
    files: Any,
) -> None:
    visits(subjects=5, each=3)
    [people] = files(
        'people["ODD"] = people["ID"] % 2\n'
        'top = people.groupby(["TEST", "ODD"], as_index=False)["VALUE"].max()\n'
        'ts.table(top, one_row_per_subject=True).add_summary("VALUE")\n'
    )
    top = people.changes[-1]
    assert (top.key, top.new) == (["TEST", "ODD"], ["ODD", "VALUE"])


def test_a_subject_without_new_rows_is_not_on_the_page(files: Any) -> None:
    visits(subjects=3, each=2)
    lines = Path("data/people.csv").read_text("utf-8").splitlines()
    lines = [one for one in lines if not re.match("2,...,2", one)]
    Path("data/people.csv").write_text("\n".join(lines) + "\n", "utf-8")
    assert files(HIGHEST)[0].rows == [1, 2, 3, 4, 7, 8, 9, 10]


def test_a_function_of_the_program_is_not_one_of_pandas(files: Any) -> None:
    code = "def merge(data):\n    return data.assign(B=1)\npeople = merge(people)\n"
    [people] = files(code + TABLE)
    assert people.changes[0].new == ["B"]


def test_a_group_of_groups_names_the_rows_of_the_file(files: Any) -> None:
    visits(subjects=5, each=3)
    people, _ = files(
        steps(
            'top = later.groupby(["ID", "TEST"], as_index=False)["VALUE"].max()\n'
            'top = top.groupby("ID", as_index=False)["VALUE"].mean().assign(TEST="ALT")'
        )
    )
    assert numbers(people.changes[-1]) == [[2, 3, 5, 6]]


def test_one_row_can_become_several(see: Any, files: Any) -> None:
    visits(subjects=5, each=2)
    people, _ = files(
        steps(
            'both = [later.assign(WHEN="any"), later.assign(WHEN="week 2", VISIT=9)]\n'
            "top = pd.concat(both)"
        )
        + 'every.table(top).add_count("WHEN")\nlater["VISIT"]\n'
    )
    top = next(one for one in people.changes if one.name == "top")
    assert numbers(top)[:2] == [[2], [4]] and top.key == []
    assert (top.new, top.other) == (["WHEN"], ["VISIT"])
    after = see.after([people])
    assert "20 new rows. You see" in after
    assert '<td class="num new">9 <small>was 2</small></td>' in after


def test_melt_makes_several_rows_out_of_one(files: Any) -> None:
    visits(subjects=5, each=1)
    people, _ = files(
        'long = people.melt(["ID", "TEST"], ["VISIT", "VALUE"], "WHAT", "HOW")\n'
        'every = ts.subject_data(pd.read_csv("data/every.csv"), id="ID")\n'
        'every.table(long).add_summary("HOW")\n'
    )
    [long] = people.changes
    for [(_, row)], what, how in zip(
        long.made, long.data["WHAT"], long.data["HOW"], strict=True
    ):
        assert people.data[what][row - 1] == how
    assert long.new == ["WHAT", "HOW"]


def test_a_merge_names_the_rows_of_both_files(see: Any, files: Any) -> None:
    visits(subjects=3, each=1)
    out = files(
        'every = pd.read_csv("data/every.csv")\n'
        'all_ = every.merge(people[people["ID"] != 2], on="ID", how="left")\n'
        'ts.subject_data(every, id="ID").table(all_).add_summary("VALUE", "AGE")\n'
    )
    after = see.after(out)
    first = re.findall(r'<th scope="row">(.*?)</th>', after)
    # Subject 2 has no row in people.csv.
    assert first == [
        "every 1, people 1", "every 1, people 2",
        "every 2",
        "every 3, people 5", "every 3, people 6",
    ]  # fmt: skip
    assert "<code>every.csv</code> and <code>people.csv</code> a new row" in after
    assert "Nothing changes" not in after


def test_a_merge_of_all_rows_of_both_files_is_followed(see: Any, files: Any) -> None:
    visits(subjects=3, each=1)
    out = files(
        'every = pd.read_csv("data/every.csv")[:2]\n'
        'all_ = every.merge(people[people["ID"] != 1], on="ID", how="outer")\n'
        'ts.table(all_, one_row_per_subject=True).add_summary("VALUE", "AGE")\n'
    )
    after = see.after(out)
    assert "<code>all_</code>: 5 new rows. You see" in after
    assert '<th scope="row">every 2, people 3</th>' in after
    assert '<th scope="row">people 5</th>' in after


def test_a_row_with_a_number_of_its_group_names_all_rows(files: Any) -> None:
    visits(subjects=5, each=2)
    people, _ = files(
        'high = people.groupby("ID", as_index=False)["VALUE"].max()\n'
        'high = high.rename(columns={"VALUE": "HIGH"})\n'
        'top = people.merge(high, on="ID")\n' + HIGHEST.split("\n", 2)[2]
    )
    [top] = people.changes
    assert (top.new, numbers(top)[0]) == (["HIGH"], [1, 2, 3, 4])


def test_a_merge_is_followed_with_its_own_names(files: Any) -> None:
    """Without these names pandas stops: VALUE_x would be there twice."""
    visits(subjects=3, each=1)
    _, people = files(
        'every = pd.read_csv("data/every.csv").assign(VALUE=1, VALUE_x=2)\n'
        'every = every.merge(people, on="ID", suffixes=("", "_y"))\n'
        'ts.table(every, one_row_per_subject=True).add_summary("VALUE")\n'
    )[::-1]
    assert people.changes == []


def test_rows_that_are_there_twice_are_not_one_for_each(see: Any, files: Any) -> None:
    visits(subjects=5, each=3)
    twice = "top = pd.concat([top, top])\nevery = "
    people, _ = files(HIGHEST.replace("every = ", twice, 1))
    assert "<code>top</code>: 20 new rows. You see" in see.after([people])


def test_many_rows_are_written_as_a_range(see: Any) -> None:
    assert see._numbers([1, 2, 3, 7, 9, 10, 11, 12]) == "1, 2, 3, 7, 9 to 12"


def test_a_subject_with_few_rows_stands_for_one_with_too_many(
    see: Any, files: Any
) -> None:
    """Else the rows that are used, else some new rows with all they come from, else
    the first rows of a subject."""
    visits(subjects=3, each=20)
    short = Path("data/people.csv").read_text("utf-8").splitlines()
    Path("data/people.csv").write_text("\n".join(short[:-35]) + "\n", "utf-8")
    people, _ = files(HIGHEST)
    assert people.rows == [81, 82, 83, 84, 85]  # the third subject
    visits(subjects=3, each=20)
    people, _ = files(HIGHEST.replace("> 1", "> 16"))
    assert numbers(people.changes[-1]) == [[17, 18, 19, 20], [37, 38, 39, 40]]
    assert "You see the rows of one subject that the program uses" in see.before(
        [people]
    )
    people, _ = files(HIGHEST.replace("> 1", "> 10"))
    assert numbers(people.changes[-1]) == [[*range(11, 21)]]
    assert "You see 1 of them." in see.after([people])
    assert "You see rows that the new rows in the next tab come" in see.before([people])
    people, _ = files(HIGHEST)
    assert people.rows == [2, 3, 4, 5, 6, 7]
    assert numbers(people.changes[-1])[0] == [*range(2, 21)]
    assert "You see 6 of the 40 rows of one subject" in see.before([people])
    assert '<th scope="row">2 to 20</th>' in see.after([people])


def test_the_subject_with_the_most_new_values_is_the_example(files: Any) -> None:
    visits(subjects=2, each=3)
    lines = Path("data/people.csv").read_text("utf-8").splitlines()
    Path("data/people.csv").write_text(
        "\n".join([*lines[:4], *lines[7:12], "2,AST,3,29"]), "utf-8"
    )
    people, _ = files(HIGHEST)
    assert people.rows == [4, 5, 6, 7, 8, 9]  # Subject 1 has one test only.


def test_one_more_subject_only_if_there_is_room(files: Any) -> None:
    visits(subjects=3, each=4)
    lines = Path("data/people.csv").read_text("utf-8").splitlines()
    Path("data/people.csv").write_text("\n".join([lines[0], *lines[4:]]), "utf-8")
    people, _ = files(HIGHEST)
    assert people.rows == [1, 2, 3, 4, 5]  # 13 rows with the next subject


def test_a_subject_without_rows_in_one_file_is_no_example(files: Any) -> None:
    """Subject 1 has too many rows for the page, and subject 2 has none."""
    visits(subjects=2, each=20)
    lines = Path("data/people.csv").read_text("utf-8").splitlines()
    Path("data/people.csv").write_text("\n".join(lines[:41]) + "\n", "utf-8")
    every, people = files(
        'every = pd.read_csv("data/every.csv")\n'
        'number = people.groupby("ID").size().reset_index(name="ROWS")\n'
        'every = every.merge(number, how="left").fillna({"ROWS": 0})\n'
        'mean = every.groupby("ID", as_index=False)["ROWS"].mean()\n'
        'ts.subject_data(every, id="ID").table(mean).add_summary("ROWS")\n'
    )[::-1]
    assert (every.rows, people.rows) == ([1], [1, 2, 3, 4, 5, 6])


def test_rows_of_no_subject_show_some_new_rows(see: Any, files: Any) -> None:
    [people] = files(
        'each = people.groupby("ARM", as_index=False).agg(N=("ID", "size"))\n'
        'ts.table(each, one_row_per_subject=True).add_summary("N")\n'
    )
    [each] = people.changes
    assert numbers(each) == [[1, 3, 5, 7], [2, 4, 6, 8]]
    assert people.rows == [*range(1, 9)]


def test_numbers_that_come_from_no_row_are_calculated(see: Any, files: Any) -> None:
    out = files(
        'table = ts.table(people, columns="ARM", one_row_per_subject=True)'
        '.add_summary("AGE")\n'
        "ts.table(table.numbers, one_row_per_subject=True).add_count('statistic')\n"
        'hand = pd.DataFrame({"N": [len(people)]})\n'
        'ts.table(hand, one_row_per_subject=True).add_summary("N")\n'
    )
    after = see.after(out)
    assert after.count("The numbers in them are calculated.") == 2
    assert "<code>hand</code>: 1 new row. The numbers in" in after
    assert "From rows" not in after and "The first column" not in after
    assert "Nothing changes in <code>people.csv</code>." in after
    assert see.before(out).count("<table") == 1


def test_rows_put_together_from_one_file_stop(files: Any) -> None:
    """The visit of a row would look changed, and it is the visit of another row."""
    visits(subjects=3, each=2)
    with pytest.raises(ValueError, match="'top' is put together from rows of one file"):
        files(
            steps(
                'top = people.loc[people["VISIT"] == 1, ["ID", "TEST"]].merge(\n'
                '    people.loc[people["VISIT"] == 2, ["VISIT", "VALUE"]], how="cross")'
            )
        )


LOOP = (
    'for sex in ("F", "M"):\n'
    '    some = people[people["SEX"] == sex]\n'
    '    ts.table(some, columns="ARM", one_row_per_subject=True).add_count("SEX")\n'
)


def test_data_that_change_in_turn_say_which_ones_you_see(see: Any, files: Any) -> None:
    says = "<p>The program uses different data in turn. You see the first.</p>"
    assert see.several(files(LOOP)) == says
    # The first table takes the file as it is, and has no tab "After the changes".
    out = files(LOOP.replace('people["SEX"] == sex', 'people["ID"] > "FM".find(sex)*5'))
    assert see.after(out) == "" and see.several(out) == says
    assert see.several(files(TABLE * 2)) == ""  # Two tables from the same data.


def test_what_changes_later_shows_as_it_was_for_the_first_table(
    see: Any, files: Any
) -> None:
    out = files('people["SEX"] = "M"\n' + TABLE + 'people["SEX"] = "F"\n' + TABLE)
    assert see.after(out).count("M <small>was F</small>") == 5
    assert "You see the first." in see.several(out)


def test_rows_that_stay_name_their_file_if_there_are_two(see: Any, files: Any) -> None:
    Path("data/more.csv").write_text("ID\n1\n", "utf-8")
    table = TABLE.replace("(people", '(people[people["AGE"] > 40]')
    some = 'some = people[people["AGE"] > 40]\n' + TABLE.replace("(people", "(some")
    more = 'more = pd.read_csv("data/more.csv")\n'
    for code, name in {table: "The data", some: "<code>some</code>"}.items():
        says = f"<p>{name}: 5 of 8 rows of <code>people.csv</code> stay.</p>"
        assert says in see.after(files(more + code))
        assert f"<p>{name}: 5 of 8 rows stay.</p>" in see.after(files(code))


def test_the_rows_show_the_new_variables_of_the_page(see: Any, files: Any) -> None:
    """``SITE`` has a new value in each row, but it is not on the page."""
    lines = "".join(f"{i},{'S' * max(1, i - 2)}\n" for i in range(1, 9))
    Path("data/more.csv").write_text("ID,SITE\n" + lines, "utf-8")
    table = TABLE.replace('"SEX"', '"SEX", "DOSE"')
    code = 'people = people.merge(pd.read_csv("data/more.csv"))\n'
    people, _ = files(code + 'people["DOSE"] = "Dose 1"\n' + table)
    assert people.changes[0].rows == people.rows == [1, 2, 3, 4, 5, 6]
    assert "You see the first 6 rows" in see.before([people])
    assert "You see" not in see.after([people])
    people, _ = files(code + 'people["DOSE"] = people["ID"] // 8\n' + table)
    assert people.changes[0].rows == [1, 2, 3, 4, 5, 8]
    assert "You see rows that show what changes." in see.after([people])


def test_only_subjects_with_rows_on_the_page_are_counted(see: Any, files: Any) -> None:
    visits(subjects=3, each=1)
    lines = Path("data/people.csv").read_text("utf-8").splitlines()
    Path("data/people.csv").write_text("\n".join([*lines[:3], *lines[5:]]), "utf-8")
    both = (
        'every = pd.read_csv("data/every.csv")\n'
        'mean = people.groupby("ID", as_index=False)["VALUE"].mean()\n'
        'mean = every.merge(mean, how="left").groupby("ID", as_index=False).max()\n'
        'ts.subject_data(every, id="ID").table(mean).add_summary("VALUE", "AGE")\n'
    )
    people, every = files(both)
    assert (people.rows, every.rows) == ([1, 2, 3, 4], [1, 2, 3])
    assert "You see all rows of 2 subjects" in see.before([people])
    assert "You see all rows of 3 subjects" in see.before([every])


# ---- the build stops --------------------------------------------------------


@pytest.mark.parametrize(
    "code",
    [
        'data = people.sort_values("AGE", ignore_index=True)\n',
        'data = pd.concat([people, people[people["ID"] > 4]], ignore_index=True)\n',
        'data = people.set_index("ID").join(people.set_index("ID")[["AGE"]] * 2, '
        'rsuffix="_2").reset_index()\n',
        'data = pd.concat([people, pd.DataFrame({"ID": [9], "ARM": ["A"]})])\n',
    ],
)
def test_rows_of_a_file_without_a_known_source_stop(files: Any, code: str) -> None:
    """Else the page calls them new rows, and their numbers calculated."""
    with pytest.raises(ValueError, match=r"which rows of its file 'data' has.*merge"):
        files(code + TABLE.replace("(people", "(data"))


def test_another_reader_stops(files: Any) -> None:
    code = 'data = pd.read_table("data/people.csv", sep=",")\n'
    with pytest.raises(ValueError, match=r"read_table.*pd.read_csv"):
        files(code + TABLE.replace("(people", "(data"))


def test_a_part_of_a_file_stops(files: Any) -> None:
    for words in ("nrows=3", 'usecols=["ID", "ARM"]'):
        with pytest.raises(ValueError, match=r"not all of people.csv.*pd.read_csv"):
            files(f'some = pd.read_csv("data/people.csv", {words})\n' + TABLE)


def test_one_name_for_different_data_stops(files: Any) -> None:
    Path("data/more.csv").write_text("ID,ARM,AGE,SEX\n1,A,41,F\n", "utf-8")
    table = TABLE.replace("(people", "(data")
    other = ('pd.read_csv("data/more.csv")', "people.assign(NEW=1)")
    for data in other:
        with pytest.raises(ValueError, match=r"'data' has other data later.*own name"):
            files(f"data = people\n{table}data = {data}\n{table}")


def test_a_change_that_the_page_can_not_show_stops(files: Any) -> None:
    """The program never writes ``AGE``, so the variable is not on the page."""
    made = 'data = people.assign(**{"A" + "GE": 1})\n'
    table = 'ts.table(data, columns="ARM", one_row_per_subject=True).add_count("SEX")\n'
    for some in ("", "data = data[2:]\n"):
        with pytest.raises(ValueError, match=r"AGE of 'data' has other values.*Write"):
            files(made + some + table)


@pytest.mark.parametrize(
    ("step", "says"),
    [
        ('people["OLD"] = people["AGE"]', ""),
        ('people["OLD"] = pd.read_csv("data/more.csv")["AGE"]', "another result"),
        ('people["OLD"] = people.loc[7, "AGE"]', "7"),
        ('people = people.assign(OLD=1).sort_values("ID", ignore_index=True)', "known"),
    ],
)
def test_the_build_runs_a_program_with_and_without_labels(
    build: Any, files: Any, step: str, says: str
) -> None:
    """Two files have other labels, so pandas finds no row of one in the other."""

    Path("data/more.csv").write_text(PEOPLE, "utf-8")
    code = (
        f"{START}import tabreport as tr\n{step}\n"
        'report = tr.Report(ts.table(people, one_row_per_subject=True)'
        '.add_summary("AGE", "OLD"))\n'
    )
    Path("small.py").write_text(f"{code}report.save('small.pdf')\n", "utf-8")
    names: dict[str, Any] = {}
    exec(code, names)
    if not says:
        [people] = build._look_on(Path("small.py"), code, [names["report"]])
        assert people.changes[0].new == ["OLD"]
        return
    with pytest.raises(ValueError, match=f"^small: .*{says}.*NO_TABS"):
        build._look_on(Path("small.py"), code, [names["report"]])


def test_a_function_of_pandas_is_followed_like_a_method(files: Any) -> None:
    visits(subjects=5, each=3)
    people, _ = files(
        steps(
            'top = pd.pivot_table(later, "VALUE", ["ID", "TEST"], aggfunc="max")\n'
            "top = top.reset_index()"
        )
    )
    assert numbers(people.changes[-1]) == [[2, 3], [5, 6]]


def test_the_variables_that_a_star_finds_are_used(files: Any) -> None:
    table = 'ts.table(people, columns="ARM", id="ID")'
    [people] = files(table + '.add_summary("A*E").title("SEX: a title")\n')
    assert people.columns == ["ID", "ARM", "AGE"]
    [people] = files(table + ".add_all()\n")
    assert people.columns == ["ID", "ARM", "AGE", "SEX", "NOTE"]


def test_an_empty_text_is_not_missing(see: Any, files: Any) -> None:
    [people] = files('people["FLAG"] = ""\n' + TABLE.replace('"SEX"', '"FLAG"'))
    assert '<td class="new">""</td>' in see.after([people])


def test_the_page_with_new_rows(see: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """The highest of rows 2, 3, 4 of ``advs.csv`` is 66.666667, found by hand."""
    path = EXAMPLES / "vital-blood-pressure.py"
    with see.watch(str(path)) as seen:
        run(path, monkeypatch)
    _, advs = see.files(seen, path.read_text("utf-8"))
    # A value out of the file looks as it does there.
    new = re.findall(r'<td class="num new">(.*?)</td>', see.after([advs]))
    assert new == ["66.666667", "58.666667", "153.33333"]
    after, highest = advs.changes
    assert advs.rows == [*range(1, 13)]
    assert (after.name, after.rows) == ("after", [2, 3, 4, 6, 7, 8, 10, 11, 12])
    assert numbers(highest) == [[2, 3, 4], [6, 7, 8], [10, 11, 12]]
    assert highest.data["AVAL"].head(3).round(6).tolist() == [
        66.666667, 58.666667, 153.33333
    ]  # fmt: skip
