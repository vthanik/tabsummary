"""Compares this package with published numbers of SAS and R, digit by digit.

Run it with ``uv run python validation/run.py``. ``validation/README.md`` explains it.
"""

from __future__ import annotations

import argparse
import csv
import fnmatch
import html
import importlib.util
import math
import subprocess
import sys
import tempfile
import traceback
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path
from types import ModuleType
from typing import Any

HERE = Path(__file__).resolve().parent
EQUAL, DIFFERENT, SKIPPED = "equal", "different", "not compared"
R_TOLERANCE = 1e-6
"""How far R and Python packages may be away, as a share of their number."""
SOURCES = ("SAS", "SAS run", "R", "Python")
"""``SAS`` is output that SAS published in a manual or a paper, ``SAS run`` is what
SAS printed when we ran the program ourselves."""
SAS_RUN = "9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026"
"""Where and when the numbers of the files sas_run.csv were made."""


# The comparer. tests/test_validation.py shows that each part can fail.


def as_printed(printed: str, decimals: int, ours: Any) -> bool:
    """Is our number, rounded, the printed one? Every printed digit counts."""
    if not isinstance(ours, (int, float)) or not math.isfinite(ours):
        return False
    if printed[0] == "<":
        return 0 <= ours < float(printed[1:])
    if printed[0] == ">":
        return float(printed[1:]) < ours <= 1
    half = 0.5 * 10.0**-decimals
    return bool(abs(ours - float(printed)) <= half * (1 + 1e-7))


def near(theirs: float, ours: Any, tolerance: float = R_TOLERANCE) -> bool:
    """Is our number the other one, within a share of it? Near 0: within 1e-9."""
    if not isinstance(ours, (int, float)) or not math.isfinite(ours):
        return False
    return abs(ours - theirs) <= max(tolerance * abs(theirs), 1e-9)


@dataclass(frozen=True)
class Proof:
    """Why SAS printed another last digit: R stopped where SAS stops gives that digit.

    ``low`` and ``high`` are the same number, unless only a range is known.
    """

    how: str
    low: float
    high: float

    def explains(self, printed: str, decimals: int) -> bool:
        """Only if it gives the printed number. The words alone prove nothing."""
        if printed[0] == "<":
            return 0 <= self.high < float(printed[1:])
        half = 0.5 * 10.0**-decimals * (1 + 1e-7)
        return self.low <= float(printed) + half and self.high >= float(printed) - half


STEPS = (
    "{}. A model is found by repeated steps, and SAS ends them a little early. R, "
    "stopped at the same step, prints the digits of SAS; R run to the end equals us"
)
EARLY = (
    "A model is found by repeated steps, and SAS ends them a little early. The same "
    "program with stricter limits for the end gives our number"
)
ALSO = (
    "The same program in SAS {} prints these digits too. With stricter limits for the "
    "end of the repeated steps it gives our number"
).format(SAS_RUN.split(" (")[0])


@dataclass
class Line:
    """One number: what SAS, R and Python packages say, and what we say."""

    example: str
    procedure: str
    element: str
    sas: str | None = None
    decimals: int = 0
    place: str = ""
    run: float | None = None
    run_strict: float | None = None
    run_place: str = ""
    r: float | None = None
    r_from: str = ""
    r_tolerance: float = R_TOLERANCE
    python: dict[str, float] = field(default_factory=dict)
    ours: float | None = None
    why: dict[str, str] = field(default_factory=dict)
    no_python: str = "not asked from a Python package"
    source: str = ""

    def result(self, source: str) -> str:
        if source == "SAS":
            if self.sas is None or "ours" in self.why:
                return SKIPPED
            return (
                EQUAL if as_printed(self.sas, self.decimals, self.ours) else (DIFFERENT)
            )
        if source == "SAS run":
            if self.run is None or "ours" in self.why:
                return SKIPPED
            return EQUAL if near(self.run, self.ours) else DIFFERENT
        if source == "R":
            if self.r is None or "ours" in self.why:
                return SKIPPED
            return EQUAL if near(self.r, self.ours, self.r_tolerance) else DIFFERENT
        if not self.python or "ours" in self.why:
            return SKIPPED
        same = [near(v, self.ours, self.r_tolerance) for v in self.python.values()]
        return EQUAL if all(same) else DIFFERENT

    def verdict(self) -> str:
        """Equal only if nobody disagrees, or if each disagreement is explained."""
        results = {s: self.result(s) for s in SOURCES}
        if any(v == DIFFERENT and s not in self.why for s, v in results.items()):
            return DIFFERENT
        if set(results.values()) == {SKIPPED}:
            return SKIPPED
        return EQUAL


