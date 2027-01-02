"""Each example works with Polars too, and prints the same.

A program with data steps has a version in ``docs/examples/polars/``. Without one, the
website says that only the words for reading a file change, and this is tested here.
"""

from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path
from typing import Any

import polars as pl
import pytest
import tabreport as tr
from test_printed import EXAMPLES, NAMES, PRINTED, printed_by

import tabsummary as ts

ROOT = Path(__file__).parents[2]
POLARS = EXAMPLES / "polars"
SAME = sorted(path.stem for path in POLARS.glob("*.py"))
OURS = {
    name
    for kind in (ts, ts.Table, ts.plot, ts.plot.Figure, tr, tr.Report)
    for name in dir(kind)
    if name[0] != "_" and name != "concat"  # ``pl.concat`` is a data step.
}


@pytest.mark.parametrize("name", NAMES)
def test_polars_prints_the_same(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    pytest.importorskip("pypdfium2")
    monkeypatch.syspath_prepend(ROOT / "tools")
    from build_site import as_polars

    file = POLARS / f"{name}.py"
    code = (EXAMPLES / f"{name}.py").read_text("utf-8")
    code = file.read_text("utf-8") if file.exists() else as_polars(code)
    assert not re.search(r"\bpd\b|pandas", code)
    try:
        text = printed_by(monkeypatch, code, str(file))
    except Exception as error:
        if file.exists():
            raise
        pytest.fail(f"{name} has data steps, write {file.relative_to(ROOT)}: {error}")
    assert text == (PRINTED / f"{name}.txt").read_text("utf-8")


def _without_a_duration(data: dict[str, pl.DataFrame]) -> None:
    some = pl.col("USUBJID").is_in(data["cancer_adsl"]["USUBJID"][:40].to_list())
    data["cancer_adsl"] = data["cancer_adsl"].with_columns(
        TRTDURM=pl.when(~some).then("TRTDURM")
    )


def _with_early_days_and_small_letters(data: dict[str, pl.DataFrame]) -> None:
    """Day 0, a day before the first dose, and no day at all."""
    severe = pl.col("AESEV") == "SEVERE"
    place = severe.cum_sum() % 4
    data["adae"] = data["adae"].with_columns(
        AENDY=pl.when(severe & (place < 3))
        .then(pl.lit([0, -2, None]).list.get(place, null_on_oob=True))
        .otherwise("AENDY"),
        AEREL=pl.col("AEREL").str.to_lowercase(),
    )


def _with_a_new_test(data: dict[str, pl.DataFrame]) -> None:
    for name in ("adlb", "adlbhy"):
        if name in data:
            new = data[name].filter(pl.col("PARAMCD") == "ALT").head(50)
            new = new.with_columns(PARAMCD=pl.lit("NEW"), PARAM=pl.lit("New test"))
            data[name] = pl.concat([data[name], new])


def _with_a_new_severity(data: dict[str, pl.DataFrame]) -> None:
    new = pl.int_range(pl.len()) % 50 == 0
    data["adae"] = data["adae"].with_columns(
        AESEV=pl.when(new).then(pl.lit("NEW")).otherwise("AESEV")
    )


@pytest.mark.parametrize(
    "name, change",
    [
        ("figure-states", _without_a_duration),
        ("listing", _with_early_days_and_small_letters),
        ("adverse-events-grade", _with_a_new_severity),
        ("figure-profile-liver", _with_a_new_test),
        ("lab-low-high", _with_a_new_test),
        ("lab-new-abnormal", _with_a_new_test),
        ("liver-overview", _with_a_new_test),
    ],
)
def test_other_data_give_the_same_in_both(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str, change: Any
) -> None:
    """The data of the example do not have these cases, and the data of a user may."""
    pytest.importorskip("pypdfium2")
    (tmp_path / "data").mkdir()
    program = (EXAMPLES / f"{name}.py").read_text("utf-8")
    files = re.findall(r"data/(\w+)\.csv", program)
    before = {one: pl.read_csv(EXAMPLES / f"data/{one}.csv") for one in files}
    data = dict(before)
    change(data)
    assert any(not data[one].equals(before[one]) for one in files)
    for one, frame in data.items():
        frame.write_csv(tmp_path / f"data/{one}.csv")
    monkeypatch.setattr("test_printed.EXAMPLES", tmp_path)
    polars = (POLARS / f"{name}.py").read_text("utf-8")
    with monkeypatch.context() as patch:
        expected = printed_by(patch, program, name)
    assert printed_by(monkeypatch, polars, name) == expected


def _table_part(file: Path) -> list[str]:
    """What the program tells this package: each word in brackets but the data."""
    said = []
    for call in ast.walk(ast.parse(file.read_text("utf-8"))):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute):
            texts = [one for one in call.args if isinstance(one, ast.Constant)]
            if call.func.attr in OURS:
                words = [ast.unparse(one) for one in [*texts, *call.keywords]]
                said.append(f"{call.func.attr}({', '.join(words)})")
    return sorted(said)


