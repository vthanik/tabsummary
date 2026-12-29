"""``ts.stat.find()``, and the names that ``ts.stat`` collects from its modules.

The calls that the catalogue shows are read here: each function must exist and know the
words that are written. Each module runs its own calls in its own test.
"""

from __future__ import annotations

import ast
import inspect
import subprocess
import sys
from types import FunctionType
from typing import Any

import pandas as pd
import pytest

import tabular_summary as ts
from tabular_summary import _compare, _steps, _words
from tabular_summary.stat import _find
from tabular_summary.stat._catalogue import Entry

ENTRIES: tuple[Entry, ...] = ts.stat.CATALOGUE
NAMES = [n for n in ts.stat.__all__ if n not in ("Answer", "find")]


def names(text: str) -> list[str]:
    return [e.name for e in ts.stat.find(text)]


# ---- what is found


@pytest.mark.parametrize(
    "text, first",
    [
        ("wilcoxon", "Wilcoxon rank sum test"),
        ("t test", "t test"),
        ("t.test", "t test"),
        ("wilcox.test", "Wilcoxon rank sum test"),
        ("compare two percents", "risk_difference"),
        ("hazard ratio", "Hazard ratio"),
        ("ANCOVA", "Linear model (ANCOVA)"),
        ("odds ratio", "odds_ratio"),
        ("logrank", "Log-rank test"),
        ("log-rank", "Log-rank test"),
        ("risk_difference", "risk_difference"),
        ("ts.stat.risk_difference", "risk_difference"),
        ("PROC MIXED", "Mixed model for repeated measures (MMRM)"),
        ("mmrm", "Mixed model for repeated measures (MMRM)"),
        ("median", "Median"),
        ("fisher exact", "fisher"),
    ],
)
def test_the_first_answer(text: str, first: str) -> None:
    assert names(text)[0] == first


def test_a_procedure_finds_all_that_it_does() -> None:
    found = names("PROC FREQ")
    assert {"chi_square", "fisher", "cmh", "risk_difference"} <= set(found)
    assert "Mean" not in found
    assert names("proc freq ;") == found == names("  Proc  Freq")


def test_what_is_printed() -> None:
    shown = repr(ts.stat.find("wilcox.test")).split("\n\n")[0]
    assert shown == (
        "Wilcoxon rank sum test: "
        "Are the values in one group higher than in the other?\n"
        '  in a table  .p_values("wilcoxon")\n'
        "  direct      ts.stat.wilcoxon(high, placebo)\n"
        "  SAS         PROC NPAR1WAY WILCOXON\n"
        "  R           wilcox.test(x, y)"
    )
    long = repr(ts.stat.find("PROC FREQ")).split("\n")
    assert any(line.startswith("CMH test") for line in long)
    assert max(map(len, long)) < 100  # one line each


def test_nothing_fits() -> None:
    found = ts.stat.find("weather forecast xyz")
    assert len(found) == 0 and "Nothing fits" in repr(found)


def test_without_a_word_everything_is_listed() -> None:
    assert list(ts.stat.find()) == list(ENTRIES)


# ---- the names


def test_every_function_is_in_the_catalogue() -> None:
    said = " ".join(e.direct for e in ENTRIES)
    functions = [n for n in NAMES if isinstance(getattr(ts.stat, n), FunctionType)]
    assert len(functions) > 100
    assert [n for n in functions if f"ts.stat.{n}(" not in said] == []


def test_a_name_is_the_function_also_after_its_module() -> None:
    code = (
        "import tabular_summary as ts, tabular_summary.stat.mmrm as m, types;"
        "assert isinstance(ts.stat.mmrm, types.FunctionType);"
        "from tabular_summary.stat import shares, linear;"
        "assert isinstance(shares, types.ModuleType);"
        "assert isinstance(linear, types.FunctionType)"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_a_wrong_name_gets_help() -> None:
    with pytest.raises(AttributeError, match="Did you mean 't_test'"):
        _ = ts.stat.ttest
    with pytest.raises(AttributeError, match=r"ts\.stat\.find"):
        _ = ts.stat.xqzkjwv


def test_the_package_loads_without_scipy() -> None:
    """That is what makes it slow. The time itself depends on the computer."""
    code = (
        "import sys, tabular_summary;"
        "print([m for m in ('scipy', 'statsmodels', 'lifelines', 'great_tables')"
        " if m in sys.modules])"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, check=True)
    assert out.stdout.decode().strip() == "[]"


# ---- the calls


def words_fit(call: ast.Call, function: Any) -> None:
    known = inspect.signature(function).parameters
    if any(p.kind is p.VAR_KEYWORD for p in known.values()):
        return
    for word in call.keywords:
        assert word.arg in known, f"{ast.unparse(call)}: {word.arg}"


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e.name)
def test_the_direct_call(entry: Entry) -> None:
    calls = [
        node
        for node in ast.walk(ast.parse(entry.direct))
        if isinstance(node, ast.Call)
        and ast.unparse(node.func).startswith("ts.stat.")
        and ast.unparse(node.func).count(".") == 2
    ]
    assert calls
    for call in calls:
        words_fit(call, getattr(ts.stat, ast.unparse(call.func).split(".")[2]))


@pytest.mark.parametrize(
    "entry", [e for e in ENTRIES if e.in_table], ids=lambda e: e.name
)
def test_the_way_into_a_table(entry: Entry) -> None:
    text = entry.in_table
    if "weights=" in text and "weights" not in inspect.signature(ts.summary).parameters:
        pytest.xfail("weights= of ts.summary is not made yet")
    assert text.startswith(("ts.", ".")), text
    for part in text.split(" or "):
        tree = ast.parse(f"table{part}" if part.startswith(".") else part)
        for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
            step_fits(call)


def step_fits(call: ast.Call) -> None:
    assert isinstance(call.func, ast.Attribute)
    name = call.func.attr
    said = [a.value for a in call.args if isinstance(a, ast.Constant)]
    if ast.unparse(call.func) == f"ts.{name}":
        words_fit(call, getattr(ts, name))
    elif name == "stats":
        for text in said:
            _words.read_all(text)
        for word in call.keywords:
            assert isinstance(word.value, ast.Constant)
            _words.read_all(word.value.value, "percent")
        words_fit(call, _steps.Steps.stats)
    elif name == "compare":
        known = {m for kind in _compare.MEASURES.values() for m in kind}
        for text in said[1:]:
            bare = text.removesuffix(" (ci)")
            assert any(bare.startswith(m) for m in known), text
    else:
        assert name == "p_values", name
        known = {t for kind in _compare.TESTS.values() for t in kind}
        assert not said or said[0] in known, said


def test_words_that_mean_the_same_are_not_empty_words() -> None:
    assert not set.union(*_find.ALIKE) & _find.EMPTY


def test_the_rate_of_a_table_is_made_as_the_catalogue_says() -> None:
    entry = next(e for e in ENTRIES if e.name == "Rate")
    df = pd.DataFrame({"term": ["Fall", None], "years": [1, 3]})
    table = eval(entry.in_table, {"ts": ts, "df": df})
    assert table.cell("Fall").startswith("25.00 (")