def explain(
    line: Line, proof: Proof | None, differences: Mapping[tuple[str, str, str], str]
) -> None:
    """Write down why somebody differs from us, if that is known and shown.

    Three ways, and no fourth one. SAS ended its steps early: the same program with
    stricter limits gives our number. SAS in a manual: a proof gives the digits that
    it printed. Anybody: ``differences.csv`` names the reason, and somebody else
    equals us.
    """
    results = {s: line.result(s) for s in SOURCES}
    strict = line.run_strict is not None and near(line.run_strict, line.ours)
    if strict and results["SAS run"] == DIFFERENT:
        line.why["SAS run"], results["SAS run"] = EARLY, "explained"
    if strict and results["SAS"] == DIFFERENT and line.sas and line.run is not None:
        if as_printed(line.sas, line.decimals, line.run):
            line.why["SAS"], results["SAS"] = ALSO, "explained"
    if results["SAS"] == DIFFERENT and proof and line.sas:
        if proof.explains(line.sas, line.decimals):
            line.why["SAS"] = (
                STEPS.format(proof.how) if "step" in proof.how else (proof.how)
            )
            results["SAS"] = "explained"
    for s in SOURCES:
        reason = differences.get((line.example, line.element, s))
        reason = reason or differences.get((line.example, "*", s))
        if results[s] == DIFFERENT and reason and EQUAL in results.values():
            line.why[s] = reason


def join(
    expected: list[dict[str, str]],
    ours: Mapping[str, Any],
    not_compared: Mapping[str, str],
    r: Mapping[str, Mapping[str, str]],
    python: Mapping[str, Mapping[str, float]],
    differences: Mapping[tuple[str, str, str], str],
    proofs: Mapping[tuple[str, str], Proof],
    example: str,
    procedure: str,
    source: str,
    not_available: Mapping[str, str] | None = None,
    sas_run: Mapping[str, Mapping[str, str]] | None = None,
) -> tuple[list[Line], list[str]]:
    """Put the numbers of all sources beside each other, by name.

    Also gives a list of problems: names that only one side knows, names that
    stand twice. Such a list must be empty, or the validation fails.
    """
    problems = []
    names = [row["element"] for row in expected]
    problems += [
        f"{example}: '{n}' stands {k} times in expected.csv"
        for n, k in Counter(names).items()
        if k > 1
    ]
    printed = {row["element"]: row for row in expected}
    sas_run = sas_run or {}
    known = list(dict.fromkeys([*printed, *r, *sas_run]))
    everywhere = {n for numbers in python.values() for n in numbers}
    problems += [
        f"{example}: nobody else has the number '{n}'"
        for n in dict.fromkeys([*ours, *everywhere])
        if n not in known
    ]
    lines = []
    for n in known:
        line = Line(example, procedure, n, source=source)
        if n in printed:
            line.sas = printed[n]["value"]
            line.decimals = int(printed[n]["decimals"])
            line.place = printed[n]["place"]
        if n in sas_run:
            line.run = float(sas_run[n]["value"])
            line.run_place = sas_run[n]["place"]
            if sas_run[n]["strict"]:
                line.run_strict = float(sas_run[n]["strict"])
        if n in r:
            line.r = float(r[n]["value"])
            line.r_from = r[n]["from"]
            line.r_tolerance = float(r[n]["tolerance"])
        line.python = {p: float(v[n]) for p, v in python.items() if n in v}
        if n in ours:
            line.ours = float(ours[n]) if ours[n] is not None else math.nan
        else:
            reason = first_match(n, not_compared)
            if reason is None:
                problems.append(f"{example}: we give no number for '{n}'")
            else:
                line.why["ours"] = reason
        line.no_python = first_match(n, not_available or {}) or line.no_python
        explain(line, proofs.get((example, n)), differences)
        lines.append(line)
    return lines, problems


def first_match(name: str, reasons: Mapping[str, str]) -> str | None:
    found = (w for k, w in reasons.items() if fnmatch.fnmatchcase(name, k))
    return next(found, None)


