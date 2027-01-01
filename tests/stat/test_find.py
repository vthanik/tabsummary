"""``ts.stat.find()``, and the names that ``ts.stat`` collects from its modules.

The direct calls that the catalogue shows are read here: each function must exist and
know the words that are written. Each module runs its own calls in its own test. The
steps of a table run here.
"""

from __future__ import annotations

import ast
import inspect
import re
import subprocess
import sys
from types import FunctionType
from typing import Any

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts
from tabsummary.stat import _find, numbers, ranks, survival
from tabsummary.stat._catalogue import Entry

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
        ("VIF", "Linear model (ANCOVA)"),
        ("LACKFIT", "Logistic regression (odds ratios)"),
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
        '  in a table  .add_comparison("p-value", tests="wilcoxon")\n'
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
        "import tabsummary as ts, tabsummary.stat.mmrm as m, types;"
        "assert isinstance(ts.stat.mmrm, types.FunctionType);"
        "from tabsummary.stat import shares, linear;"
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
        "import sys, tabsummary;"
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


def _trial() -> dict[str, Any]:
    """Every way into a table finds its columns here."""
    n, draw = 180, np.random.default_rng(3)
    data = pd.DataFrame({
        "id": range(n), "group": np.resize(["Placebo", "Low", "High"], n),
        "center": draw.choice(["North", "South"], n),
        "sex": draw.choice(["F", "M"], n), "age": draw.normal(60, 9, n).round(),
        "baseline": draw.normal(20, 4, n), "years": draw.uniform(0.5, 2, n),
        "months": draw.uniform(1, 20, n), "died": draw.integers(0, 2, n),
        "falls": draw.poisson(1.2, n), "severity": draw.integers(1, 4, n),
        "auc": draw.lognormal(3, 0.4, n), "change": draw.normal(2, 3, n),
    })  # fmt: skip
    visits = [data.assign(visit=v, change=draw.normal(2, 3, n)) for v in ("1", "2")]
    events = pd.DataFrame({"id": draw.integers(0, n, 90), "term": "Fall"})
    study = ts.subject_data(
        data, id="id", by="group", levels={"group": ["Placebo", "Low", "High"]}
    )
    survival = study.table().add_survival(
        time="months", time_unit="months", event={"died": 1}
    )
    rate = study.table(events).add_rate(
        "term", count="subjects", time="years", time_unit="years"
    )
    return {
        "empty": study.table(), "events": study.table(events), "rate": rate,
        "numbers": study.table().add_summary("age"), "survival": survival,
        "shares": study.table().add_count("sex"), "models": ts.table(data, id="id"),
        "visits": ts.table(pd.concat(visits), id="id"),
        "data": data, "columns": ["age", "change"],
    }  # fmt: skip


TRIAL = _trial()


def _start(entry: Entry) -> str:
    """The table that the step of an entry goes on with."""
    text = entry.in_table
    if ".add_model(" in text:
        return "visits" if "mmrm" in text else "models"
    if ".add_rate(" in text:
        return "events"
    if not text.startswith(".add_comparison("):
        return "empty"
    if entry in survival.CATALOGUE:
        return "survival"
    if "rate" in text:
        return "rate"
    of_numbers = "Adjusted p-values", "Dunnett test", "van_elteren"
    own = (*numbers.CATALOGUE, *ranks.CATALOGUE)
    return "numbers" if entry in own or entry.name in of_numbers else "shares"


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize(
    "entry", [e for e in ENTRIES if e.in_table], ids=lambda e: e.name
)
def test_the_way_into_a_table(entry: Entry) -> None:
    """It runs as it is written, and prints a number more."""
    text = entry.in_table
    if text.startswith("ts."):
        assert "1.00" in repr(eval(text, {"ts": ts, **TRIAL}))
        return
    before = TRIAL[_start(entry)]
    made = eval(f"before{text}", {"before": before})
    (page,) = made.pages
    have = 0
    if text.startswith(".add_comparison("):
        have = sum(bool(x) for _, cells in before.pages[0].rows for x in cells)
    cells = [x for _, row in page.rows for x in row if x]
    assert len(cells) > have, text
    assert not {"NE", "NA"} & {*cells}, text


def test_words_that_mean_the_same_are_not_empty_words() -> None:
    assert not set.union(*_find.ALIKE) & _find.EMPTY


def test_no_way_names_a_step_that_is_gone() -> None:
    old = re.compile(r"\.(compare|p_values|stats)\(|ts\.(summary|counts|model)\(")
    assert [e.name for e in ENTRIES if old.search(e.in_table)] == []


def test_the_rate_of_a_table_is_made_as_the_catalogue_says() -> None:
    entry = next(e for e in ENTRIES if e.name == "Rate")
    people = pd.DataFrame({"id": [1, 2], "years": [1, 3]})
    falls = pd.DataFrame({"id": [1], "term": ["Fall"]})
    table = ts.subject_data(people, id="id").table(falls)
    (page,) = eval(f"table{entry.in_table}", {"table": table}).pages
    # One subject with a fall in 1 + 3 years: 25 for 100 years.
    assert page.rows[-1][1][0].startswith("25.00 (")
