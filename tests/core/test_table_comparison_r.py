"""``.add_comparison()`` against the output of SAS and R in ``validation/expected``.

`tests/stat` checks the formulas. Here the same numbers come out of a table, so the step
gives the right subjects, in the right order, to the right formula.
"""

from __future__ import annotations

import ast
import csv
import math
import re
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import numpy as np
import pandas as pd
import pytest
from reference import ADAS, ARMS, HOME, LUNG, SEX, expected

import tabsummary as ts

PARTS = {"estimate": "", "conf_low": " ci low", "conf_high": " ci high"}


def number(made: Any, statistic: str, /, **where: Any) -> float:
    """The one number of a comparison, not rounded."""
    found = made.numbers
    for name, value in {"statistic": statistic, **where}.items():
        found = found[found[name] == value]
    assert len(found) == 1, f"{len(found)} rows with {statistic!r} and {where}"
    return float(found["value"].iloc[0])


def close(ours: float, value: float, tolerance: float, what: str) -> None:
    if math.isnan(value):
        assert math.isnan(ours), what
        return
    limit = tolerance * max(1, abs(value)) if tolerance < 1e-3 else tolerance
    assert abs(ours - value) <= limit, f"{what}: {ours} is not {value}"


def check(table: Any, measure: str, test: str, file: str = "tables") -> None:
    """The effect and its interval, as far as the file has them."""
    want = expected(file, test)
    assert "estimate" in want
    for name, ending in PARTS.items():
        if name in want:
            ours = number(table, f"{measure}{ending}", kind="comparison")
            close(ours, *want[name], f"{test}, {name}")


def p_of(table: Any, **where: Any) -> float:
    return number(table, "p", kind="p-value", **where)


# ---- counts: every call of the files that a table can make


Tables = Sequence[Sequence[Sequence[int]]]


def subjects(strata: Tables, first: str = "Drug", other: str = "Placebo") -> Any:
    """One row for each subject of ``[[[yes, no], [yes, no]], ...]``."""
    return pd.DataFrame(
        [
            {"arm": arm, "better": answer, "site": f"Site {i}"}
            for i, two in enumerate(strata)
            for arm, counts in zip((first, other), two, strict=True)
            for answer, count in zip(("yes", "no"), counts, strict=True)
            for _ in range(count)
        ]
    ).reset_index(names="id")


def counted(strata: Tables) -> Any:
    data = subjects(strata)
    levels = {"arm": ["Drug", "Placebo"], "better": ["yes", "no"]}
    return ts.table(data, id="id", columns="arm", levels=levels).add_count(
        rows="Better", where={"better": "yes"}
    )


def calls(file: str) -> dict[str, list[tuple[str, float, float]]]:
    """The numbers of each call, ``risk_difference([36, 12], [154, 77], 'wald')``.

    Calls with a name such as ``DRUG`` instead of numbers are left out.
    """
    out: dict[str, list[tuple[str, float, float]]] = {}
    with (HOME / f"expected/{file}.csv").open() as f:
        for r in csv.DictReader(f):
            if "(" in r["test"] and not re.search("[*A-Z]", r["test"]):
                one = (r["element"], float(r["value"]), float(r["tolerance"]))
                out.setdefault(r["test"], []).append(one)
    return out


def read(call: str) -> tuple[str, list[Any], dict[str, Any]]:
    tree = ast.parse(call, mode="eval").body
    assert isinstance(tree, ast.Call) and isinstance(tree.func, ast.Name)
    named = {str(k.arg): ast.literal_eval(k.value) for k in tree.keywords}
    return tree.func.id, [ast.literal_eval(a) for a in tree.args], named


MEASURES = {
    "risk_difference": "difference", "common_risk_difference": "difference",
    "risk_ratio": "risk ratio", "odds_ratio": "odds ratio",
    "common_odds_ratio": "odds ratio",
}  # fmt: skip


def effects(file: str) -> Iterator[Any]:
    for call, wanted in calls(file).items():
        name, said, named = read(call)
        if name not in MEASURES or {"not_worse_by", "higher_is_better"} & {*named}:
            continue
        if name.startswith("common"):
            strata = said[0]
            if len(said) > 1:  # events and subjects, one list for each stratum
                strata = [
                    [[a, n - a] for a, n in zip(*two, strict=True)]
                    for two in zip(*said[:2], strict=True)
                ]
            named = dict(zip(("method", "confidence"), said[2:], strict=False)) | named
        else:
            strata = [[[a, n - a] for a, n in zip(*said[:2], strict=True)]]
            named = dict(zip(("method", "confidence"), said[2:], strict=False)) | named
        parts = [one for one in wanted if one[0] in PARTS]
        if parts and {*named} <= {"method", "confidence"}:
            yield pytest.param(MEASURES[name], strata, named, parts, id=call)