# Reading what is kept


def rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(path: Path) -> ModuleType:
    name = f"validation_{path.parent.parent.name}_{path.parent.name}_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))  # for helpers.py
    spec.loader.exec_module(module)
    return module


def calculations(folder: Path) -> tuple[dict[str, Any], dict[str, dict[str, str]]]:
    """The functions of a folder by example, and the reasons for what is left out."""
    found: dict[str, Any] = {}
    reasons: dict[str, dict[str, str]] = {}
    for path in sorted(folder.glob("[a-z]*.py")):
        module = load(path)
        for name, f in vars(module).items():
            if callable(f) and getattr(f, "__module__", "") == module.__name__:
                found[name] = f
        for word in ("NOT_COMPARED", "NOT_AVAILABLE"):
            reasons |= getattr(module, word, {})
    return found, reasons


def read_data(folder: Path) -> Any:
    """Every data file of an example. With one file: that table."""
    import pandas as pd

    files = [
        p for p in sorted(folder.glob("*.csv")) if p.stem not in {"expected", "about"}
    ]
    cache = folder.parents[1] / "cache" / f"{folder.name}.csv"
    if not files and cache.exists():
        files = [cache]
    # Only an empty cell is missing. A group may be called "None" or "NA".
    tables = {
        p.stem: pd.read_csv(p, keep_default_na=False, na_values=[""]) for p in files
    }
    if not tables:
        return None
    return next(iter(tables.values())) if len(tables) == 1 else tables


def run_examples(root: Path) -> tuple[list[Line], list[str]]:
    """One folder of examples: ``validation/sas`` or ``validation/r``."""
    ours, reasons = calculations(root / "ours")
    others, not_available = calculations(root / "others")
    r: dict[str, dict[str, dict[str, str]]] = {}
    sas_run: dict[str, dict[str, dict[str, str]]] = {}
    for name, kept in (("r_results.csv", r), ("sas_run.csv", sas_run)):
        for row in rows(root / name):
            kept.setdefault(row["example"], {})[row["element"]] = row
    differences = {
        (d["example"], d["element"], d["source"]): d["reason"]
        for d in rows(root / "differences.csv")
    }
    proofs = {
        (d["example"], d["element"]): Proof(d["how"], float(d["low"]), float(d["high"]))
        for d in rows(root / "proofs.csv")
    }
    lines: list[Line] = []
    problems: list[str] = []
    for folder in sorted((root / "examples").iterdir()):
        if not folder.is_dir():
            continue
        name = folder.name
        about = rows(folder / "about.csv")[0]
        expected = rows(folder / "expected.csv")
        data = read_data(folder)
        skip = dict(reasons.get(name, {}))
        values: dict[str, Any] = {}
        python: dict[str, dict[str, float]] = {}
        if data is None:
            skip["*"] = f"The data are not here. Run validation/{root.name}/fetch.py"
        elif name in ours:
            result = attempt(ours[name], data, name, problems)
            values = result or {}
            if result is None:
                skip["*"] = "The calculation stopped"  # Said once, as a problem.
            if name in others:
                found = attempt(others[name], data, name, problems) or {}
                python = {f"{p} {version(p)}": v for p, v in found.items()}
        elif "*" not in skip:
            problems.append(f"{name}: no calculation is written")
            skip["*"] = "No calculation is written"
        more, wrong = join(
            expected,
            values,
            skip,
            r.get(name, {}),
            python,
            differences,
            proofs,
            name,
            about["procedure"],
            about["source"],
            not_available.get(name),
            sas_run.get(name),
        )
        lines += more
        problems += wrong
    folders = {f.name for f in (root / "examples").iterdir()}
    problems += [
        f"{e}: stands in sas_run.csv, but there is no such example"
        for e in sas_run
        if e not in folders
    ]
    return lines, problems


def attempt(
    f: Callable[[Any], Any], data: Any, name: str, problems: list[str]
) -> dict[str, Any] | None:
    try:
        return dict(f(data))
    except Exception:
        last = traceback.format_exc().strip().splitlines()[-1]
        problems.append(f"{name}: {f.__module__} stopped with {last}")
        return None


# The numbers kept with each module, which the tests of the package compare


@dataclass
class Kept:
    file: str
    source: str
    numbers: int