@pytest.mark.parametrize("name", SAME)
def test_the_table_part_is_the_same(name: str) -> None:
    """A change of the table in one of the two programs belongs in the other too."""
    polars = _table_part(POLARS / f"{name}.py")
    # The values of a column come in any order in Polars, if it is not told.
    polars = [
        line.replace("unique(maintain_order=True)", "unique()") for line in polars
    ]
    assert polars == _table_part(EXAMPLES / f"{name}.py")


def test_no_program_in_polars_is_left_of_an_example_that_is_gone() -> None:
    assert set(SAME) <= set(NAMES)


def test_every_page_with_a_simple_version_has_a_polars_version() -> None:
    simple = {path.stem for path in (EXAMPLES / "simple").glob("*.py")}
    assert simple <= set(SAME)


@pytest.fixture
def build(monkeypatch: pytest.MonkeyPatch) -> Any:
    pytest.importorskip("pypdfium2")
    monkeypatch.syspath_prepend(ROOT / "tools")
    return importlib.import_module("build_site")


@pytest.mark.parametrize(
    "name, tabs",
    [
        ("food-effect", ["Simple", "Short", "Polars"]),
        ("lab-change-range", ["pandas", "Polars"]),
        ("table-one", []),
    ],
)
def test_the_page_of_an_example_shows_its_programs(
    build: Any, name: str, tabs: list[str]
) -> None:
    code = (EXAMPLES / f"{name}.py").read_text("utf-8")
    text = build._programs(name, code)
    assert re.findall(r'^=== "(.*)"$', text, re.M) == tabs
    said = "Polars works the same: write `pl.read_csv`." in text
    assert said == (not tabs)


def test_the_link_python_gives_the_program_of_the_open_tab(
    build: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The style shows one of the two links, by the tab that is open."""
    monkeypatch.setattr(build, "OUT", tmp_path)
    (tmp_path / "examples").mkdir()
    links = build._links_of("urinalysis", "")
    assert re.findall(r'class="(\S+)" href="(\S+\.py)" download>(\w+)<', links) == [
        ("in-pandas", "urinalysis.py", "Python"),
        ("in-polars", "urinalysis-polars.py", "Python"),
    ]
    for file, of in (("urinalysis", ""), ("urinalysis-polars", "polars/")):
        made = (tmp_path / f"examples/{file}.py").read_text("utf-8")
        assert made == (EXAMPLES / f"{of}urinalysis.py").read_text("utf-8")
    style = (ROOT / "docs/style.css").read_text("utf-8")
    assert ".files .in-polars" in style and ".files .in-pandas" in style
    assert "polars" not in build._links_of("table-one", "")


def test_each_tab_of_a_program_has_a_color_of_its_own(
    build: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The name of the tab stands beside it, so nobody needs the color to read."""
    (tmp_path / "_site").mkdir()
    (tmp_path / "_site/search.json").touch()
    page = tmp_path / "_site/page.html"
    page.write_text('<label for="__tabbed_1_2">Polars</label>', "utf-8")
    monkeypatch.setattr(build, "SITE", tmp_path)
    build.fill({})
    assert 'class="tab-polars">Polars<' in page.read_text("utf-8")
    style = (ROOT / "docs/style.css").read_text("utf-8")
    colors = dict(re.findall(r"> \.tab-([\w-]+) \{ color: (.*?) !important", style))
    assert {"pandas", "polars", "simple", "short"} <= set(colors)
    assert len(set(colors.values())) == len(colors)


def test_the_build_stops_if_polars_gives_another_table(
    build: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    page = """```python
import pandas as pd
```

=== "pandas"

    ```python
    data = pd.DataFrame({"x": [1, 2]})
    ```

=== "Polars"

    ```python
    data = pl.DataFrame({"x": [1, LAST]})
    ```

```python
data["x"].sum()
```
"""
    for folder in ("DOCS", "OUT"):
        monkeypatch.setattr(build, folder, tmp_path)
    (tmp_path / "data").mkdir()
    file = tmp_path / "one.md"
    file.write_text(page.replace("LAST", "2"), "utf-8")
    build.page(Path("one.md"))
    file.write_text(page.replace("LAST", "3"), "utf-8")
    with pytest.raises(RuntimeError, match="Polars prints something else"):
        build.page(Path("one.md"))