EFFECTS = [*effects("shares"), *effects("strata")]


def test_the_files_have_many_effects() -> None:
    """If the names in the files change, the next test must not become empty."""
    assert len(EFFECTS) > 80


@pytest.mark.parametrize(("measure", "strata", "named", "parts"), EFFECTS)
def test_effects_of_counts(
    measure: str, strata: Tables, named: dict[str, Any], parts: list[Any]
) -> None:
    level = f"{100 * named.get('confidence', 0.95):g}%"
    word = f"{measure} ({level} {named.get('method', '')} ci)".replace("  ", " ")
    said = {"strata": "site"} if len(strata) > 1 else {}
    table = counted(strata).add_comparison(word, reference="Placebo", **said)
    points = 100 if measure == "difference" else 1  # a table prints percentages
    for name, value, tolerance in parts:
        ours = number(table, f"{measure}{PARTS[name]}", kind="comparison")
        close(ours / points, value, tolerance, name)


TESTS = {"chi_square": "chi-square", "fisher": "fisher", "cmh": "cmh"}


def of_counts() -> Iterator[Any]:
    for file in ("shares", "strata"):
        for call, wanted in calls(file).items():
            name, said, named = read(call)
            p = [one[1:] for one in wanted if one[0] == "p_value"]
            if name not in TESTS or named or len(said) != 1 or not p:
                continue
            strata = said[0] if name == "cmh" else [said[0]]
            if any(len(row) != 2 or len(two) != 2 for two in strata for row in two):
                continue
            yield pytest.param(name, strata, *p[0], id=call)


@pytest.mark.parametrize(("test", "strata", "value", "tolerance"), [*of_counts()])
def test_tests_of_counts(
    test: str, strata: Tables, value: float, tolerance: float
) -> None:
    said: dict[str, Any] = {} if test == "cmh" else {"tests": TESTS[test]}
    if test == "cmh":
        said = {"strata": "site"}
    table = counted(strata).add_comparison("p-value", **said)
    close(p_of(table), value, tolerance, test)


def paired(table: Sequence[Sequence[int]]) -> Any:
    """Each subject has both treatments: ``[[both, first], [second, none]]``."""
    rows = [
        (i, arm, answer)
        for i, (one, two) in enumerate(
            pair
            for a, line in zip(("yes", "no"), table, strict=True)
            for b, count in zip(("yes", "no"), line, strict=True)
            for pair in [(a, b)] * count
        )
        for arm, answer in (("Drug", one), ("Placebo", two))
    ]
    data = pd.DataFrame(rows, columns=["id", "arm", "better"])
    people = ts.subject_data(data, id="id", by="arm", crossover=True)
    return people.table().add_count("better", where={"better": "yes"})


def test_mcnemar() -> None:
    done = 0
    for call, wanted in calls("shares").items():
        name, said, named = read(call)
        want = {part: (value, tolerance) for part, value, tolerance in wanted}
        if name != "mcnemar" or len(said) != 1 or named or "p_value" not in want:
            continue
        if len(said[0]) != 2:
            continue
        table = paired(said[0]).add_comparison(
            "difference (ci)", "p-value", reference="Placebo", tests="mcnemar"
        )
        close(p_of(table), *want["p_value"], call)
        for part, ending in PARTS.items():
            if part in want:
                ours = number(table, f"difference{ending}", kind="comparison")
                close(ours / 100, *want[part], call)
        done += 1
    assert done


# ---- means, ranks and times of the same data as the old tables


SHARES = LUNG.assign(good=(LUNG["ecog"] <= 1).astype(int))
BETTER = ADAS.assign(better=np.where(ADAS["cibic"].isna(), None, ADAS["cibic"] <= 3))


def lung(data: Any = LUNG) -> Any:
    return ts.table(data.assign(who=range(len(data))), id="who", columns="sex",
                    levels=SEX)  # fmt: skip


def adas(stats: str = "mean (sd)", data: Any = ADAS) -> Any:
    who = data.assign(who=range(len(data)))
    table = ts.table(who, id="who", columns="arm", levels={"arm": ARMS})
    return table.add_summary("change", stats=stats)