def run_kept(run_tests: bool) -> tuple[list[Kept], Counter[str], list[str]]:
    """``validation/expected``: how many numbers, and whether their tests pass."""
    kept = [
        Kept(path.name, source or "not named", k)
        for path in sorted((HERE / "expected").glob("*.csv"))
        for source, k in sorted(
            Counter(r.get("source", "") for r in rows(path)).items()
        )
    ]
    outcome: Counter[str] = Counter()
    failed: list[str] = []
    tests = HERE.parent / "tests" / "stat"
    if not run_tests or not tests.is_dir():
        return kept, outcome, failed
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "report.xml"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                f"--junitxml={report}",
                str(tests),
            ],
            cwd=HERE.parent,
            capture_output=True,
            check=False,
        )
        if not report.exists():
            return kept, outcome, ["The tests in tests/stat did not run"]
        for case in ET.parse(report).getroot().iter("testcase"):
            bad = case.find("failure") is not None or case.find("error") is not None
            skipped = case.find("skipped") is not None
            word = "failed" if bad else "skipped" if skipped else "passed"
            outcome[word] += 1
            if bad:
                failed.append(f"{case.get('classname')}: {case.get('name')}")
    if not outcome["passed"]:
        failed.append("No test in tests/stat passed")
    return kept, outcome, failed


# The report


def show(value: float | None) -> str:
    return "" if value is None else f"{value:.10g}"


def write_csv(lines: list[Line], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "example",
                "procedure",
                "element",
                "SAS manual",
                "SAS run",
                "SAS run, stricter",
                "R",
                "R from",
                "Python",
                "ours",
                "equal?",
                "ours and SAS",
                "ours and SAS run",
                "ours and R",
                "ours and Python",
                "reason",
                "place",
                "place in the run",
                "source",
            ]
        )
        for x in lines:
            w.writerow(
                [x.example, x.procedure, x.element, cell_sas(x), cell_run(x)]
                + [show(x.run_strict), cell_r(x), x.r_from]
                + [cell_python(x), show(x.ours), x.verdict()]
                + [x.result(s) for s in SOURCES]
                + ["; ".join(x.why.values()), x.place]
                + [x.run_place, x.source]
            )


def cell_sas(x: Line) -> str:
    return x.sas if x.sas is not None else "not available: SAS did not publish it"


def cell_run(x: Line) -> str:
    return show(x.run) if x.run is not None else "not available: not run in SAS"


def cell_r(x: Line) -> str:
    return show(x.r) if x.r is not None else "not available: not calculated in R"


def cell_python(x: Line) -> str:
    found = "; ".join(f"{show(v)} ({p})" for p, v in x.python.items())
    return found or f"not available: {x.no_python}"


STYLE = """
body { font: 15px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 80rem;
  padding: 0 1rem; color: #1a1a1a; background: #fff; }
.wide { overflow-x: auto; }
table { border-collapse: collapse; margin: .8rem 0 1.6rem; font-size: 13px; }
th, td { text-align: left; padding: .25rem .7rem; border-bottom: 1px solid #ddd;
  vertical-align: top; }
th { border-bottom: 2px solid #555; }
td.n { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td.none, .note { color: #666; } td.none { font-size: 11.5px; max-width: 16rem; }
.different { background: #fde2de; font-weight: 600; }
.explained { background: #fff6d9; }
.result { font-size: 1.2rem; font-weight: 700; }
.fail { color: #b3261e; } .pass { color: #1b5e20; }
details { margin: .3rem 0; border-bottom: 1px solid #eee; }
summary { cursor: pointer; padding: .3rem 0; }
"""


def table(head: list[str], body: list[list[str]], classes: list[str]) -> str:
    out = ["<div class='wide'><table><thead><tr>"]
    out += [f"<th scope='col'>{html.escape(h)}</th>" for h in head]
    out.append("</tr></thead><tbody>")
    for row, c in zip(body, classes, strict=True):
        out.append(f"<tr class='{c}'>" + "".join(row) + "</tr>")
    return "".join(out) + "</tbody></table></div>"


def td(text: Any, number: bool = False) -> str:
    return f"<td{' class=n' if number else ''}>{html.escape(str(text))}</td>"


def number_cell(text: str) -> str:
    """A number, or in small grey letters why there is none."""
    if text.startswith("not available"):
        return f"<td class=none>{html.escape(text)}</td>"
    return td(text, True)


