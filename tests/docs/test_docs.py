"""The website and the README: all code runs, and every link has a target.

What a table prints is not tested, only that the README shows what really comes out.
"""

from __future__ import annotations

import contextlib
import importlib
import inspect
import io
import re
import runpy
import shutil
import sys
import warnings
from pathlib import Path
from typing import Any

import pytest

import tabsummary as ts

ROOT = Path(__file__).parents[2]
DOCS = ROOT / "docs"
PAGES = sorted(path.relative_to(DOCS) for path in DOCS.rglob("*.md"))
EXAMPLES = sorted(path.stem for path in (DOCS / "examples").glob("*.py"))
SIMPLE = sorted(path.stem for path in (DOCS / "examples/simple").glob("*.py"))


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """The build script, writing into an empty folder."""
    pytest.importorskip("pypdfium2")
    sys.path.insert(0, str(ROOT / "tools"))
    build = importlib.import_module("build_site")
    out = tmp_path_factory.mktemp("pages")
    shutil.copytree(DOCS, out, dirs_exist_ok=True)
    old, build.OUT = build.OUT, out
    yield build
    build.OUT = old
    sys.path.remove(str(ROOT / "tools"))


@pytest.mark.parametrize("path", PAGES, ids=str)
def test_every_block_of_a_page_runs(site: Any, path: Path) -> None:
    made, late = site.page(path)
    assert not late
    code = len(
        re.findall(r"^ *```(?:python|\{\.python)", (DOCS / path).read_text(), re.M)
    )
    skipped = (DOCS / path).read_text().count(".skip")
    assert len(made) > 0 or code == skipped


@pytest.mark.parametrize("name", EXAMPLES)
def test_every_example_makes_its_files(site: Any, name: str) -> None:
    title, first, told, _ = site.example(name)
    assert title and first
    assert told == "", "an example must not warn"
    for kind in ("pdf", "docx", "rtf", "xlsx"):
        assert (site.OUT / f"examples/{name}.{kind}").stat().st_size > 1000