def means(stats: str = "mean (sd)") -> Any:
    return lung().add_summary("time", stats=stats)


def good() -> Any:
    return lung(SHARES).add_count(rows="Good", where={"good": 1})


def better() -> Any:
    known = BETTER[BETTER["better"].notna()]
    who = known.assign(who=range(len(known)))
    table = ts.table(who, id="who", columns="arm", levels={"arm": ARMS})
    return table.add_count(rows="Better", where={"better": True})


def curves(**said: Any) -> Any:
    return lung().add_survival(
        time="time", time_unit="days", event={"event": 1},
        stats=["events (%)", "median (ci)"], **said,
    )  # fmt: skip


WORDS: list[tuple[str, str, Callable[[], Any], str, dict[str, Any]]] = [
    ("t test", "difference", means, "difference (ci)", {}),
    ("t test equal variances", "difference", means, "difference (pooled ci)", {}),
    ("mean ratio", "mean ratio", lambda: means("geometric mean"),
     "mean ratio (ci)", {}),
    ("risk ratio strata", "risk ratio", good, "risk ratio (ci)", {"strata": "part"}),
    ("odds ratio strata", "odds ratio", good, "odds ratio (ci)", {"strata": "part"}),
    ("difference strata", "difference", good, "difference (ci)", {"strata": "part"}),
    ("odds ratio adjust", "odds ratio", good, "odds ratio (ci)",
     {"covariates": ["age"]}),
    ("ancova lung", "difference", means, "difference (ci)", {"covariates": ["age"]}),
    ("difference at 365", "difference at", curves, "difference at 365 (ci)", {}),
    ("mean time difference", "mean time difference to", curves,
     "mean time to 365 (ci)", {}),
    ("mean time ratio", "mean time ratio to", curves,
     "mean time ratio to 365 (ci)", {}),
    ("hazard ratio", "hazard ratio", curves, "hazard ratio (ci)", {}),
    ("hazard ratio strata", "hazard ratio", curves, "hazard ratio (ci)",
     {"strata": "ecog"}),
    ("hazard ratio adjust", "hazard ratio", curves, "hazard ratio (ci)",
     {"covariates": ["age", "ecog"]}),
    ("hazard ratio both", "hazard ratio", curves, "hazard ratio (ci)",
     {"covariates": ["age"], "strata": "ecog"}),
]  # fmt: skip


@pytest.mark.parametrize(
    ("test", "measure", "make", "word", "said"), WORDS, ids=[w[0] for w in WORDS]
)
def test_effects_are_those_of_r(
    test: str, measure: str, make: Callable[[], Any], word: str, said: dict[str, Any]
) -> None:
    check(make().add_comparison(word, reference="Men", **said), measure, test)


P_VALUES: list[tuple[str, Callable[[], Any], dict[str, Any]]] = [
    ("t test", means, {}),
    ("wilcoxon", means, {"tests": "wilcoxon"}),
    ("wilcoxon", lambda: means("median"), {}),
    ("anova", adas, {}),
    ("anova strata", adas, {"strata": "site"}),
    ("ancova overall", adas, {"covariates": ["base"]}),
    ("kruskal-wallis", lambda: adas("median"), {}),
    ("kruskal-wallis", adas, {"tests": "kruskal-wallis"}),
    ("van elteren groups", lambda: adas("median"), {"strata": "site"}),
    ("chi-square", good, {}),
    ("fisher", good, {"tests": "fisher"}),
    ("cmh", good, {"strata": "part"}),
    ("logistic overall", better, {"covariates": ["base"]}),
    ("trend", better, {"tests": "trend"}),
    ("log-rank", curves, {}),
    ("log-rank strata", curves, {"strata": "ecog"}),
]


@pytest.mark.parametrize(
    ("test", "make", "said"),
    P_VALUES,
    ids=[f"{p[0]} {i}" for i, p in enumerate(P_VALUES)],
)
def test_p_values_are_those_of_r(
    test: str, make: Callable[[], Any], said: dict[str, Any]
) -> None:
    table = make().add_comparison("p-value", **said)
    close(p_of(table), *expected("tables", test)["p_value"], test)