def packages(lines: list[Line]) -> list[str]:
    return sorted({p for x in lines for p in x.python})


def summary_table(lines: list[Line]) -> str:
    """The first thing to read: against whom, how many, how many equal."""
    body, classes = [], []

    def add(name: str, results: list[tuple[str, bool]]) -> None:
        c = Counter(w for w, _ in results)
        explained = sum(w == DIFFERENT and known for w, known in results)
        open_ones = c[DIFFERENT] - explained
        cells = (c[EQUAL] + c[DIFFERENT], c[EQUAL], explained, open_ones)
        body.append([td(name), *(td(k, True) for k in cells)])
        classes.append("different" if open_ones else "")

    for s, name in (
        ("SAS", "SAS (published output)"),
        ("SAS run", f"SAS {SAS_RUN.split(' (')[0]} (run by us)"),
        ("R", "R (run by us)"),
    ):
        add(f"Ours against {name}", [(x.result(s), s in x.why) for x in lines])
    for p in packages(lines):
        results = []
        for x in lines:
            if p in x.python and "ours" not in x.why:
                same = near(x.python[p], x.ours, x.r_tolerance)
                results.append((EQUAL if same else DIFFERENT, "Python" in x.why))
        add(f"Ours against {p} (Python)", results)
    known, unknown = "different, see the reasons below", "different, no reason"
    head = ["", "numbers compared", "equal", known, unknown]
    return table(head, body, classes)


def kind(reason: str) -> str:
    """The reason without the step at which SAS stopped in this one example."""
    if ". A model is found" in reason:
        return "A model" + reason.split(". A model", 1)[1]
    return reason


def reasons(lines: list[Line]) -> dict[tuple[str, str], list[Line]]:
    """The numbers that differ, by who differs and why."""
    found: dict[tuple[str, str], list[Line]] = {}
    for x in lines:
        for s in SOURCES:
            if s in x.why:
                found.setdefault((s, kind(x.why[s])), []).append(x)
    return found


def reasons_table(lines: list[Line]) -> str:
    """Why somebody has another number: one line for each reason."""
    body = []
    for (s, reason), mine in reasons(lines).items():
        far = max(mine, key=lambda x: apart(x, s))
        cell = CELLS[s](far)
        examples = ", ".join(sorted({x.example for x in mine}))
        body.append(
            [
                td(NAMES[s]),
                td(len(mine), True),
                td(reason),
                td(f"{far.example}, {far.element}: {cell}, ours {show(far.ours)}"),
                td(examples),
            ]
        )
    head = ["who differs", "numbers", "why", "the largest difference", "examples"]
    return table(head, body, [""] * len(body))


CELLS = {"SAS": cell_sas, "SAS run": cell_run, "R": cell_r, "Python": cell_python}
NAMES = {
    "SAS": "SAS manual",
    "SAS run": "SAS run",
    "R": "R",
    "Python": "Python package",
}


def apart(x: Line, source: str) -> float:
    """How far somebody is from us, as a share of our number."""
    theirs = {
        "SAS": [float((x.sas or "0").lstrip("<>"))],
        "SAS run": [x.run or 0.0],
        "R": [x.r or 0.0],
        "Python": list(x.python.values()),
    }[source]
    ours = x.ours or 0.0
    return max(abs(v - ours) for v in theirs) / (abs(ours) or 1.0)


def left_out_table(lines: list[Line]) -> str:
    found = Counter((x.why["ours"], x.example) for x in lines if "ours" in x.why)
    body = [[td(e), td(k, True), td(reason)] for (reason, e), k in found.items()]
    return table(["example", "numbers", "why"], body, [""] * len(body))


def by_procedure(lines: list[Line]) -> list[tuple[str, int, Counter[str]]]:
    out = []
    for p in sorted({x.procedure for x in lines}):
        mine = [x for x in lines if x.procedure == p]
        c = Counter(x.verdict() for x in mine)
        out.append((p, len({x.example for x in mine}), c))
    return out


def procedure_table(lines: list[Line]) -> str:
    body = []
    for p, k, _ in by_procedure(lines):
        mine = [x for x in lines if x.procedure == p]
        row = [td(p), td(k, True)]
        for s in SOURCES:
            c = Counter(x.result(s) for x in mine)
            many = c[EQUAL] + c[DIFFERENT]
            row.append(td(f"{c[EQUAL]} of {many}" if many else "none", True))
        body.append(row)
    head = ["procedure or topic", "examples", "equal to SAS manual"]
    head += ["equal to SAS run", "equal to R", "equal to Python"]
    return table(head, body, [""] * len(body))