@pytest.mark.parametrize("name", SIMPLE)
def test_the_simple_version_makes_the_same_table(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    import tabreport as tr

    made: list[str] = []

    def keep(self: tr.Report, *_: str) -> None:
        made.append(str(self))

    def keep_all(reports: list[tr.Report], *_: str) -> None:
        made.extend(map(str, reports))

    monkeypatch.setattr(tr.Report, "save", keep)
    monkeypatch.setattr(tr, "save", keep_all)
    monkeypatch.chdir(DOCS / "examples")
    runpy.run_path(f"{name}.py")
    short = made[:]
    made.clear()
    runpy.run_path(f"simple/{name}.py")
    assert len(made) == 1
    assert made[0] == short[0]


def test_a_table_made_smaller_keeps_the_thickness_of_its_lines(site: Any) -> None:
    import pandas as pd
    import tabreport as tr

    wide = pd.DataFrame(
        {f"A long name for column {n}": ["12.3 (4.56)"] for n in range(9)}
    )
    html = site.table(tr.Report(wide))
    small = float(re.findall(r'style="zoom:([\d.]+)"', html)[0])
    lines = {float(n) for n in re.findall(r"([\d.]+)pt solid", html)}
    assert small < 0.9
    assert min(lines) * small >= 0.74  # below one pixel, a browser can leave it out


def test_the_gallery_shows_every_example(site: Any) -> None:
    assert sorted(site._names()) == EXAMPLES


def test_the_readme_shows_what_comes_out(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    text = (ROOT / "README.md").read_text("utf-8")
    shutil.copytree(DOCS / "examples/data", tmp_path / "docs/examples/data")
    monkeypatch.chdir(tmp_path)
    said: dict[str, Any] = {}
    blocks = re.findall(r"```python\n(.*?)```(?:\n\n```text\n(.*?)```)?", text, re.S)
    assert sum(bool(shown) for _, shown in blocks) == 2
    for code, shown in blocks:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(code, said)
        lines = [line.rstrip() for line in out.getvalue().splitlines()]
        assert "\n".join(lines) == shown.rstrip("\n")
    assert (tmp_path / "table-1.pdf").exists()


def _anchors(path: Path) -> set[str]:
    """The names of the headings, as the website makes them."""
    heads = re.findall(r"^#+ (.*)$", path.read_text("utf-8"), re.M)
    plain = [re.sub(r"[^\w\s-]", "", head).strip().lower() for head in heads]
    return {re.sub(r"[-\s]+", "-", head) for head in plain}


@pytest.mark.parametrize(
    "path", [ROOT / "README.md", *(DOCS / p for p in PAGES)], ids=lambda p: p.name
)
def test_every_link_has_a_target(path: Path) -> None:
    text = re.sub(r"```.*?```", "", path.read_text("utf-8"), flags=re.S)
    for link in re.findall(r"\]\(([^)]*)\)", text):
        link = re.sub(r"\s", "", link)
        if link.startswith("https://"):
            continue
        file, _, anchor = link.partition("#")
        target = (path.parent / file).resolve() if file else path
        if target.suffix == ".zip" or target.name == "how-we-validate.pdf":
            continue  # The build makes it, and stops if a link has no target.
        if target.parent == DOCS / "examples" and target.stem in EXAMPLES:
            target = target.with_suffix(".py")  # The build makes the page of it.
        assert target.exists(), f"{path.name}: {link}"
        if anchor:
            assert anchor in _anchors(target), f"{path.name}: {link}"


def test_every_page_is_in_the_menu(site: Any) -> None:
    titles = {name: (name,) for name in EXAMPLES}
    menu = (DOCS / "mkdocs.yml").read_text("utf-8") + site.menu(titles)
    listed = re.findall(r"([\w/-]+\.md)\b", menu)
    assert len(listed) == len(set(listed)), "a page is listed twice in the menu"
    made = {f"examples/{name}.md" for name in EXAMPLES}
    made |= {f"reference/{name}.md" for name in site.reference()}
    assert set(listed) == {str(path) for path in PAGES} | made


def test_the_menu_of_the_examples_is_short(site: Any) -> None:
    """Each name is short, stands once in its group, and does not repeat the group."""
    assert set(site.MENU) <= set(EXAMPLES)
    code = {name: (DOCS / f"examples/{name}.py").read_text() for name in EXAMPLES}
    titles = {n: c.split("\n")[0].strip('"') for n, c in code.items()}
    for groups in site.EXAMPLES.values():
        for group, some in groups.items():
            names = [site.short(name, titles[name]) for name in some.split()]
            for name, said in zip(some.split(), names, strict=True):
                mark = site.icon(name, titles[name])
                plot = titles[name].startswith("Figure: ")
                assert (mark == "lucide/square-letter-f") == plot, said
            assert len(set(names)) == len(names), group
            assert max(map(len, names)) <= 36, group
            assert not [n for n in names if n.startswith(f"{group} ")], group


def test_no_table_ran_together_into_a_paragraph() -> None:
    """The line below the header of a table holds only signs, and a gap is above it."""
    wrong = []
    for path in PAGES:
        lines = (DOCS / path).read_text("utf-8").split("\n")
        for i, line in enumerate(lines):
            if "|---" in line or "|:--" in line:
                good = re.fullmatch(r"\s*\|([-: ]+\|)+", line) and i > 1
                if not good or lines[i - 2].strip() or lines[i - 1].strip()[:1] != "|":
                    wrong.append(f"{path}:{i + 1}")
    assert not wrong


@pytest.mark.parametrize("path", PAGES, ids=str)
def test_no_heading_starts_with_id_or_class_and_a_sign(path: Path) -> None:
    # The site builder takes the rest of the page as code after "### `id=`".
    text = (DOCS / path).read_text("utf-8")
    assert not re.findall(r"^#+ `(?:id|class)=`.*$", text, re.M)


REFERENCE = [p for p in PAGES if p.parts[0] == "reference" and "index" not in p.name]


@pytest.mark.parametrize("path", REFERENCE, ids=str)
def test_every_setting_of_a_function_has_an_example(site: Any, path: Path) -> None:
    text = (DOCS / path).read_text("utf-8")
    if "{{signature}}" not in text:
        return
    head, _, examples = text.partition("\n## Examples\n")
    assert "\n## See also\n" in head
    settings = re.findall(r"^`(\w+)`.*\n:   ", site.signature(path), re.M)
    block = r"```(?:python|\{\.python[^}]*\})\n(.*?)```"
    code = "".join(re.findall(block, examples, re.S))
    first = {
        "data",
        "columns",
        "what",
        "tables",
        "figures",
        "rows",
        "to",
        "measure",
        "function",
        "display",
        "texts",
        "meanings",
        "show",
        "value",
    }
    plots = path.parent.name == "plot" and path.stem in ts.plot.__all__
    if plots and path.stem != "combine":
        assert "\n## Parts\n\n{{parts}}\n" in head
        first |= site.data_words()  # They have their place on index.md.
    missing = [
        word for word in settings
        if word not in first and not re.search(rf"\b{word}=|\"{word}\":", code)
    ]  # fmt: skip
    assert not missing
    told = site.own_words(path).keys() | (first & site.data_words())
    short = [word for word in settings if word not in told]
    assert not short, "explain them in the part ## Parameters"
    assert ".error" in examples, "show one mistake and its message"


def test_every_method_of_a_figure_has_its_place_and_an_example(site: Any) -> None:
    """Colors, sizes and the like mean the same everywhere. All other words of a method
    stand in one of its programs."""
    looks = "color|linewidth|linestyle|alpha|marker|markersize|hatch|edgecolor|"
    looks += "fontsize|fontweight|group|panel|axis|visible|words|data"
    block = r"```(?:python|\{\.python.*?)\n(.*?)```"
    site.methods(Path())  # It ends with an error if a method has no page.
    for group, names in site.METHODS.items():
        page = DOCS / f"reference/figure/{site.slug(group)}.md"
        text = page.read_text("utf-8")
        for name in names.split():
            part = text.partition(f"## `{name}`\n")[2].split("\n## ")[0]
            assert f"{{{{method {name}}}}}" in part, f"{name} is not on {page.name}"
            code = "".join(re.findall(block, part, re.S))
            assert f".{name}" in code, f"{name} has no example"
            if name.endswith(("_axis", "_points", "_bars")):
                # What one can, its neighbor can too.
                code = text
            method = getattr(ts.plot.Figure, name)
            if isinstance(method, property):
                continue
            for word, one in list(inspect.signature(method).parameters.items())[1:]:
                if one.kind is one.KEYWORD_ONLY and word not in looks.split("|"):
                    assert re.search(rf"\b{word}=", code), f"{name}({word}=)"


def test_every_statistic_has_its_place_and_an_example(site: Any) -> None:
    """The group of a function names its page, and the page calls the function."""
    for group, names in site.STATISTICS.items():
        page = "stat" if group == "Search" else f"stat/{site.slug(group)}"
        text = (DOCS / f"reference/{page}.md").read_text("utf-8")
        for name in names.split():
            part = text.partition(f"## `{name}`\n")[2].split("\n## ")[0]
            assert f"{{{{stat {name}}}}}" in part, f"{name} is not on {page}.md"
            assert f"ts.stat.{name}(" in part, f"{name} has no example"


def test_every_word_of_a_cell_is_explained() -> None:
    from tabsummary._words import NAMES

    sys.path.insert(0, str(ROOT / "tools"))
    try:
        words = importlib.import_module("words")
    finally:
        sys.path.remove(str(ROOT / "tools"))
    told = {word for some in words.NUMBERS.values() for word, *_ in some}
    told |= {word for word, *_ in words.OTHERS}
    told |= {
        "ratio",
        "mean time",
    }  # Never written alone: "risk ratio", "mean time to 24".
    missing = {name for name in NAMES if name not in told and f"{name} ci" not in told}
    assert not missing


@pytest.mark.parametrize("page, least", [("index", 8), ("subject_data", 6)])
def test_the_table_of_calls_in_the_reference_runs(page: str, least: int) -> None:
    import pandas as pd

    import tabsummary as ts

    data = DOCS / "examples/data"
    files = ("adsl", "adae", "adcm", "adlb", "advs")
    said = {f: pd.read_csv(data / f"{f}.csv") for f in files}
    said["safety"] = ts.subject_data(said["adsl"], id="USUBJID", by="TRT01A")
    said["terms"] = {"AEBODSYS": "Class", "AEDECOD": "Term"}
    said["severity"] = {"AESEV": ["MILD", "MODERATE", "SEVERE"]}
    text = (DOCS / f"reference/{page}.md").read_text("utf-8")
    calls = re.findall(r"^\| .* \| `(safety\.[^`]*)` \|$", text, re.M)
    assert len(calls) >= least
    for call in calls:
        # These data have no time to an event, and no tumors.
        if "adtte" not in call and "adtr" not in call:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ts.SummaryWarning)
                made = eval(call, dict(said))
            assert made if isinstance(made, dict | int) else len(made.frame)


def test_the_page_of_line_styles_shows_every_name() -> None:
    from tabsummary.plot._parts import DASHES, HATCHES, MARKERS

    page = (ROOT / "docs/guide/figures/line-styles.md").read_text("utf-8")
    for name in {*DASHES, *MARKERS}:
        assert f'"{name}"' in page, name
    drawn = page.partition("patterns = [")[2].partition("]")[0]
    assert {*HATCHES} - {*drawn} == {"O"}  # a larger "o"