def two(first: Sequence[float], other: Sequence[float], stats: str) -> Any:
    data = pd.DataFrame(
        {"arm": ["Drug"] * len(first) + ["Placebo"] * len(other),
         "value": [*first, *other]}
    )  # fmt: skip
    table = ts.table(data.assign(who=range(len(data))), id="who", columns="arm")
    return table.add_summary("value", stats=stats)


TALL = [1.1, 2.3, 3.7, 4.2, 5.9, 7.4, 8.8]
WIDE = [0.4, 1.9, 2.6, 3.1, 4.9, 5.2, 6.6, 9.3, 9.9]
STIM_1 = [1.94] * 2 + [2.92] * 4 + [3.27] * 4 + [3.70] * 2 + [3.74]
STIM_2 = [3.27] * 3 + [3.70] * 2 + [3.74]


@pytest.mark.parametrize(
    ("test", "first", "other", "word"),
    [
        ("shift tall 95", TALL, WIDE, "difference (ci)"),
        ("shift tall 90", TALL, WIDE, "median difference (90% ci)"),
        ("shift tall exact 95", TALL, WIDE, "median difference (exact ci)"),
        ("shift tall exact 90", TALL, WIDE, "difference (90% exact ci)"),
        ("shift react 98", STIM_2, STIM_1, "median difference (98% ci)"),
    ],
)
def test_the_shift_of_hodges_and_lehmann(
    test: str, first: list[float], other: list[float], word: str
) -> None:
    table = two(first, other, "median").add_comparison(word, reference="Placebo")
    check(table, "median difference", test, "ranks")


def example(name: str) -> list[dict[str, str]]:
    path = HOME / "sas/examples" / name / "data.csv"
    return list(csv.DictReader(path.read_text().splitlines()))


@pytest.mark.parametrize(
    ("test", "name"),
    [
        ("signed rank large", "camis_signed_rank_large"),
        ("signed rank small", "camis_signed_rank_small"),
    ],
)
def test_the_signed_rank_test(test: str, name: str) -> None:
    rows = [
        (i, arm, float(r[column]))
        for i, r in enumerate(example(name))
        for arm, column in (("Drug", "b"), ("Placebo", "a"))
    ]
    data = pd.DataFrame(rows, columns=["id", "arm", "value"])
    people = ts.subject_data(data, id="id", by="arm", crossover=True)
    table = people.table().add_summary("value", stats="median")
    table = table.add_comparison("p-value", reference="Placebo", tests="signed rank")
    close(p_of(table), *expected("ranks", test)["p_value"], test)


# ---- several treatments and one Placebo


FEW = [0.01, 0.02, 0.03, 0.5, 0.02, 0.0004, 0.049, 1]


@pytest.mark.parametrize(
    "way", ["bonferroni", "holm", "hochberg", "hommel", "fdr", "by", "sidak"]
)
def test_corrections_of_the_p_values_of_one_row(way: str) -> None:
    """A function returns the eight p-values of the file, one for each dose."""
    doses = [f"Dose {i}" for i in range(1, 9)]
    data = pd.DataFrame(
        {"arm": ["Placebo"] * 2 + [d for d in doses for _ in range(2)],
         "value": [0.0, 1.0] + [float(i) for i in range(1, 9) for _ in range(2)]}
    )  # fmt: skip
    data["id"] = range(len(data))
    table = ts.table(data, id="id", columns="arm", levels={"arm": ["Placebo", *doses]})
    table = table.add_summary("value", stats="mean").add_comparison(
        "p-value", reference="Placebo", p_adjust=way,
        tests=lambda groups: FEW[int(max(groups[0])) - 1],
    )  # fmt: skip
    want = expected("multiple", f"adjust 8 {way}")
    for i, dose in enumerate(doses, 1):
        close(p_of(table, group=dose), *want[str(i)], dose)


def test_the_dunnett_test() -> None:
    blood = {
        "A": [9.76, 8.80, 7.68, 9.36],
        "B": [12.80, 9.68, 12.16, 9.20, 10.55],
        "Control": [7.40, 8.50, 7.20, 8.24, 9.84, 8.32],
    }
    data = pd.DataFrame(
        [(arm, value) for arm, own in blood.items() for value in own],
        columns=["arm", "value"],
    ).reset_index(names="id")
    table = ts.table(data, id="id", columns="arm").add_summary("value", stats="mean")
    table = table.add_comparison("p-value", reference="Control", p_adjust="dunnett")
    want = expected("multiple", "dunnett blood")
    for arm in "AB":
        close(p_of(table, group=arm), *want[f"{arm} p_value"], arm)