def example_blocks(lines: list[Line]) -> str:
    out = []
    head = ["number", "SAS manual", "SAS run", "R", "Python", "ours", "equal?"]
    head.append("where it stands")
    for name in dict.fromkeys(x.example for x in lines):
        mine = [x for x in lines if x.example == name]
        c = Counter(x.verdict() for x in mine)
        first = mine[0]
        body, classes = [], []
        for x in mine:
            v = x.verdict()
            why = {s: r for s, r in x.why.items() if s != "ours"}
            word = "; ".join(f"{NAMES[s]} differs: {r}" for s, r in why.items())
            word = word or (x.why.get("ours") and f"not compared: {x.why['ours']}") or v
            ours = "not available" if x.ours is None else show(x.ours)
            body.append(
                [
                    td(x.element),
                    *(number_cell(f(x)) for f in CELLS.values()),
                    number_cell(ours),
                    td(word),
                    td(x.place or (x.run_place and f"SAS run: {x.run_place}")),
                ]
            )
            classes.append(DIFFERENT if v == DIFFERENT else "explained" if why else "")
        text = ", ".join(f"{k} {w}" for w, k in c.items())
        used = ", ".join(sorted({x.r_from for x in mine if x.r_from}))
        address = html.escape(first.source)
        if address.startswith("https://"):
            address = f"<a href='{address}'>{address}</a>"
        out.append(
            f"<details{' open' if c[DIFFERENT] else ''}><summary>"
            f"<b>{html.escape(first.procedure)}</b>: {html.escape(name)} "
            f"<span class=note>({text})</span></summary>"
            f"<p>Source: {address}"
            + (f"<br>R: {html.escape(used)}" if used else "")
            + "</p>"
            + table(head, body, classes)
            + "</details>"
        )
    return "".join(out)


def write_html(
    groups: dict[str, list[Line]],
    problems: list[str],
    kept: list[Kept],
    outcome: Counter[str],
    passed: bool,
    path: Path,
) -> None:
    lines = [x for g in groups.values() for x in g]
    word = "PASS" if passed else "FAIL"
    examples = len({(t, x.example) for t, g in groups.items() for x in g})
    out = [
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width'>",
        "<title>Validation of tabular-summary</title>",
        f"<style>{STYLE}</style></head><body>",
        "<h1>Validation of tabular-summary</h1>",
        f"<p class='result {word.lower()}'>VALIDATION RESULT: {word}</p>",
        f"<p>{len(lines)} numbers from {examples} examples stand here side by side: "
        "SAS, R, established Python packages, and ours.</p>",
        "<p>SAS manual: output that SAS or a paper published. SAS run: we ran the "
        f"program in SAS {SAS_RUN}, and kept all digits. The programs stand in "
        "validation/sas/programs.</p>",
        "<h2>Summary</h2>",
        summary_table(lines),
    ]
    bad = [x for x in lines if x.verdict() == DIFFERENT]
    if bad or problems:
        out.append("<h2>Findings: nobody has explained these</h2><ul>")
        out += [
            f"<li>{html.escape(x.example)}, {html.escape(x.element)}: SAS "
            f"manual {html.escape(cell_sas(x))}, SAS run "
            f"{html.escape(cell_run(x))}, R {html.escape(cell_r(x))}, Python "
            f"{html.escape(cell_python(x))}, ours {show(x.ours)}</li>"
            for x in bad
        ]
        out += [f"<li>{html.escape(p)}</li>" for p in problems]
        out.append("</ul>")
    if any(s in x.why for x in lines for s in SOURCES):
        out += ["<h3>Why some numbers differ</h3>", reasons_table(lines)]
    if any("ours" in x.why for x in lines):
        out += [
            "<h3>What we do not compare, because this package does not offer it</h3>",
            left_out_table(lines),
        ]
    for title, g in groups.items():
        out += [f"<h3>{html.escape(title)}, by procedure</h3>", procedure_table(g)]
    out.append(
        "<h2>What equal means</h2><p>SAS manual: our number, rounded, has every "
        "digit that SAS printed. SAS run: our number is within a share of "
        f"{R_TOLERANCE:g} of the full number of SAS, or within 1e-9 near 0. R and "
        "Python: our number is within a share of "
        f"{R_TOLERANCE:g} of theirs. Where a model is found by repeated steps the "
        "share is larger; r_results.csv names it for each number.</p>"
        "<p>scipy also stands inside this package: its distributions (normal, t, "
        "F, chi-square) give nearly every p-value. So a scipy number checks the "
        "formula, not the distribution. statsmodels, lifelines, R and SAS are not "
        "used by this package.</p>"
        f"<p>Versions: Python {sys.version.split()[0]}, "
        + ", ".join(
            f"{p} {version(p)}"
            for p in ("tabular-summary", "numpy", "scipy", "statsmodels", "lifelines")
        )
        + ". The version of each R package stands in its example.</p>"
    )
    for title, g in groups.items():
        out += [f"<h2>{html.escape(title)}, number by number</h2>"]
        out += [
            "<p class=note>Click on a line to open the example. Yellow: somebody "
            "differs and the reason is known. Red: a finding.</p>",
            example_blocks(g),
        ]
    out.append("<h2>Numbers kept with each part of the package</h2>")
    ran = ", ".join(f"{k} {w}" for w, k in outcome.items()) or "not run"
    out.append(
        "<p>The tests in tests/stat compare these numbers each time they run. "
        f"This time: {ran}.</p>"
    )
    out.append(
        table(
            ["file", "source", "numbers"],
            [[td(k.file), td(k.source), td(k.numbers, True)] for k in kept],
            [""] * len(kept),
        )
    )
    path.write_text("\n".join(out) + "</body></html>", encoding="utf-8")


def run_all() -> tuple[dict[str, list[Line]], list[str]]:
    """Every folder of examples: the numbers by group, and the problems."""
    groups: dict[str, list[Line]] = {}
    problems: list[str] = []
    for title, folder in (
        ("Published examples of SAS", "sas"),
        ("Published examples of R", "r"),
        ("The public CDISC pilot study", "pilot"),
        ("Our own examples, run in SAS", "runs"),
    ):
        root = HERE / folder
        if (root / "examples").is_dir():
            groups[title], wrong = run_examples(root)
            problems += wrong
    return groups, problems


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--without-tests", action="store_true", help="leave out the tests in tests/stat"
    )
    options = parser.parse_args(arguments)
    groups, problems = run_all()
    kept, outcome, failed = run_kept(not options.without_tests)
    problems += failed
    lines = [x for g in groups.values() for x in g]
    if not lines:
        problems.append("No number was compared")
    passed = not problems and all(x.verdict() != DIFFERENT for x in lines)
    write_csv(lines, HERE / "report.csv")
    write_html(groups, problems, kept, outcome, passed, HERE / "report.html")
    for title, g in groups.items():
        print(f"\n{title}")
        for p, k, c in by_procedure(g):
            print(
                f"  {p:<14} {k:>3} examples  {c[EQUAL]:>5} equal  "
                f"{c[DIFFERENT]:>3} different  {c[SKIPPED]:>4} not compared"
            )
        for s in SOURCES:
            c = Counter(x.result(s) for x in g)
            print(
                f"  against {NAMES[s]:<14} {c[EQUAL]} equal, {c[DIFFERENT]} different, "
                f"{c[SKIPPED]} not compared"
            )
    print(
        f"\nNumbers kept with the parts of the package: {sum(k.numbers for k in kept)}"
    )
    if outcome:
        print("  tests: " + ", ".join(f"{k} {w}" for w, k in outcome.items()))
    for x in lines:
        if x.verdict() == DIFFERENT:
            print(
                f"DIFFERENT {x.example}: {x.element}: SAS {cell_sas(x)}, "
                f"SAS run {cell_run(x)} ({show(x.run_strict)}), "
                f"R {cell_r(x)}, Python {cell_python(x)}, ours {show(x.ours)}"
            )
    for reason in dict.fromkeys(
        x.why["ours"]
        for x in lines
        if x.why.get("ours", "").startswith("The data are not here")
    ):
        print(f"NOT COMPARED {reason}")
    for p in problems:
        print(f"PROBLEM {p}")
    print(f"\nThe report: {HERE / 'report.html'}")
    print(f"VALIDATION RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
